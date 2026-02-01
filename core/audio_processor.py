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

# Groq classifier for fast final validation
try:
    from ai.groq_classifier import get_groq_classifier
    GROQ_AVAILABLE = True
except ImportError:
    GROQ_AVAILABLE = False


# ============================================================
# State Machine and Constants
# ============================================================

class ProcessorState:
    """Audio processor state machine states."""
    IDLE = "IDLE"                          # Listening, waiting for voice
    ACCUMULATING = "ACCUMULATING"          # Voice detected, accumulating until 3s pause
    EXECUTING = "EXECUTING"                # LLM action in progress
    RESET = "RESET"                        # Resetting after action/chitchat

# Timing constants
PAUSE_DETECTION_THRESHOLD = 3.0  # Seconds of silence to trigger classification
TRANSCRIPT_HISTORY_DURATION = 20.0  # Seconds of transcript history to keep for screenshot context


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
        transcription_interval: float = 0.1,  # Faster polling for tighter timing
        grace_timer: float = 0.4,  # Seconds before cut-off execution
        pause_threshold: float = 1.0,  # For buffer reset only
        debug: bool = False,
        groq_api_key: str = None  # For fast final validation
    ):
        """
        Initialize AudioProcessor.
        
        Args:
            local_whisper: LocalWhisper instance
            classifier: InstructionClassifier instance
            on_coding_instruction: Callback for coding instructions
            transcription_interval: Seconds between transcriptions (0.2s for low latency)
            grace_timer: Seconds after last word before cut-off execution
            pause_threshold: Seconds of silence before buffer reset
            debug: Enable debug logging
            groq_api_key: Groq API key for fast final validation
        """
        self.whisper = local_whisper
        self.classifier = classifier
        self.on_coding_instruction = on_coding_instruction
        self.transcription_interval = transcription_interval
        self.grace_timer = grace_timer
        self.pause_threshold = pause_threshold
        self.debug = debug
        
        # Groq classifier for fast final validation
        self.groq_classifier = None
        if GROQ_AVAILABLE and groq_api_key:
            self.groq_classifier = get_groq_classifier(groq_api_key)
            print("[AudioProcessor] ✓ Groq classifier enabled for fast validation")
        
        self._running = False
        self._paused = False
        self._transcription_thread: Optional[threading.Thread] = None
        
        self._processed_text = ""
        
        # State machine variables
        self._state = ProcessorState.IDLE
        self._last_speech_time = 0.0  # Track when user last spoke (for pause detection)
        self._audio_buffer = ""  # Accumulated audio transcription
        self._last_transcript = ""
        self._action_lock = threading.Lock()
        self._executing = False
        
        # Transcript history for screenshot context (last 20 seconds)
        # List of (timestamp, transcript_text) tuples
        self._transcript_history: list[tuple[float, str]] = []
        self._transcript_history_lock = threading.Lock()
        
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
        """
        Pause processing immediately.
        
        This method is called when screenshot hotkey is pressed to ensure
        the hotkey handler takes priority over audio classification.
        """
        self._paused = True
        # Reset state machine to IDLE so we start fresh after resume
        self._state = ProcessorState.IDLE
        self.whisper.clear_buffer()
        self._audio_buffer = ""
        self._last_transcript = ""
    
    def resume(self) -> None:
        """Resume processing."""
        self._paused = False
        self._processed_text = ""
        self._audio_buffer = ""
        self._last_transcript = ""
    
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
    
    def _record_transcript_to_history(self, transcript: str) -> None:
        """
        Record a transcript to the rolling history buffer.
        Keeps only the last TRANSCRIPT_HISTORY_DURATION seconds of transcripts.
        
        Args:
            transcript: The transcribed text to record
        """
        if not transcript or not transcript.strip():
            return
        
        current_time = time.time()
        
        with self._transcript_history_lock:
            # Add new transcript with timestamp
            self._transcript_history.append((current_time, transcript.strip()))
            
            # Remove transcripts older than TRANSCRIPT_HISTORY_DURATION seconds
            cutoff_time = current_time - TRANSCRIPT_HISTORY_DURATION
            self._transcript_history = [
                (ts, text) for ts, text in self._transcript_history
                if ts >= cutoff_time
            ]
    
    def get_recent_transcript(self, since_timestamp: float = None) -> str:
        """
        Get the transcript history from a specific timestamp or the last 20 seconds.
        Used to provide audio context when screenshots are deployed.
        
        Args:
            since_timestamp: Optional timestamp to get transcripts since.
                           If None, returns last TRANSCRIPT_HISTORY_DURATION seconds.
        
        Returns:
            Combined transcript text from the specified time range, or empty string.
        """
        current_time = time.time()
        
        with self._transcript_history_lock:
            if not self._transcript_history:
                return ""
            
            # Determine cutoff time
            if since_timestamp is not None:
                cutoff_time = since_timestamp
            else:
                cutoff_time = current_time - TRANSCRIPT_HISTORY_DURATION
            
            # Collect transcripts since cutoff, avoiding duplicates
            seen_texts = set()
            relevant_transcripts = []
            
            for ts, text in self._transcript_history:
                if ts >= cutoff_time and text not in seen_texts:
                    relevant_transcripts.append(text)
                    seen_texts.add(text)
            
            if not relevant_transcripts:
                return ""
            
            # Combine transcripts, removing redundant overlapping text
            # Since transcripts may overlap, we just join with spaces
            combined = " ".join(relevant_transcripts)
            
            # Clean up any double spaces
            while "  " in combined:
                combined = combined.replace("  ", " ")
            
            return combined.strip()
    
    def _transcription_loop(self) -> None:
        """
        Real-time transcription loop with simplified pipeline:
        1. Start recording
        2. If empty, keep ignoring
        3. When voice detected, keep accumulating
        4. When 3-second pause detected, send to GPT-5.2 classifier
        5. If CODING: send to dual pipeline (existing code)
        6. If CHITCHAT: clear buffer and wait for next
        """
        transcription_attempts = 0
        last_heartbeat = 0  # For periodic debug output
        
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
                    transcription_attempts += 1
                    time.sleep(2.0)
                    continue
                
                # Check pause flag again before potentially blocking transcription
                if self._paused:
                    time.sleep(0.05)
                    continue
                
                # Transcribe current buffer
                transcript = self.whisper.transcribe()
                
                # Check pause flag immediately after transcription (screenshot takes priority)
                if self._paused:
                    time.sleep(0.05)
                    continue
                
                current_time = time.time()
                
                # Periodic heartbeat for debug mode (every 5 seconds)
                if self.debug and current_time - last_heartbeat >= 5.0:
                    buffer_duration = self.whisper.get_buffer_duration()
                    print(f"[AudioProcessor] 💓 Heartbeat - State: {self._state}, Buffer: {buffer_duration:.1f}s")
                    last_heartbeat = current_time
                
                # ─────────────────────────────────────────────────────────
                # EMPTY AUDIO - Keep ignoring
                # ─────────────────────────────────────────────────────────
                if not transcript or not transcript.strip():
                    time.sleep(self.transcription_interval)
                    continue
                
                # Update transcription stats
                self.stats["transcriptions"] += 1
                
                # Record transcript to history buffer (for screenshot context)
                # This happens regardless of state machine - always track recent audio
                self._record_transcript_to_history(transcript)
                
                # ─────────────────────────────────────────────────────────
                # STATE MACHINE LOGIC
                # ─────────────────────────────────────────────────────────
                
                if self._state == ProcessorState.IDLE:
                    # Voice detected! Start accumulating
                    self._state = ProcessorState.ACCUMULATING
                    self._audio_buffer = transcript
                    self._last_transcript = transcript
                    self._last_speech_time = current_time
                    
                    if self.debug:
                        print(f"[AudioProcessor] 🎤 Voice detected, starting accumulation: '{transcript[:60]}...'")
                
                elif self._state == ProcessorState.ACCUMULATING:
                    # Check for new speech content
                    if transcript and transcript != self._last_transcript:
                        # New content detected - append to buffer
                        if transcript not in self._audio_buffer:
                            if self._audio_buffer:
                                self._audio_buffer = (self._audio_buffer + " " + transcript).strip()
                            else:
                                self._audio_buffer = transcript
                        
                        self._last_transcript = transcript
                        self._last_speech_time = current_time  # Reset pause timer
                        
                        if self.debug:
                            token_count = len(self._audio_buffer.split())
                            print(f"[AudioProcessor] 📝 Accumulating... ({token_count} tokens)")
                    
                    # Check for 3-second pause
                    silence_duration = current_time - self._last_speech_time
                    
                    if silence_duration >= PAUSE_DETECTION_THRESHOLD:
                        # 3-second pause detected! Send to GPT-5.2 classifier
                        token_count = len(self._audio_buffer.split())
                        print(f"\n{'='*70}")
                        print(f"[AudioProcessor] ⏸️ 3-second pause detected ({token_count} tokens accumulated)")
                        print(f"[AudioProcessor] 📤 Sending to GPT-5.2 classifier...")
                        print(f"{'='*70}")
                        print(f"Buffer: {self._audio_buffer}")
                        print(f"{'='*70}\n")
                        
                        # Check if paused before classification (screenshot hotkey takes priority)
                        if self._paused:
                            if self.debug:
                                print("[AudioProcessor] ⏸ Paused before classification - aborting")
                            self._state = ProcessorState.RESET
                            continue
                        
                        # Send to GPT-5.2 classifier
                        if self.groq_classifier and self._audio_buffer.strip():
                            classification, confidence = self.groq_classifier.classify(self._audio_buffer)
                            
                            # Check if paused AFTER classification (screenshot hotkey takes priority)
                            # This ensures we don't execute if user pressed screenshot during classification
                            if self._paused:
                                if self.debug:
                                    print("[AudioProcessor] ⏸ Paused after classification - aborting execution")
                                self._state = ProcessorState.RESET
                                continue
                            
                            print(f"[AudioProcessor] 🔍 GPT-5.2 result: {classification} ({confidence:.0%})")
                            
                            if classification == "CODING":
                                # CODING detected! Send to dual pipeline
                                print(f"[AudioProcessor] ✅ CODING detected - sending to dual pipeline")
                                print(f"[AudioProcessor] 🚀 Executing: \"{self._audio_buffer[:100]}...\"")
                                self._execute_action_async(self._audio_buffer)
                            else:
                                # CHITCHAT or other - clear buffer and continue
                                print(f"[AudioProcessor] 🚫 {classification} detected - clearing buffer")
                                self._state = ProcessorState.RESET
                        else:
                            print(f"[AudioProcessor] ⚠️ No Groq classifier or empty buffer - resetting")
                            self._state = ProcessorState.RESET
                
                elif self._state == ProcessorState.EXECUTING:
                    # Wait for execution to complete
                    if not self._executing:
                        self._state = ProcessorState.RESET
                
                elif self._state == ProcessorState.RESET:
                    # Clear state and return to IDLE
                    self.whisper.clear_buffer()
                    self._audio_buffer = ""
                    self._last_transcript = ""
                    self._state = ProcessorState.IDLE
                    
                    if self.debug:
                        print("[AudioProcessor] 🔄 Reset to IDLE - ready for next voice input")
                    continue
                
                time.sleep(self.transcription_interval)
                
            except Exception as e:
                print(f"[AudioProcessor] Transcription loop error: {e}")
                time.sleep(0.5)
    
    # ============================================================
    # Execution
    # ============================================================
    
    def _execute_action_async(self, text: str):
        """
        Execute coding instruction with non-blocking execution.
        Spawns execution in background, never blocks transcription loop.
        
        Args:
            text: The full accumulated text to process
        """
        if self._executing:
            return  # Already executing
        
        def _run_execution():
            with self._action_lock:
                self._executing = True
                try:
                    if self.on_coding_instruction:
                        self.on_coding_instruction(text)
                        self.stats["coding_instructions"] += 1
                finally:
                    self._executing = False
        
        # Spawn daemon thread — never blocks audio/transcription
        self._state = ProcessorState.EXECUTING
        threading.Thread(target=_run_execution, daemon=True).start()
    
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
