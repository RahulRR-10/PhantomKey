# Low-Latency Real-Time Audio Pipeline Implementation Plan

## Problem Statement

The current audio pipeline has ~1-1.5s latency due to:
1. **Pause-based gating**: Waits for transcript to remain unchanged for `pause_threshold` (1.0s) before classification
2. **Minimum sentence length**: Requires 5+ words before classification
3. **Fixed cooldown timers**: 2.0s action_cooldown blocks rapid actions
4. **Batch processing**: Classification only runs on "complete" sentences

## Target Behavior

- Detect CODING intent in ~200-300ms from partial transcripts
- Trigger LLM within ≤500ms (even if user is cut off mid-sentence)
- **Silence ONLY resets state — NEVER triggers execution**
- Feels instant and responsive

---

## User Review Required

> [!IMPORTANT]
> The new state machine fundamentally changes execution timing. Actions will trigger faster, but may occasionally fire on incomplete prompts with the "cut-off" flag.

> [!WARNING]
> Existing tests in `test_audio_processor.py` test pause-based behavior and cooldowns. These tests will need to be updated to match the new state machine behavior.

---

## Proposed Changes

### Phase 1: Add State Machine and Core Data Structures

#### [MODIFY] [audio_processor.py](file:///c:/Users/graph/Desktop/PhantomKey/core/audio_processor.py)

Add new state machine enum and related state variables:

```python
# New state machine states
class ProcessorState:
    IDLE = "IDLE"              # Listening, no coding intent detected
    CODING_ARMED = "ARMED"     # Coding intent detected, accumulating prompt
    EXECUTING = "EXECUTING"    # LLM action in progress
    RESET = "RESET"            # Resetting after action/silence

# Confidence thresholds (FIX 2)
ARM_THRESHOLD = 0.75           # Minimum to enter CODING_ARMED
EXEC_THRESHOLD = 0.85          # Minimum to allow immediate execution

# Timing constants (FIX 3)
MAX_ARMED_TIME = 1.2           # Seconds before zombie armed state resets
GRACE_TIMER = 0.4              # Seconds after last word before cut-off execution
```

**Changes:**
- Add `ProcessorState` class (or use simple string constants)
- Add `ARM_THRESHOLD` and `EXEC_THRESHOLD` constants **(FIX 2)**
- Add `MAX_ARMED_TIME` constant **(FIX 3)**
- Add `_state` instance variable initialized to `IDLE`
- Add `_armed_time` to track when CODING was first detected
- Add `_last_word_time` to track when new words were added
- Add `_armed_transcript` to track transcript when armed
- Add `_last_confidence` to track latest classification confidence
- Add `_previous_state` to track state before transition **(FIX 7)**
- Replace `_last_action_time` and related cooldown vars with `_action_lock` (threading.Lock or bool flag)

---

### Phase 2: Remove Pause-Based Gating Logic

#### [MODIFY] [audio_processor.py](file:///c:/Users/graph/Desktop/PhantomKey/core/audio_processor.py)

Remove or bypass the following patterns in `_transcription_loop()`:

**DELETE/BYPASS (L172-219):**
```diff
- if transcript == self._last_transcript:
-     self._transcript_unchanged_count += 1
-     required_iterations = int(self.pause_threshold / self.transcription_interval)
-     if (self._transcript_unchanged_count >= required_iterations ...):
-         self._check_for_instruction(...)
```

**NEW BEHAVIOR:**
- On every transcription cycle (every 200-250ms), run classification
- Transcript changes → update `_last_word_time`
- Transcript unchanged for pause_threshold → trigger RESET state (buffer cleanup only, NOT action gating)

---

### Phase 3: Implement Dual-Phase Action Logic

#### [MODIFY] [audio_processor.py](file:///c:/Users/graph/Desktop/PhantomKey/core/audio_processor.py)

Replace `_check_for_instruction()` with new `_process_transcript()` method:

