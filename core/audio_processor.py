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
    IDLE = "IDLE"                          # Listening, no coding problem detected
    PROBLEM_DETECTED = "PROBLEM_DETECTED"  # Coding problem detected, starting accumulation
    PROBLEM_ACCUMULATING = "ACCUMULATING"  # Accumulating full problem statement
    CODING_CONFIRMED = "CODING_CONFIRMED"  # GPT confirmed CODING, keep listening for more
    EXECUTING = "EXECUTING"                # LLM action in progress
    RESET = "RESET"                        # Resetting after action/silence

# Confidence thresholds
PROBLEM_DETECTION_THRESHOLD = 0.55  # Minimum to detect coding problem (start accumulating)
MIN_TOKENS_FOR_DETECTION = 2       # Minimum tokens before initial classification (lowered for responsiveness)

# Timing constants for problem accumulation
MAX_SILENCE_BEFORE_GROQ_CHECK = 8.0  # Seconds of silence before forcing Groq check (pause-based)
MAX_SILENCE_AFTER_CODING = 5.0       # Seconds of silence after CODING confirmed before executing
STABILITY_WINDOW = 4.0               # Seconds to check for content stability (longer to avoid cutting off)
STABILITY_TOKEN_THRESHOLD = 2        # Max new tokens in stability window (more sensitive)

