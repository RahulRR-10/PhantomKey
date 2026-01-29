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
        action_cooldown: float = 2.0,
        pause_threshold: float = 1.5,
        min_sentence_length: int = 5,
        debug: bool = False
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
            pause_threshold: Seconds of silence before sending to classifier
            min_sentence_length: Minimum words in accumulated sentence
            debug: Enable debug logging
        """
        self.whisper = local_whisper
        self.classifier = classifier
        self.on_coding_instruction = on_coding_instruction
        self.transcription_interval = transcription_interval
        self.min_phrase_length = min_phrase_length
        self.action_cooldown = action_cooldown
        self.pause_threshold = pause_threshold
        self.min_sentence_length = min_sentence_length
        self.debug = debug
        
        self._running = False
        self._paused = False
        self._transcription_thread: Optional[threading.Thread] = None
        
        self._processed_text = ""
        self._last_action_time = 0
        
        # Sentence accumulation buffer
        self._accumulated_text = ""
        self._last_transcript = ""
        self._transcript_unchanged_count = 0
        self._last_speech_time = 0
        self._silence_detected = False
        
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
        self._accumulated_text = ""
        self._last_transcript = ""
        self._transcript_unchanged_count = 0
        self._last_speech_time = 0
    
    def resume(self) -> None:
        """Resume processing."""
        self._paused = False
        self._processed_text = ""
        self._accumulated_text = ""
        self._last_transcript = ""
        self._transcript_unchanged_count = 0
        self._last_speech_time = 0
        self._silence_detected = False
    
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
        """Continuous transcription loop with pause-based accumulation."""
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
                current_time = time.time()
                
                if transcript and transcript.strip():
                    self.stats["transcriptions"] += 1
                    
                    # Check if transcript has changed
                    if transcript == self._last_transcript:
                        # Transcript unchanged - user has stopped speaking
                        self._transcript_unchanged_count += 1
                        
                        # Calculate required iterations based on pause threshold
                        required_iterations = int(self.pause_threshold / self.transcription_interval)
                        
                        # Trigger after transcript is unchanged for pause_threshold duration
                        if (self._transcript_unchanged_count >= required_iterations 
                            and self._accumulated_text 
                            and not self._silence_detected):
                            
                            pause_duration = self._transcript_unchanged_count * self.transcription_interval
                            print(f"[AudioProcessor] ✓ Complete sentence detected ({pause_duration:.1f}s stable) - processing...")
                            self._check_for_instruction(self._accumulated_text)
                            
                            # Clear buffer and state after processing
                            self.whisper.clear_buffer()
                            self._accumulated_text = ""
                            self._last_transcript = ""
                            self._transcript_unchanged_count = 0
                            self._silence_detected = True
                    else:
                        # Transcript changed - still speaking
                        self._accumulated_text = transcript
                        self._last_transcript = transcript
                        self._transcript_unchanged_count = 0
                        self._silence_detected = False
                        self._last_speech_time = current_time
                        
                        # Print live feedback (only when text changes)
                        print(f"[AudioProcessor] Accumulating: \"{transcript}\"")
                
                else:
                    # Empty transcript - only process if we have accumulated text and enough silence
                    if self._accumulated_text and not self._silence_detected:
                        # Check if enough time has passed since last speech
                        if current_time - self._last_speech_time >= self.pause_threshold:
                            print(f"[AudioProcessor] Silence detected - processing accumulated text...")
                            self._check_for_instruction(self._accumulated_text)
                            
                            # Clear everything
                            self.whisper.clear_buffer()
                            self._accumulated_text = ""
                            self._last_transcript = ""
                            self._transcript_unchanged_count = 0
                            self._silence_detected = True
                
                time.sleep(self.transcription_interval)
                
            except Exception as e:
                if str(e) != last_error:
                    print(f"[AudioProcessor] Transcription loop error: {e}")
                    last_error = str(e)
                time.sleep(0.5)
    
    def _check_for_instruction(self, transcript: str) -> None:
        """Check if accumulated transcript contains a coding instruction."""
        # Cooldown check - prevent rapid-fire triggers
        time_since_last = time.time() - self._last_action_time
        if time_since_last < self.action_cooldown:
            if self.debug:
                print(f"[AudioProcessor] Cooldown active ({self.action_cooldown - time_since_last:.1f}s remaining), ignoring...")
            return
        
        # Skip if already processed this exact text
        if transcript == self._processed_text:
            if self.debug:
                print(f"[AudioProcessor] Already processed, ignoring...")
            return
        
        # Check minimum sentence length
        word_count = len(transcript.split())
        if word_count < self.min_sentence_length:
            print(f"[AudioProcessor] Too short ({word_count} words), ignoring...")
            self._processed_text = transcript  # Mark as processed to prevent retry
            return
        
        # Classify the complete sentence
        print(f"[AudioProcessor] Classifying: \"{transcript}\"")
        classification, confidence = self.classifier.classify(transcript)
        
        if classification == "CODING":
            print(f"\n🎤 [CODING DETECTED] \"{transcript}\"")
            print(f"   Confidence: {confidence:.0%}")
            
            self.stats["coding_instructions"] += 1
            self._last_action_time = time.time()
            self._processed_text = transcript
            
            # Trigger callback with COMPLETE sentence
            if self.on_coding_instruction:
                self.on_coding_instruction(transcript)
        else:
            print(f"[AudioProcessor] Not coding ({classification}, {confidence:.0%}), ignoring...")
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