**Phase A - Intent Detection (FIX 2 - Split Thresholds):**
```python
def _detect_intent(self, transcript: str) -> tuple[bool, float]:
    """
    Classify partial transcript.
    Returns: (is_coding, confidence)
    """
    if self._state == ProcessorState.EXECUTING:
        return (False, 0.0)  # Action lock active
    
    classification, confidence = self.classifier.classify(transcript)
    if classification == "CODING" and confidence >= ARM_THRESHOLD:
        return (True, confidence)
    return (False, confidence)
```

**Phase B - Prompt Execution (FIX 2 - Requires EXEC_THRESHOLD or grace timer):**
```python
def _should_execute(self, transcript: str, confidence: float) -> tuple[bool, bool]:
    """
    Check if prompt is ready for execution.
    Returns: (should_execute, is_cutoff)
    
    Execution requires EITHER:
    1. confidence >= EXEC_THRESHOLD AND semantic completeness
    2. Grace timer expired (cut-off speech) with confidence >= 0.6
    """
    # High confidence + semantic completeness → immediate execution
    if confidence >= EXEC_THRESHOLD and self._is_semantically_complete(transcript):
        return (True, False)
    
    # FIX 6: Grace timer requires minimum confidence floor (0.6)
    # Prevents false positives from noise-induced weak CODING_ARMED
    time_since_last_word = time.time() - self._last_word_time
    if confidence >= 0.6 and time_since_last_word >= GRACE_TIMER:
        return (True, True)  # Cut-off speech
    
    return (False, False)
```

---

### Phase 4: Add Semantic Completeness Heuristics

#### [MODIFY] [audio_processor.py](file:///c:/Users/graph/Desktop/PhantomKey/core/audio_processor.py)

Add lightweight heuristic function (NO external NLP libraries):

```python
def _is_semantically_complete(self, text: str) -> bool:
    """
    Lightweight heuristics to detect if prompt is ready.
    NO NLP libraries - pure string matching.
    
    FIX 4: Tightened - requires BOTH:
    - action verb + task noun
    - AND a clause marker (" to ", " for ", " that ")
    
    This prevents premature execution on "write code" alone.
    """
    text_lower = text.lower()
    words = text_lower.split()
    
    # Action verbs that indicate coding tasks
    action_verbs = {'write', 'solve', 'implement', 'create', 'make', 
                    'add', 'fix', 'change', 'use', 'convert', 'build'}
    
    # Task nouns that indicate programming objects
    task_nouns = {'code', 'function', 'problem', 'algorithm', 'solution',
                  'array', 'tree', 'string', 'graph', 'list', 'hashmap',
                  'class', 'method', 'loop', 'variable'}
    
    # Clause markers that indicate task specification
    clause_markers = [' to ', ' for ', ' that ']
    
    has_action = any(v in words for v in action_verbs)
    has_task = any(n in words for n in task_nouns)
    has_clause = any(marker in text_lower for marker in clause_markers)
    
    # FIX 4: Require action + task + clause marker
    # e.g., "write code to sort array" ✓
    # e.g., "write code" ✗ (no clause marker)
    if has_action and has_task and has_clause:
        return True
    
    return False
```

> [!NOTE]
> "write code" alone will NOT trigger immediate execution. It must include a clause like "write code to sort the array".

---

### Phase 5: Replace Cooldown with Action Lock

#### [MODIFY] [audio_processor.py](file:///c:/Users/graph/Desktop/PhantomKey/core/audio_processor.py)

**REMOVE:**
```diff
- self.action_cooldown = action_cooldown
- self._last_action_time = 0
- time_since_last = time.time() - self._last_action_time
- if time_since_last < self.action_cooldown:
```

**REPLACE WITH:**
```python
self._action_lock = threading.Lock()
self._executing = False

def _execute_action_async(self, transcript: str, is_cutoff: bool):
    """
    FIX 5: Non-blocking execution via daemon thread.
    Spawns execution in background, never blocks transcription loop.
    """
    if self._executing:
        return  # Already executing
    
    def _run_execution():
        with self._action_lock:
            self._executing = True
            try:
                prompt = transcript
                if is_cutoff:
                    prompt = f"{transcript} [USER_CUTOFF: Make reasonable assumptions]"
                
                if self.on_coding_instruction:
                    self.on_coding_instruction(prompt)
            finally:
                self._executing = False
                # Transition to RESET will happen in main loop
    
    # FIX 5: Spawn daemon thread — never blocks audio/transcription
    self._state = ProcessorState.EXECUTING
    threading.Thread(target=_run_execution, daemon=True).start()
```