# Completion requirements - balance short vs long questions
MIN_PROBLEM_TOKENS = 15             # Minimum tokens for complete problem (more conservative)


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
        self._problem_start_time = 0.0
        self._last_speech_time = 0.0  # Track when user last spoke (for pause detection)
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
        self._post_coding_chitchat_count = 0  # Track consecutive chitchat after CODING confirmed
        self._pending_chitchat_buffer = ""   # Hold chitchat segments until confirmed not coding
        self._problem_score = 0.0  # Cumulative coding confidence (signal, not filter)
        self._accumulation_updates = 0
        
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
                            # Don't stop - keep trying
                    transcription_attempts += 1
                    time.sleep(2.0)
                    continue
                
                # Transcribe current buffer
                transcript = self.whisper.transcribe()
                current_time = time.time()
                
                # Periodic heartbeat for debug mode (every 5 seconds)
                if self.debug and current_time - last_heartbeat >= 5.0:
                    buffer_duration = self.whisper.get_buffer_duration()
                    print(f"[AudioProcessor] 💓 Heartbeat - State: {self._state}, Buffer: {buffer_duration:.1f}s, Transcript: '{transcript[:40] if transcript else '(empty)'}...'")
                    last_heartbeat = current_time
                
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
                    # Wait for minimum tokens before starting accumulation (avoid noise)
                    token_count = len(transcript.split())
                    if token_count < MIN_TOKENS_FOR_DETECTION:
                        if self.debug:
                            print(f"[AudioProcessor] ⏳ Waiting for more tokens ({token_count}/{MIN_TOKENS_FOR_DETECTION}): '{transcript[:50]}...'")
                        continue  # Wait for more complete phrase
                    
                    # ─────────────────────────────────────────────────────
                    # Heuristics: SIGNAL only (check before state transition)
                    # ─────────────────────────────────────────────────────
                    is_problem, confidence = self._detect_intent(transcript)
                    
                    if self.debug:
                        status = "🎯 CODING signal" if is_problem else "⏳ ACCUMULATING"
                        print(f"[AudioProcessor] {status} ({confidence:.0%}) [{token_count} tokens]: '{transcript[:60]}...'")
                    
                    # ═══════════════════════════════════════════════════════
                    # SHORT QUESTION FAST PATH (check BEFORE accumulation)
                    # ═══════════════════════════════════════════════════════
                    # Short, direct questions execute immediately IF they show
                    # coding intent. Do NOT transition to PROBLEM_ACCUMULATING.
                    if is_problem:
                        is_short, short_reason = self._is_short_question(transcript)
                        if is_short:
                            print(f"[AudioProcessor] ⚡ SHORT QUESTION FAST PATH ({short_reason}): \"{transcript}\"")
                            self._execute_action_async(transcript)
                            # State handled by _execute_action_async (EXECUTING)
                            continue
                    
                    # ═══════════════════════════════════════════════════════════
                    # UNCONDITIONAL ACCUMULATION - start paragraph mode
                    # ═══════════════════════════════════════════════════════════
                    # Heuristics are SIGNALS, not filters. Never drop text.
                    
                    # Initialize accumulation (only if not using fast path)
                    self._previous_state = self._state
                    self._state = ProcessorState.PROBLEM_ACCUMULATING
                    self._problem_start_time = current_time
                    self._last_speech_time = current_time  # Initialize speech timer
                    self._problem_buffer = transcript
                    self._last_transcript = transcript
                    self._last_token_count = token_count
                    self._stability_check_time = 0.0
                    self._accumulation_updates = 0
                    self._problem_score = confidence  # Track coding confidence
                    self._last_confidence = confidence
                    
                    print(f"[AudioProcessor] 📦 Started accumulation: \"{transcript[:80]}...\"")
                
                elif self._state == ProcessorState.PROBLEM_ACCUMULATING:
                    # ─────────────────────────────────────────────────────
                    # PAUSE-BASED GROQ CHECK (not hardcoded timeout)
                    # ─────────────────────────────────────────────────────
                    silence_duration = current_time - self._last_speech_time
                    
                    if silence_duration >= MAX_SILENCE_BEFORE_GROQ_CHECK:
                        buffer_tokens = len(self._problem_buffer.split())
                        print(f"[AudioProcessor] 🤐 Long pause detected ({silence_duration:.1f}s silence, {buffer_tokens} tokens accumulated)")
                        
                        # ALWAYS check Groq after long pause (don't skip!)
                        if self.groq_classifier and self._problem_buffer.strip():
                            print(f"\n{'='*70}")
                            print(f"[AudioProcessor] 📤 SENDING TO GROQ (PAUSE-TRIGGERED):")
                            print(f"{'='*70}")
                            print(self._problem_buffer)
                            print(f"{'='*70}\n")
                            
                            print(f"[AudioProcessor] 🔍 Pause-triggered GPT-5.2 check")
                            final_class, final_conf = self.groq_classifier.classify(self._problem_buffer)
                            print(f"[AudioProcessor] 🔍 GPT-5.2 result: {final_class}")
                            
                            if final_class == "CODING":
                                print(f"[AudioProcessor] ✅ GPT-5.2 says CODING - executing after pause")
                                print(f"[AudioProcessor] 🚀 Executing: \"{self._problem_buffer[:100]}...\"")
                                self._execute_action_async(self._problem_buffer)
                                continue
                            else:
                                print(f"[AudioProcessor] 🚫 GPT-5.2 says {final_class} - resetting")
                        else:
                            print(f"[AudioProcessor] ⚠️ No Groq or empty buffer - resetting")
                        
                        # Reset after pause
                        self._previous_state = self._state
                        self._state = ProcessorState.RESET
                        continue
                    
                    # ─────────────────────────────────────────────────────
                    # ACCUMULATE new content (ALWAYS, no filtering!)
                    # ─────────────────────────────────────────────────────
                    if transcript and transcript != self._last_transcript:
                        # ALWAYS APPEND - never replace the buffer
                        if transcript not in self._problem_buffer:
                            # New chunk - append to buffer
                            if self._problem_buffer:
                                self._problem_buffer = (self._problem_buffer + " " + transcript).strip()
                            else:
                                self._problem_buffer = transcript
                        
                        self._last_transcript = transcript
                        self._last_speech_time = current_time  # Update speech time
                        self._accumulation_updates += 1
                        buffer_tokens = len(self._problem_buffer.split())
                        
                        # ─────────────────────────────────────────────────────
                        # EARLY GPT-5.2 VALIDATION (at 40 and 80 tokens)
                        # ─────────────────────────────────────────────────────
                        # Don't waste time accumulating if GPT says it's not coding
                        if self.groq_classifier and buffer_tokens in [40, 80]:
                            print(f"\n{'='*70}")
                            print(f"[AudioProcessor] 📤 SENDING TO GPT-5.2 @{buffer_tokens} TOKENS (EARLY CHECK):")
                            print(f"{'='*70}")
                            print(self._problem_buffer)
                            print(f"{'='*70}\n")
                            
                            early_class, early_conf = self.groq_classifier.classify(self._problem_buffer)
                            print(f"[AudioProcessor] 🔍 Early GPT-5.2 check @{buffer_tokens}tok: {early_class} ({early_conf:.0%})")
                            
                            if early_class != "CODING":
                                print(f"[AudioProcessor] 🚫 Early abort - GPT-5.2 says {early_class}")
                                self._previous_state = self._state
                                self._state = ProcessorState.RESET
                                continue
                        
                        # ─────────────────────────────────────────────────────
                        # UPDATE PROBLEM_SCORE (signal only)
                        # ─────────────────────────────────────────────────────
                        # Check heuristics on the full buffer periodically
                        if self._accumulation_updates % 3 == 0:
                            is_coding, conf = self._structural_heuristics(self._problem_buffer)
                            self._problem_score = max(self._problem_score, conf)  # Track max confidence
                        
                        if self.debug:
                            print(f"[AudioProcessor] 📝 Accumulating... ({buffer_tokens} tokens, score: {self._problem_score:.0%})")
                    
                    # Check for completion
                    is_complete, reason = self._check_problem_completion(self._problem_buffer)
                    
                    if is_complete:
                        # ─────────────────────────────────────────────────────
                        # MANDATORY GROQ CHECK before execution
                        # ─────────────────────────────────────────────────────
                        # Accumulation is unconditional, but execution requires
                        # Groq validation to filter gibberish.
                        
                        buffer_tokens = len(self._problem_buffer.split())
                        should_execute = True
                        
                        if self.groq_classifier:
                            print(f"\n{'='*70}")
                            print(f"[AudioProcessor] 📤 SENDING TO GROQ (FINAL CHECK):")
                            print(f"{'='*70}")
                            print(self._problem_buffer)
                            print(f"{'='*70}\n")
                            
                            final_class, final_conf = self.groq_classifier.classify(self._problem_buffer)
                            print(f"[AudioProcessor] 🔍 GPT-5.2 final check: {final_class} ({final_conf:.0%})")
                            
                            # Only execute if GPT-5.2 explicitly says CODING
                            # Block UNCERTAIN and CHITCHAT
                            if final_class != "CODING":
                                print(f"[AudioProcessor] 🚫 GPT-5.2 says {final_class} — aborting (only CODING allowed)")
                                self._previous_state = self._state
                                self._state = ProcessorState.RESET
                                should_execute = False
                        else:
                            # No Groq available - use problem_score threshold
                            MIN_PROBLEM_SCORE = 0.15
                            if self._problem_score < MIN_PROBLEM_SCORE:
                                print(f"[AudioProcessor] 🚫 No Groq, low score ({self._problem_score:.0%}) — aborting")
                                self._previous_state = self._state
                                self._state = ProcessorState.RESET
                                should_execute = False
                        
                        if should_execute:
                            # Don't execute yet! Transition to CODING_CONFIRMED and keep listening
                            print(f"[AudioProcessor] ✅ GPT says CODING! Continuing to listen for more...")
                            print(f"[AudioProcessor] 👂 Current buffer ({buffer_tokens} tokens): \"{self._problem_buffer[:80]}...\"")
                            self._previous_state = self._state
                            self._state = ProcessorState.CODING_CONFIRMED
                            self._last_speech_time = current_time  # Reset speech timer
                            self._post_coding_chitchat_count = 0  # Reset chitchat counter
                            self._pending_chitchat_buffer = ""    # Reset pending chitchat
                    else:
                        if self.debug:
                            print(f"[AudioProcessor] ⏳ Not complete yet: {reason}")
                
                elif self._state == ProcessorState.CODING_CONFIRMED:
                    # ─────────────────────────────────────────────────────
                    # POST-CODING CONTINUATION: Check EVERY transcript
                    # ─────────────────────────────────────────────────────
                    # Logic:
                    # - Check EVERY new transcript with GPT
                    # - CODING: add to buffer, reset counter, flush pending chitchat to buffer
                    # - CHITCHAT: add to pending buffer, increment counter
                    # - 3 CHITCHATs in a row: execute buffer (without pending chitchat)
                    
                    silence_duration = current_time - self._last_speech_time
                    
                    # Check for new speech
                    if transcript and transcript != self._last_transcript:
                        new_text = transcript
                        self._last_transcript = transcript
                        self._last_speech_time = current_time
                        
                        # Check EVERY transcript with GPT (no minimum word requirement)
                        if self.groq_classifier:
                            print(f"[AudioProcessor] 🔍 Checking transcript: '{new_text[:60]}...'")
                            check_class, check_conf = self.groq_classifier.classify(new_text)
                            print(f"[AudioProcessor] 🔍 Result: {check_class}")
                            
                            if check_class == "CODING":
                                # CODING detected! Reset counter and flush pending to buffer
                                print(f"[AudioProcessor] ✅ Still CODING - adding to buffer")
                                
                                # First, add any pending chitchat (it was actually part of the problem)
                                if self._pending_chitchat_buffer:
                                    print(f"[AudioProcessor] 📥 Flushing pending chitchat to buffer: '{self._pending_chitchat_buffer[:40]}...'")
                                    if self._problem_buffer:
                                        self._problem_buffer = (self._problem_buffer + " " + self._pending_chitchat_buffer).strip()
                                    else:
                                        self._problem_buffer = self._pending_chitchat_buffer
                                    self._pending_chitchat_buffer = ""
                                
                                # Now add the new CODING transcript
                                if new_text not in self._problem_buffer:
                                    if self._problem_buffer:
                                        self._problem_buffer = (self._problem_buffer + " " + new_text).strip()
                                    else:
                                        self._problem_buffer = new_text
                                
                                self._post_coding_chitchat_count = 0  # Reset counter
                                buffer_tokens = len(self._problem_buffer.split())
                                print(f"[AudioProcessor] 👂 Buffer updated ({buffer_tokens} tokens)")
                                
                            else:
                                # CHITCHAT detected - add to pending, don't add to main buffer yet
                                self._post_coding_chitchat_count += 1
                                print(f"[AudioProcessor] ⚠️ Chitchat detected ({self._post_coding_chitchat_count}/3) - holding in pending")
                                
                                # Add to pending buffer
                                if self._pending_chitchat_buffer:
                                    self._pending_chitchat_buffer = (self._pending_chitchat_buffer + " " + new_text).strip()
                                else:
                                    self._pending_chitchat_buffer = new_text
                                
                                if self._post_coding_chitchat_count >= 3:
                                    # 3 chitchats in a row = interviewer definitely moved on
                                    buffer_tokens = len(self._problem_buffer.split())
                                    print(f"[AudioProcessor] 🛑 3 consecutive chitchats - executing buffer (discarding pending)")
                                    print(f"[AudioProcessor] 🗑️ Discarded: '{self._pending_chitchat_buffer[:60]}...'")
                                    print(f"[AudioProcessor] 🚀 EXECUTING BUFFER ({buffer_tokens} tokens):")
                                    print(f"{'='*70}")
                                    print(self._problem_buffer)
                                    print(f"{'='*70}")
                                    self._execute_action_async(self._problem_buffer)
                                    continue
                        else:
                            # No GPT classifier - just append
                            if new_text not in self._problem_buffer:
                                if self._problem_buffer:
                                    self._problem_buffer = (self._problem_buffer + " " + new_text).strip()
                                else:
                                    self._problem_buffer = new_text
                        
                        continue
                    
                    # Check for pause - if silent long enough, execute!
                    if silence_duration >= MAX_SILENCE_AFTER_CODING:
                        buffer_tokens = len(self._problem_buffer.split())
                        print(f"[AudioProcessor] 🤐 Pause after CODING confirmed ({silence_duration:.1f}s)")
                        print(f"[AudioProcessor] 🚀 EXECUTING FULL BUFFER ({buffer_tokens} tokens):")
                        print(f"{'='*70}")
                        print(self._problem_buffer)
                        print(f"{'='*70}")
                        self._execute_action_async(self._problem_buffer)
                        continue
                
                elif self._state == ProcessorState.EXECUTING:
                    # Wait for execution to complete (non-blocking check)
                    if not self._executing:
                        self._previous_state = self._state
                        self._state = ProcessorState.RESET
                
                elif self._state == ProcessorState.RESET:
                    # Clear state and return to IDLE immediately
                    self.whisper.clear_buffer()
                    self._problem_buffer = ""
                    self._last_transcript = ""
                    self._last_token_count = 0
                    self._stability_check_time = 0.0
                    self._last_confidence = 0.0
                    self._problem_score = 0.0  # Reset problem score
                    self._coding_check_count = 0
                    self._chitchat_check_count = 0
                    self._accumulation_updates = 0
                    self._previous_state = self._state
                    self._state = ProcessorState.IDLE
                    
                    if self.debug:
                        print("[AudioProcessor] 🔄 Reset to IDLE (FAST)")
                    # Skip sleep delay - immediately ready for next capture
                    continue
                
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
        Intent Detection with dual-stage approach:
        1. PRIMARY: Structural heuristics (fast, pattern-based)
        2. SECONDARY: Classifier (only if heuristics uncertain)
        
        Returns:
            (is_coding_problem, confidence)
        """
        # Don't re-detect if already accumulating or executing
        if self._state in {ProcessorState.PROBLEM_ACCUMULATING, ProcessorState.EXECUTING}:
            return (False, self._last_confidence)
        
        # STEP 1: Structural heuristics (PRIMARY)
        is_structural, struct_conf = self._structural_heuristics(transcript)
        
        if self.debug:
            print(f"[AudioProcessor] 🔍 Heuristics: {'CODING' if is_structural else 'CHITCHAT'} ({struct_conf:.0%})")
        
        # High confidence structural match -> CODING
        if is_structural and struct_conf >= 0.6:
            return (True, struct_conf)
        
        # STEP 2: Classifier (SECONDARY) - only if heuristics show weak signal
        if struct_conf >= 0.2:  # Some structural indicators present
            classification, model_conf = self.classifier.classify(transcript)
            
            if self.debug:
                print(f"[AudioProcessor] 🤖 Classifier: {classification} ({model_conf:.0%})")
            
            if classification == "CODING" and model_conf >= PROBLEM_DETECTION_THRESHOLD:
                # Combine confidences
                combined_conf = max(struct_conf, model_conf)
                return (True, combined_conf)
        
        # Not coding
        return (False, struct_conf)
    
    def _structural_heuristics(self, text: str) -> tuple[bool, float]:
        """
        PRIMARY: Detect coding problem via structural keywords.
        Fast pattern matching for common interview problem patterns.
        
        Returns:
            (is_coding, confidence)
        """
        import re
        text_lower = text.lower()
        score = 0
        max_score = 15  # Maximum possible score
        
        # ═══════════════════════════════════════════════════════════
        # STRONG INDICATORS (+2-3 each)
        # ═══════════════════════════════════════════════════════════
        
        # Interview problem starters (+3)
        problem_starters = [
            # Formal problem statements
            "here's the problem", "here is the problem", "the problem is",
            "your task is", "you need to", "i want you to",
            "write a function", "write a program", "implement a",
            "create a function", "design a", "given a", "you are given",
            "you're given", "consider a", "suppose you have",
            # Code request phrases
            "give me the code", "give me code", "code for",
            "write code", "write the code", "show me the code",
            "can you code", "code this", "code that",
            # Looking for patterns
            "looking for a function", "looking for a solution",
            "i need a function", "i need a program", "i need code",
            # Classic problem patterns
            "classic string problem", "classic problem", "common problem",
            "leetcode", "coding problem", "algorithm problem"
        ]
        if any(starter in text_lower for starter in problem_starters):
            score += 3
        
        # Return/output statements (+2)
        return_patterns = [
            'return true', 'return false', 'return the', 'returns true', 
            'returns false', 'output the', 'print the', 'should return',
            'return -1', 'return 0', 'return 1', 'return null', 'return none',
            'return an array', 'return a list', 'return the result'
        ]
        if any(p in text_lower for p in return_patterns):
            score += 2
        
        # ═══════════════════════════════════════════════════════════
        # DATA STRUCTURES (+1.5)
        # ═══════════════════════════════════════════════════════════
        data_structures = [
            # Linear structures
            'array', 'arrays', 'list', 'lists', 'string', 'strings', 
            'linked list', 'doubly linked', 'vector', 'tuple',
            # Tree structures
            'tree', 'trees', 'binary tree', 'bst', 'binary search tree',
            'trie', 'heap', 'min heap', 'max heap', 'priority queue',
            # Graph structures
            'graph', 'graphs', 'node', 'nodes', 'edge', 'edges', 'vertex',
            'vertices', 'adjacency', 'undirected', 'directed', 'weighted',
            'cycle', 'cycles', 'path', 'paths', 'connected', 'dag',
            # Hash structures
            'hash', 'hashmap', 'hash map', 'hash table', 'dictionary', 'dict',
            'set', 'sets', 'hashset', 'map', 'mapping',
            # Stack/Queue
            'stack', 'stacks', 'queue', 'queues', 'deque',
            # Matrix
            'matrix', 'matrices', 'grid', 'grids', '2d array', 'two dimensional'
        ]
        if any(ds in text_lower for ds in data_structures):
            score += 1.5
        
        # ═══════════════════════════════════════════════════════════
        # ALGORITHM KEYWORDS (+1.5)
        # ═══════════════════════════════════════════════════════════
        algo_keywords = [
            # Search/Sort
            'sort', 'sorted', 'sorting', 'search', 'searching', 'binary search',
            'insertion', 'merge', 'quick', 'bubble',
            # Traversal
            'traverse', 'traversal', 'bfs', 'dfs', 'breadth first', 'depth first',
            'preorder', 'inorder', 'postorder', 'level order',
            # Common algorithms
            'reverse', 'reversed', 'rotate', 'shift', 'sliding window',
            'two pointer', 'two pointers', 'recursion', 'recursive', 'iterative',
            'dynamic programming', 'dp', 'memoization', 'memoize',
            'greedy', 'backtrack', 'backtracking',
            # Operations
            'sum', 'product', 'maximum', 'minimum', 'max', 'min',
            'average', 'median', 'mode', 'frequency', 'count',
            'duplicate', 'duplicates', 'unique', 'distinct',
            'palindrome', 'anagram', 'subsequence', 'substring', 'subarray'
        ]
        if any(algo in text_lower for algo in algo_keywords):
            score += 1.5
        
        # ═══════════════════════════════════════════════════════════
        # TASK VERBS (+1.5)
        # ═══════════════════════════════════════════════════════════
        task_verbs = [
            'find', 'finds', 'finding', 'calculate', 'compute', 'determine',
            'check', 'checking', 'verify', 'validate', 'detect', 'detecting',
            'count', 'counting', 'solve', 'solving', 'implement', 'implementing',
            'write', 'create', 'design', 'build', 'construct', 'generate',
            'convert', 'transform', 'modify', 'update', 'merge', 'split',
            'remove', 'delete', 'insert', 'add', 'append', 'pop', 'push',
            # Phrase patterns (stronger signal)
            'determine if', 'check if', 'find if', 'verify if', 'detect if',
            'check whether', 'determine whether', 'find whether'
        ]
        if any(verb in text_lower for verb in task_verbs):
            score += 1.5
        
        # ═══════════════════════════════════════════════════════════
        # PROBLEM CONTEXT (+1)
        # ═══════════════════════════════════════════════════════════
        problem_context = [
            'problem', 'function', 'algorithm', 'solution', 'code', 'program',
            'input', 'output', 'parameter', 'argument', 'takes', 'accepts',
            'complexity', 'time complexity', 'space complexity', 'efficient',
            'optimal', 'optimize', 'optimized', 'brute force',
            # String/input patterns
            'input string', 'the string', 'a string', 'given string',
            'the array', 'an array', 'given array', 'input array',
            'the list', 'a list', 'given list', 'input list'
        ]
        if any(ctx in text_lower for ctx in problem_context):
            score += 1
        
        # ═══════════════════════════════════════════════════════════
        # CONSTRAINT PATTERNS (+1)
        # ═══════════════════════════════════════════════════════════
        constraint_patterns = [
            'constraint', 'constraints', 'where n', 'n =', 'n is',
            'at most', 'at least', 'less than', 'greater than',
            'between', 'in the range', 'up to', 'maximum of', 'minimum of',
            'non-negative', 'positive', 'negative', 'non-empty',
            'length of', 'size of', 'number of', 'labeled', 'numbered',
            '10^', '10 to the', 'power of'
        ]
        if any(cp in text_lower for cp in constraint_patterns):
            score += 1
        
        # ═══════════════════════════════════════════════════════════
        # EXAMPLE PATTERNS (+1)
        # ═══════════════════════════════════════════════════════════
        example_patterns = [
            'example', 'for example', 'for instance', 'e.g.', 'e.g',
            'such as', 'like this', 'suppose', 'assume', 'let\'s say',
            'sample input', 'sample output', 'test case', 'edge case'
        ]
        if any(ep in text_lower for ep in example_patterns):
            score += 1
        
        # ═══════════════════════════════════════════════════════════
        # PROGRAMMING LANGUAGE MENTIONS (+1)
        # ═══════════════════════════════════════════════════════════
        languages = [
            'python', 'java', 'javascript', 'c++', 'c#', 'golang', 'go',
            'ruby', 'rust', 'typescript', 'swift', 'kotlin', 'scala',
            'programming', 'coding', 'code it'
        ]
        if any(lang in text_lower for lang in languages):
            score += 1
        
        # ═══════════════════════════════════════════════════════════
        # NUMERIC PATTERNS (+0.5)
        # ═══════════════════════════════════════════════════════════
        if re.search(r'\b\d+\b', text):  # Contains numbers
            score += 0.5
        
        # ═══════════════════════════════════════════════════════════
        # NEGATIVE PATTERNS (reduce score)
        # ═══════════════════════════════════════════════════════════
        chitchat_patterns = [
            'how are you', 'how\'s your day', 'nice to meet',
            'tell me about yourself', 'introduce yourself',
            'good morning', 'good afternoon', 'good evening',
            'before we start', 'before we begin', 'getting to know'
        ]
        if any(cp in text_lower for cp in chitchat_patterns):
            score -= 3  # Heavy penalty for chitchat
        
        # Calculate confidence
        confidence = min(max(score / max_score, 0), 1.0)  # Clamp between 0 and 1
        is_coding = score >= 1.5  # Lower threshold for small chunks (more sensitive)
        
        return (is_coding, confidence)
    
    def _is_short_question(self, text: str) -> tuple[bool, str]:
        """
        Detect short, direct coding questions that can be executed immediately.
        
        Criteria:
        - ≤12 tokens (concise question)
        - Contains an action verb (e.g., reverse, sort, find)
        - Contains a programming object (e.g., string, array, list)
        
        Returns:
            (is_short_question, detected_pattern)
        """
        tokens = text.split()
        token_count = len(tokens)
        
        # Must be short (≤12 tokens)
        if token_count > 12:
            return (False, "too_long")
        
        # Must have at least 3 tokens for a meaningful question
        if token_count < 3:
            return (False, "too_short")
        
        text_lower = text.lower()
        
        # Action verbs that indicate a coding task
        action_verbs = [
            'reverse', 'sort', 'find', 'count', 'check', 'return', 'print',
            'calculate', 'compute', 'determine', 'get', 'convert', 'merge',
            'split', 'remove', 'delete', 'add', 'insert', 'traverse',
            'search', 'swap', 'rotate', 'validate', 'parse', 'sum',
            'multiply', 'divide', 'subtract', 'compare', 'flatten'
        ]
        
        # Programming objects
        prog_objects = [
            'string', 'array', 'list', 'tree', 'graph', 'node', 'linked list',
            'binary tree', 'matrix', 'hash', 'map', 'set', 'dictionary',
            'queue', 'stack', 'heap', 'number', 'integer', 'char', 'character',
            'element', 'elements', 'value', 'values', 'pair', 'tuple',
            'index', 'indices', 'substring', 'subsequence', 'subarray'
        ]
        
        # Question patterns that indicate direct questions
        question_patterns = [
            'how do you', 'how to', 'how would you', 'can you',
            'write a function', 'write code', 'implement', 'what is',
            'what\'s the', 'given a', 'given an'
        ]
        
        has_action = any(verb in text_lower for verb in action_verbs)
        has_object = any(obj in text_lower for obj in prog_objects)
        has_question = any(q in text_lower for q in question_patterns)
        
        # Require action + object OR question pattern + (action OR object)
        if has_action and has_object:
            return (True, f"action_object_{token_count}tok")
        
        if has_question and (has_action or has_object):
            return (True, f"question_pattern_{token_count}tok")
        
        return (False, "no_match")
    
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
            # Generic interview cues - interviewer finished explaining
            "that's the problem",
            "that's it",
            "that's the question",
            "any questions",
            "does that make sense",
            "let me know your approach",
            "you can start",
            "go ahead and",
            "you may begin",
            "take your time",
            "whenever you're ready",
            "over to you",
            "what do you think",
            "how would you approach",
            # Interview action triggers
            "solve this",
            "solve the problem", 
            "solve it",
            "code this",
            "code it out",
            "code it",
            "code that",
            "write the code",
            "implement this",
            "implement it",
            "start coding",
            "please solve",
            "can you solve",
            "show me how",
            "what's your approach",
            "how would you solve",
            "give me a solution",
            "write a function",
            "write a program",
            "go ahead",
            "get started",
            # Return/output indicators at end
            "return true or false",
            "return the result",
            "return the answer",
            "otherwise return",
            "else return",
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
        
        # LONG PROBLEM OVERRIDE: If we have 100+ tokens, check completeness even if still growing
        # This prevents infinite resets on long, continuous problem statements
        if token_count >= 100 and new_tokens >= STABILITY_TOKEN_THRESHOLD:
            # Check if problem seems complete despite growth
            io_keywords = ['input', 'output', 'return', 'print', 'given', 'returns']
            task_phrases = ['you are given', 'your task is', 'determine', 'find the', 'check if']
            has_io = any(kw in text_lower for kw in io_keywords)
            has_task = any(phrase in text_lower for phrase in task_phrases)
            
            if has_io and has_task:
                # Long problem with clear structure - proceed to completeness check
                print(f"[AudioProcessor] ⚡ Long problem override (100+ tokens, structured) - forcing completion check")
                # Don't return here - fall through to completeness checks below
            else:
                # Still growing but not structured enough - reset timer
                self._stability_check_time = current_time
                self._last_token_count = token_count
                return (False, f"still_growing_{new_tokens}_tokens")
        elif new_tokens >= STABILITY_TOKEN_THRESHOLD:
            # Still growing - reset timer
            self._stability_check_time = current_time
            self._last_token_count = token_count
            return (False, f"still_growing_{new_tokens}_tokens")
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
        
        # Check 5: Data structure mentions
        data_structures = ['array', 'list', 'string', 'tree', 'graph', 'node', 'linked', 
                          'matrix', 'hash', 'map', 'set', 'queue', 'stack', 'heap']
        if any(ds in text_lower for ds in data_structures):
            completeness_score += 1
        
        # ─────────────────────────────────────────────────────────
        # EXECUTE based on completeness score and token count
        # ─────────────────────────────────────────────────────────
        
        # High completeness (2+) - execute immediately
        if completeness_score >= 2:
            return (True, f"complete_score_{completeness_score}")
        
        # Medium completeness (1) with enough tokens (20+) - execute
        if completeness_score >= 1 and token_count >= 20:
            return (True, f"complete_score_{completeness_score}_tokens_{token_count}")
        
        # Low completeness but lots of tokens (40+) and stable - trust it
        if token_count >= 40:
            return (True, f"stable_long_{token_count}_tokens")
        
        return (False, f"incomplete_score_{completeness_score}_tokens_{token_count}")
    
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
