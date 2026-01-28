# ============================================================
# PhantomKey v6.0 - Audio Processor
# ============================================================
# Orchestrates: audio capture → local whisper → classification → action.
# Semantic control: classifier decides when to act, not acoustics.
# ============================================================

import threading
import time
from typing import Optional, Callable
from datetime import datetime
import numpy as np


class AudioProcessor:
    """
    Audio processing orchestrator with semantic control.
    
    Key Design Principles:
    1. NO VAD boundary decisions - continuous rolling transcription
    2. Classifier (semantics) triggers actions, not acoustic endpoints
    3. Sub-second latency via local Whisper
    4. Mid-sentence interruptible
    """
    
    def __init__(
        self,
        local_whisper,
        classifier,
        on_coding_instruction: Optional[Callable[[str], None]] = None,
        transcription_interval: float = 0.5,
        min_phrase_length: int = 3,
        action_cooldown: float = 2.0
    ):
        """
        Initialize AudioProcessor.
        
        Args:
            local_whisper: LocalWhisper instance
            classifier: InstructionClassifier instance
            on_coding_instruction: Callback for coding instructions
            transcription_interval: Seconds between transcriptions
            min_phrase_length: Minimum words before classification
            action_cooldown: Seconds between actions
        """
        self.whisper = local_whisper
        self.classifier = classifier
        self.on_coding_instruction = on_coding_instruction
        self.transcription_interval = transcription_interval
        self.min_phrase_length = min_phrase_length
        self.action_cooldown = action_cooldown
        
        self._running = False
        self._paused = False
        self._transcription_thread: Optional[threading.Thread] = None
        
        self._processed_text = ""
        self._last_action_time = 0
        
        self.stats = {
            "transcriptions": 0,
            "coding_instructions": 0,
            "chitchat_filtered": 0,
            "start_time": None
        }
    
    def start(self) -> bool:
        """Start audio processor."""
        if self._running:
            return False
        
        if not self.whisper.load_model():
            print("[AudioProcessor] Failed to load Whisper model")
            return False
        
        self._running = True
        self._paused = False
        self._transcription_thread = threading.Thread(
            target=self._transcription_loop, daemon=True
        )
        self._transcription_thread.start()
        self.stats["start_time"] = datetime.now()
        print("[AudioProcessor] Started (semantic control mode)")
        return True
    
    def stop(self) -> None:
        """Stop audio processor."""
        self._running = False
        if self._transcription_thread:
            self._transcription_thread.join(timeout=2.0)
        self._print_stats()
        print("[AudioProcessor] Stopped")
    
    def pause(self) -> None:
        """Pause processing."""
        self._paused = True
        self.whisper.clear_buffer()
    
    def resume(self) -> None:
        """Resume processing."""
        self._paused = False
        self._processed_text = ""
    
    def is_running(self) -> bool:
        """Check if processor is running."""
        return self._running and not self._paused
    
    def on_audio_window(self, audio: np.ndarray) -> None:
        """Callback for AudioCapture."""
        if not self._paused:
            self.whisper.add_audio(audio)
    
    def get_stats(self) -> dict:
        """Get processing statistics."""
        return dict(self.stats)
    
    def _transcription_loop(self) -> None:
        """Continuous transcription loop."""
        transcription_attempts = 0
        last_error = None
        
        while self._running:
            try:
                if self._paused:
                    time.sleep(0.1)
                    continue
                
                # Check if model is loaded
                if not self.whisper.is_model_loaded():
                    if transcription_attempts == 0:
                        print("[AudioProcessor] Whisper model not loaded - attempting to load...")
                        if not self.whisper.load_model():
                            print("[AudioProcessor] ⚠ Failed to load Whisper model")
                            print("[AudioProcessor] Audio will be captured but not transcribed")
                            # Don't stop - keep trying
                    transcription_attempts += 1
                    time.sleep(2.0)
                    continue
                
                # Transcribe current buffer
                transcript = self.whisper.transcribe()
                
                if transcript:
                    self.stats["transcriptions"] += 1
                    # Print live feedback for debugging
                    if self.stats["transcriptions"] <= 3 or self.stats["transcriptions"] % 10 == 0:
                        print(f"[AudioProcessor] Transcription #{self.stats['transcriptions']}: \"{transcript[:50]}...\"")
                    self._check_for_instruction(transcript)
                
                time.sleep(self.transcription_interval)
                
            except Exception as e:
                if str(e) != last_error:
                    print(f"[AudioProcessor] Transcription loop error: {e}")
                    last_error = str(e)
                time.sleep(0.5)
    
    def _check_for_instruction(self, transcript: str) -> None:
        """Check if transcript contains a coding instruction."""
        # Cooldown check - prevent rapid-fire triggers
        if time.time() - self._last_action_time < self.action_cooldown:
            return
        
        # Skip if no new content
        if transcript == self._processed_text:
            return
        
        # Extract new text only
        new_text = transcript
        if self._processed_text and transcript.startswith(self._processed_text):
            new_text = transcript[len(self._processed_text):].strip()
        
        # Check minimum length
        if not new_text or len(new_text.split()) < self.min_phrase_length:
            return
        
        # Classify the new text
        classification, confidence = self.classifier.classify(new_text)
        
        if classification == "CODING":
            print(f"\n🎤 [Audio] \"{new_text}\"")
            print(f"   Classification: {classification} ({confidence:.0%})")
            
            self.stats["coding_instructions"] += 1
            self._last_action_time = time.time()
            self._processed_text = transcript
            
            # Trigger callback
            if self.on_coding_instruction:
                self.on_coding_instruction(new_text)
        else:
            self.stats["chitchat_filtered"] += 1
            self._processed_text = transcript
    
    def _print_stats(self) -> None:
        """Print processing statistics."""
        if self.stats["start_time"]:
            duration = (datetime.now() - self.stats["start_time"]).total_seconds()
            print("\n" + "="*50)
            print("Audio Processor Statistics")
            print("="*50)
            print(f"  Duration: {duration:.1f}s")
            print(f"  Transcriptions: {self.stats['transcriptions']}")
            print(f"  Coding Instructions: {self.stats['coding_instructions']}")
            print(f"  Chitchat Filtered: {self.stats['chitchat_filtered']}")
            print("="*50)