---

### Phase 6: Rewrite Transcription Loop

#### [MODIFY] [audio_processor.py](file:///c:/Users/graph/Desktop/PhantomKey/core/audio_processor.py)

New `_transcription_loop()` implementation:

```python
def _transcription_loop(self) -> None:
    """
    Real-time transcription loop with state machine.
    
    State Machine:
    IDLE → (CODING detected) → CODING_ARMED → (prompt ready) → EXECUTING → RESET → IDLE
    
    FIX 1: Silence ONLY resets — NEVER executes.
    FIX 3: Zombie armed states reset after MAX_ARMED_TIME.
    FIX 5: Execution is non-blocking via daemon thread.
    FIX 7: Buffer only cleared after EXECUTING.
    """
    while self._running:
        if self._paused:
            time.sleep(0.1)
            continue
        
        transcript = self.whisper.transcribe()
        current_time = time.time()
        
        # ─────────────────────────────────────────────────────────
        # FIX 1: SILENCE HANDLING — RESET ONLY, NEVER EXECUTE
        # ─────────────────────────────────────────────────────────
        if not transcript or not transcript.strip():
            if self._state == ProcessorState.CODING_ARMED:
                if current_time - self._last_word_time >= self.pause_threshold:
                    # FIX 1: ONLY reset, do NOT execute
                    print("[AudioProcessor] Silence detected — resetting (no execution)")
                    self._previous_state = self._state  # Track for FIX 7
                    self._state = ProcessorState.RESET
            time.sleep(self.transcription_interval)
            continue
        
        # Transcript changed?
        if transcript != self._last_transcript:
            self._last_word_time = current_time
            self._last_transcript = transcript
        
        # ─────────────────────────────────────────────────────────
        # STATE MACHINE LOGIC
        # ─────────────────────────────────────────────────────────
        if self._state == ProcessorState.IDLE:
            # Phase A: Intent detection on every partial (FIX 2)
            is_coding, confidence = self._detect_intent(transcript)
            if is_coding:
                self._previous_state = self._state  # Track for FIX 7
                self._state = ProcessorState.CODING_ARMED
                self._armed_time = current_time
                self._armed_transcript = transcript
                self._last_confidence = confidence
                print(f"[AudioProcessor] 🎯 CODING detected ({confidence:.0%}): \"{transcript}\"")
        
        elif self._state == ProcessorState.CODING_ARMED:
            # ─────────────────────────────────────────────────────
            # FIX 3: Check for zombie armed state
            # ─────────────────────────────────────────────────────
            if current_time - self._armed_time > MAX_ARMED_TIME:
                print(f"[AudioProcessor] ⏰ Armed timeout ({MAX_ARMED_TIME}s) — resetting")
                self._previous_state = self._state  # Track for FIX 7
                self._state = ProcessorState.RESET
                continue
            
            # Update armed transcript and re-classify for latest confidence
            self._armed_transcript = transcript
            _, confidence = self._detect_intent(transcript)
            self._last_confidence = confidence
            
            # Phase B: Check if ready to execute (FIX 2)
            should_exec, is_cutoff = self._should_execute(transcript, confidence)
            if should_exec:
                print(f"[AudioProcessor] 🚀 Executing: \"{transcript}\" (cutoff={is_cutoff})")
                # FIX 5: Non-blocking execution
                self._execute_action_async(transcript, is_cutoff)
        
        elif self._state == ProcessorState.EXECUTING:
            # Wait for execution to complete (non-blocking check)
            if not self._executing:
                self._previous_state = self._state  # Track for FIX 7
                self._state = ProcessorState.RESET
        
        elif self._state == ProcessorState.RESET:
            # FIX 7: Only clear buffer if coming from EXECUTING
            # Preserves follow-up phrases in conversational flow
            if self._previous_state == ProcessorState.EXECUTING:
                self.whisper.clear_buffer()
            self._last_transcript = ""
            self._armed_transcript = ""
            self._last_confidence = 0.0
            self._previous_state = self._state
            self._state = ProcessorState.IDLE
        
        time.sleep(self.transcription_interval)
```

