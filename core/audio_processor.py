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


# ============================================================
# State Machine and Constants
# ============================================================

class ProcessorState:
    """Audio processor state machine states."""
    IDLE = "IDLE"                          # Listening, no coding problem detected
    PROBLEM_DETECTED = "PROBLEM_DETECTED"  # Coding problem detected, starting accumulation
    PROBLEM_ACCUMULATING = "ACCUMULATING"  # Accumulating full problem statement
    EXECUTING = "EXECUTING"                # LLM action in progress
    RESET = "RESET"                        # Resetting after action/silence

# Confidence thresholds
PROBLEM_DETECTION_THRESHOLD = 0.60  # Minimum to detect coding problem (lowered to catch early mentions)
MIN_TOKENS_FOR_DETECTION = 10      # Minimum tokens before initial classification (wait for full intro context)

# Timing constants for problem accumulation
MAX_ACCUMULATION_TIME = 30.0        # Maximum time to accumulate problem (30s)
STABILITY_WINDOW = 0.7              # Seconds to check for content stability
STABILITY_TOKEN_THRESHOLD = 5       # Max new tokens in stability window

# Completion requirements
MIN_PROBLEM_TOKENS = 8             # Minimum tokens for complete problem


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
        transcription_interval: float = 0.2,  # Faster for real-time
        grace_timer: float = 0.4,  # Seconds before cut-off execution
        pause_threshold: float = 1.0,  # For buffer reset only
        debug: bool = False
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
        """
        self.whisper = local_whisper
        self.classifier = classifier
        self.on_coding_instruction = on_coding_instruction
        self.transcription_interval = transcription_interval
        self.grace_timer = grace_timer
        self.pause_threshold = pause_threshold
        self.debug = debug
        
        self._running = False
        self._paused = False
        self._transcription_thread: Optional[threading.Thread] = None
        
        self._processed_text = ""
        
        # State machine variables
        self._state = ProcessorState.IDLE
        self._problem_start_time = 0.0
        self._problem_buffer = ""  # Accumulated problem statement
        self._last_transcript = ""
        self._last_token_count = 0
        self._stability_check_time = 0.0
        self._last_confidence = 0.0
        self._previous_state = ProcessorState.IDLE
        self._action_lock = threading.Lock()
        self._executing = False
        self._executed_problems = set()  # Hash set for duplicate prevention
        
        # Classification tracking during accumulation
        self._coding_check_count = 0
        self._chitchat_check_count = 0
        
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
        self._problem_buffer = ""
        self._last_transcript = ""
        self._stability_check_time = 0.0
    
    def resume(self) -> None:
        """Resume processing."""
        self._paused = False
        self._processed_text = ""
        self._problem_buffer = ""
        self._last_transcript = ""
        self._stability_check_time = 0.0
    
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
        """
        Real-time transcription loop with problem accumulation state machine.
        
        State Machine:
        IDLE → (PROBLEM detected) → PROBLEM_DETECTED → PROBLEM_ACCUMULATING 
        → (completion detected) → EXECUTING → RESET → IDLE
        
        Interview Mode:
        - Accumulates full multi-sentence problem descriptions
        - Executes AFTER interviewer finishes (content stability)
        - No early execution, no grace timers, no cutoffs
        """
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
                
                # ─────────────────────────────────────────────────────────
                # SILENCE HANDLING — RESET ACCUMULATION
                # ─────────────────────────────────────────────────────────
                if not transcript or not transcript.strip():
                    if self._state == ProcessorState.PROBLEM_ACCUMULATING:
                        # Check for timeout
                        if current_time - self._problem_start_time > MAX_ACCUMULATION_TIME:
                            print("[AudioProcessor] ⏰ Accumulation timeout — resetting")
                            self._state = ProcessorState.RESET
                    time.sleep(self.transcription_interval)
                    continue
                
                # Update transcription stats
                self.stats["transcriptions"] += 1
                
                # ─────────────────────────────────────────────────────────
                # STATE MACHINE LOGIC
                # ─────────────────────────────────────────────────────────
                if self._state == ProcessorState.IDLE:
                    # Wait for minimum tokens before classification (avoid incomplete phrases)
                    token_count = len(transcript.split())
                    if token_count < MIN_TOKENS_FOR_DETECTION:
                        continue  # Wait for more complete phrase
                    
                    # Detect coding problem intent
                    is_problem, confidence = self._detect_intent(transcript)
                    if is_problem:
                        self._previous_state = self._state
                        self._state = ProcessorState.PROBLEM_DETECTED
                        self._problem_start_time = current_time
                        self._problem_buffer = transcript
                        self._last_transcript = transcript
                        self._last_token_count = token_count
                        self._last_confidence = confidence
                        self._stability_check_time = 0.0  # Reset stability timer
                        self._coding_check_count = 1  # Initial detection counts as CODING
                        self._chitchat_check_count = 0
                        print(f"[AudioProcessor] 🎯 CODING PROBLEM detected ({confidence:.0%}): \"{transcript[:80]}...\"")
                        # Transition to accumulating immediately
                        self._state = ProcessorState.PROBLEM_ACCUMULATING
                
                elif self._state == ProcessorState.PROBLEM_ACCUMULATING:
                    # ─────────────────────────────────────────────────────
                    # Check for timeout
                    # ─────────────────────────────────────────────────────
                    if current_time - self._problem_start_time > MAX_ACCUMULATION_TIME:
                        print(f"[AudioProcessor] ⏰ Accumulation timeout ({MAX_ACCUMULATION_TIME}s) — resetting")
                        self._previous_state = self._state
                        self._state = ProcessorState.RESET
                        continue
                    
                    # Accumulate new content
                    if transcript != self._last_transcript:
                        self._problem_buffer = transcript  # Full transcript (Whisper handles accumulation)
                        self._last_transcript = transcript
                        
                        # CRITICAL: Re-validate classification with updated transcript
                        # Track ratio - abort only if <60% are CODING
                        if len(transcript.split()) >= 5:  # Only revalidate after accumulating enough context
                            recheck_class, recheck_conf = self.classifier.classify(self._problem_buffer)
                            
                            if recheck_class == "CODING":
                                self._coding_check_count += 1
                                self._last_confidence = recheck_conf
                                if self.debug:
                                    print(f"[AudioProcessor] ✓ Revalidated as CODING ({recheck_conf:.0%})")
                            else:  # CHITCHAT
                                self._chitchat_check_count += 1
                                if self.debug:
                                    print(f"[AudioProcessor] ⚠ Reclassified as CHITCHAT ({recheck_conf:.0%})")
                            
                            # Calculate CODING ratio
                            total_checks = self._coding_check_count + self._chitchat_check_count
                            coding_ratio = self._coding_check_count / total_checks if total_checks > 0 else 0
                            
                            # Abort if <60% are CODING (i.e., >40% are CHITCHAT)
                            if coding_ratio < 0.6 and total_checks >= 3:  # Need at least 3 checks
                                print(f"[AudioProcessor] 🚫 CODING ratio too low ({coding_ratio:.0%}) — aborting accumulation")
                                self._previous_state = self._state
                                self._state = ProcessorState.RESET
                                continue
                            
                            if self.debug and total_checks >= 2:
                                print(f"[AudioProcessor] 📊 CODING ratio: {coding_ratio:.0%} ({self._coding_check_count}/{total_checks})")
                        
                        if self.debug:
                            print(f"[AudioProcessor] 📝 Accumulating... ({len(transcript.split())} tokens)")
                    
                    # Check for completion
                    is_complete, reason = self._check_problem_completion(self._problem_buffer)
                    
                    if is_complete:
                        # FINAL VALIDATION: One last classification check before executing
                        final_class, final_conf = self.classifier.classify(self._problem_buffer)
                        
                        if final_class == "CHITCHAT" and final_conf >= 0.65:
                            print(f"[AudioProcessor] 🚫 Final check: CHITCHAT ({final_conf:.0%}) — aborting execution")
                            self._previous_state = self._state
                            self._state = ProcessorState.RESET
                            continue
                        
                        print(f"[AudioProcessor] ✅ Problem complete ({reason}): {len(self._problem_buffer.split())} tokens")
                        print(f"[AudioProcessor] 🚀 Executing: \"{self._problem_buffer[:100]}...\"")
                        self._execute_action_async(self._problem_buffer)
                    else:
                        if self.debug:
                            print(f"[AudioProcessor] ⏳ Not complete yet: {reason}")
                
                elif self._state == ProcessorState.EXECUTING:
                    # Wait for execution to complete (non-blocking check)
                    if not self._executing:
                        self._previous_state = self._state
                        self._state = ProcessorState.RESET
                
                elif self._state == ProcessorState.RESET:
                    # Clear state and return to IDLE
                    self.whisper.clear_buffer()
                    self._problem_buffer = ""
                    self._last_transcript = ""
                    self._last_token_count = 0
                    self._stability_check_time = 0.0
                    self._last_confidence = 0.0
                    self._coding_check_count = 0
                    self._chitchat_check_count = 0
                    self._previous_state = self._state
                    self._state = ProcessorState.IDLE
                    
                    if self.debug:
                        print("[AudioProcessor] 🔄 Reset to IDLE")
                
                time.sleep(self.transcription_interval)
                
            except Exception as e:
                if str(e) != last_error:
                    print(f"[AudioProcessor] Transcription loop error: {e}")
                    last_error = str(e)
                time.sleep(0.5)
    
    # ============================================================
    # Phase 3: Dual-Phase Action Logic
    # ============================================================
    
    def _detect_intent(self, transcript: str) -> tuple[bool, float]:
        """
        Intent Detection for Interview Mode.
        Classify if transcript is a CODING_PROBLEM description.
        
        Returns:
            (is_coding_problem, confidence)
        """
        # Don't re-detect if already accumulating or executing
        if self._state in {ProcessorState.PROBLEM_ACCUMULATING, ProcessorState.EXECUTING}:
            return (False, self._last_confidence)
        
        classification, confidence = self.classifier.classify(transcript)
        if classification == "CODING" and confidence >= PROBLEM_DETECTION_THRESHOLD:
            return (True, confidence)
        return (False, confidence)
    
    def _check_problem_completion(self, problem_text: str) -> tuple[bool, str]:
        """
        Check if accumulated problem statement is complete and ready for execution.
        
        Completion Criteria:
        A) Content stability: transcript grew <5 tokens in last 600-800ms
        B) Problem completeness: at least 2 of (input/output, constraints, task keywords)
        C) Interview cues: immediate execution phrases
        
        Returns:
            (is_complete, reason)
        """
        current_time = time.time()
        text_lower = problem_text.lower()
        tokens = problem_text.split()
        token_count = len(tokens)
        
        # ─────────────────────────────────────────────────────────
        # C) IMMEDIATE EXECUTION CUES (highest priority)
        # ─────────────────────────────────────────────────────────
        immediate_cues = [
            "that's the problem",
            "any questions",
            "does that make sense",
            "let me know your approach",
            "you can start",
            "go ahead and",
            "you may begin"
        ]
        
        if any(cue in text_lower for cue in immediate_cues):
            return (True, "interview_completion_cue")
        
        # ─────────────────────────────────────────────────────────
        # A) CONTENT STABILITY CHECK
        # ─────────────────────────────────────────────────────────
        if self._stability_check_time == 0.0:
            # First check - initialize timer
            self._stability_check_time = current_time
            self._last_token_count = token_count
            return (False, "stability_timer_started")
        
        time_stable = current_time - self._stability_check_time
        
        if time_stable < STABILITY_WINDOW:
            # Still within stability window - keep checking
            return (False, f"stability_check_ongoing_{time_stable:.1f}s")
        
        # Stability window elapsed - check token growth
        new_tokens = token_count - self._last_token_count
        
        if new_tokens >= STABILITY_TOKEN_THRESHOLD:
            # Still growing - reset timer
            self._stability_check_time = current_time
            self._last_token_count = token_count
            return (False, f"still_growing_{new_tokens}_tokens")
        
        # Content is stable - now check completeness
        
        # ─────────────────────────────────────────────────────────
        # B) PROBLEM COMPLETENESS
        # ─────────────────────────────────────────────────────────
        
        # Minimum token requirement
        if token_count < MIN_PROBLEM_TOKENS:
            return (False, f"too_short_{token_count}_tokens")
        
        # If we have enough tokens AND content is stable, execute
        # (Don't require specific keywords - interviewer may use informal language)
        completeness_score = 0
        
        # Check 1: Input/Output mentions
        io_keywords = ['input', 'output', 'return', 'print', 'given', 'returns']
        if any(kw in text_lower for kw in io_keywords):
            completeness_score += 1
        
        # Check 2: Constraints mentions
        constraint_keywords = ['constraint', 'limit', 'range', 'between', 'maximum', 'minimum']
        if any(kw in text_lower for kw in constraint_keywords):
            completeness_score += 1
        
        # Check 3: Task specification phrases
        task_phrases = [
            'you are given',
            'your task is',
            'write a function',
            'implement a',
            'return the',
            'find the',
            'calculate',
            'determine',
            'create a',
            'sort',
            'reverse',
            'check if',
            'solve',
            'algorithm',
            'write',
            'code',
            'function',
            'program'
        ]
        if any(phrase in text_lower for phrase in task_phrases):
            completeness_score += 1
        
        # Check 4: Example indicators
        example_keywords = ['example', 'for instance', 'such as', 'case']
        if any(kw in text_lower for kw in example_keywords):
            completeness_score += 1
        
        # Execute if:
        # - Content is stable (already verified above)
        # - Meets minimum token count (already verified above)
        # - Has ANY coding-related keyword OR was classified as CODING with high confidence
        if completeness_score >= 1:
            return (True, f"complete_score_{completeness_score}")
        
        # Even without keywords, if it was classified as CODING with high confidence
        # and content is stable with sufficient tokens, execute it
        if self._last_confidence >= 0.80:
            return (True, f"confidence_based_{self._last_confidence:.0%}")
        
        return (False, f"incomplete_score_{completeness_score}_conf_{self._last_confidence:.0%}")
    
    # ============================================================
    # Phase 5: Non-Blocking Execution
    # ============================================================
    
    def _execute_action_async(self, problem_text: str):
        """
        Execute accumulated problem with duplicate prevention.
        Spawns execution in background, never blocks transcription loop.
        
        Args:
            problem_text: The full accumulated problem statement
        """
        if self._executing:
            return  # Already executing
        
        # Duplicate prevention - hash the problem
        import hashlib
        problem_hash = hashlib.md5(problem_text.encode()).hexdigest()
        
        if problem_hash in self._executed_problems:
            print(f"[AudioProcessor] ⏭️ Duplicate problem detected, skipping execution")
            self._state = ProcessorState.RESET
            return
        
        # Mark as executed
        self._executed_problems.add(problem_hash)
        
        def _run_execution():
            with self._action_lock:
                self._executing = True
                try:
                    if self.on_coding_instruction:
                        self.on_coding_instruction(problem_text)
                finally:
                    self._executing = False
                    # Transition to RESET will happen in main loop
        
        # Spawn daemon thread — never blocks audio/transcription
        self._state = ProcessorState.EXECUTING
        threading.Thread(target=_run_execution, daemon=True).start()
    
    # ============================================================
    # Legacy Method (to be removed after Phase 6)
    # ============================================================
    
    def _check_for_instruction(self, transcript: str) -> None:
        """Check if accumulated transcript contains a coding instruction (LEGACY - not used in state machine mode)."""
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