---

### Phase 7: Update Constructor Parameters

#### [MODIFY] [audio_processor.py](file:///c:/Users/graph/Desktop/PhantomKey/core/audio_processor.py)

Update `__init__` to reflect new parameters:

```diff
  def __init__(
      self,
      local_whisper,
      classifier,
      on_coding_instruction: Optional[Callable[[str], None]] = None,
-     transcription_interval: float = 0.5,
+     transcription_interval: float = 0.2,  # Faster for real-time
-     min_phrase_length: int = 3,
-     action_cooldown: float = 2.0,
-     pause_threshold: float = 1.5,
-     min_sentence_length: int = 5,
+     grace_timer: float = 0.4,  # Seconds before cut-off execution
+     pause_threshold: float = 1.0,  # For buffer reset only
      debug: bool = False
  ):
```

---

### Phase 8: Update Tests

#### [MODIFY] [test_audio_processor.py](file:///c:/Users/graph/Desktop/PhantomKey/tests/test_audio_processor.py)

Update tests to validate new state machine behavior:

1. **Rename** `test_action_cooldown` → `test_action_lock`
2. **Add** `test_early_intent_detection` - verify CODING detected from partial transcript
3. **Add** `test_semantic_completeness` - verify heuristics work
4. **Add** `test_cutoff_handling` - verify grace timer triggers with flag
5. **Update** existing tests to not rely on pause-based timing

---

## Verification Plan

### Automated Tests

Run the updated test suite:

```bash
cd c:\Users\graph\Desktop\PhantomKey
python -m pytest tests/test_audio_processor.py -v
```

**Or run directly:**

```bash
python tests/test_audio_processor.py
```

### New Test Cases to Add

| Test Name | Purpose |
|-----------|---------|
| `test_early_intent_detection` | Verify CODING detected from 2-3 word partial |
| `test_semantic_completeness_patterns` | Verify all heuristic patterns |
| `test_cutoff_speech_handling` | Verify grace timer + flag |
| `test_action_lock_not_blockable` | Verify audio capture not blocked |
| `test_state_transitions` | Verify IDLE→ARMED→EXECUTING→RESET |

### Manual Verification

1. Run PhantomKey with audio:
   ```bash
   python main.py --audio --debug
   ```

2. Speak coding commands and observe:
   - Intent detection should log within 200-400ms
   - LLM action should trigger within 500ms of speaking
   - If cut off mid-sentence, should still execute

3. **Expected console output sequence:**
   ```
   [AudioProcessor] 🎯 CODING detected: "use a hashmap"  # ~200ms
   [AudioProcessor] 🚀 Executing: "use a hashmap..." (cutoff=False)  # ~300-500ms
   ```

---

## Files Changed Summary

| File | Change Type | Description |
|------|-------------|-------------|
| [audio_processor.py](file:///c:/Users/graph/Desktop/PhantomKey/core/audio_processor.py) | MODIFY | Major rewrite with state machine |
| [test_audio_processor.py](file:///c:/Users/graph/Desktop/PhantomKey/tests/test_audio_processor.py) | MODIFY | Update tests for new behavior |

---

## Implementation Order

1. **Phase 1**: Add state machine and data structures
2. **Phase 2**: Remove pause-based gating
3. **Phase 3**: Implement dual-phase action logic
4. **Phase 4**: Add semantic completeness heuristics
5. **Phase 5**: Replace cooldown with action lock
6. **Phase 6**: Rewrite transcription loop
7. **Phase 7**: Update constructor parameters
8. **Phase 8**: Update tests
