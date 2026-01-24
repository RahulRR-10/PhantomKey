# PHANTOMKEY v6.0 — Phase-by-Phase Implementation Guide

---

## ⚠️ CRITICAL IMPLEMENTATION NOTES

> **Read these before coding. These prevent the 3 most common runtime failures.**

### 1. Hook Conflict Prevention

**Problem:** Mixing `keyboard`, `mouse`, and `pynput` causes Windows "Hook Chain" conflicts → lag, missed inputs.  
**Solution:** This guide uses **`pynput` exclusively** for all input hooks.

### 2. Audio Threading

**Problem:** `transcribe()` blocks for 200-500ms → freezes entire application.  
**Solution:** Audio processing runs in **daemon threads** (`daemon=True`).

### 3. Indentation Mismatch

**Problem:** AI outputs 4 spaces, user editor may use tabs → `IndentationError`.  
**Solution:** `load_solution()` converts tabs to 4 spaces before buffering.

---

## Prerequisites & Environment Setup

### Required Dependencies

```
pip install mss pyautogui pynput ctypes-windows soundcard faster-whisper openai Pillow numpy
```

> **⚠️ CRITICAL: Hook Conflict Prevention**
> Do NOT mix `keyboard`, `mouse`, and `pynput` libraries. This plan standardizes on **`pynput`** exclusively for all input hooks (hotkeys, monitoring, interrupts). Running multiple hook libraries causes "Hook Chain" conflicts in Windows, leading to lag or missed inputs.

### Project Structure

```
PhantomKey/
├── main.py                    # Entry point & orchestrator
├── config.py                  # Global constants & settings
├── core/
│   ├── __init__.py
│   ├── ghost_hand.py          # Module 1: Motor Control
│   ├── stealth_capture.py     # Module 2: Screen Capture
│   ├── context_brain.py       # Module 3: Session Memory
│   ├── audio_sentry.py        # Module 4: Audio Processing
│   └── control_protocol.py    # Module 5: Hotkey Orchestration
├── utils/
│   ├── __init__.py
│   ├── input_injector.py      # Low-level SendInput wrapper
│   ├── process_mask.py        # Module 6: Process Masquerading
│   ├── text_sanitizer.py      # Markdown stripping
│   └── cleanup.py             # Kill switch logic
├── ai/
│   ├── __init__.py
│   ├── prompt_engine.py       # System prompt construction
│   └── api_client.py          # OpenAI/Claude API wrapper
└── tests/
    ├── test_injector.py
    ├── test_capture.py
    ├── test_audio.py
    └── test_integration.py
```

---

## PHASE 1: Low-Level Input Injection System

### 1.1 — Build `config.py`

```python
# Constants to implement:
TYPING_DELAY_MIN = 0.03          # seconds
TYPING_DELAY_MAX = 0.08          # seconds
PAUSE_DELAY_MIN = 0.2            # natural pause range
PAUSE_DELAY_MAX = 0.6
EXTRA_INFO_FLAG = 0xDEADBEEF     # dwExtraInfo signature
SCANCODE_MAP = {}                # Virtual key to hardware scancode mapping
```

### 1.2 — Build `utils/input_injector.py`

#### Components to Code:

1. **`INPUT` Structure Definition**
   - Define `ctypes.Structure` for `KEYBDINPUT`, `MOUSEINPUT`, `INPUT`
   - Define constants: `INPUT_KEYBOARD = 1`, `KEYEVENTF_SCANCODE = 0x0008`, `KEYEVENTF_KEYUP = 0x0002`

2. **`send_key(char, press=True, release=True)`**
   - Convert character to virtual key code using `VkKeyScanW`
   - Convert virtual key to hardware scancode using `MapVirtualKeyW`
   - Build `INPUT` structure with `dwExtraInfo` flag set
   - Call `SendInput` via `ctypes.windll.user32.SendInput`

3. **`send_string(text)`**
   - Iterate characters, call `send_key` for each
   - Inject random delay between keystrokes (uniform distribution)

4. **`send_backspace(count)`**
   - Send `VK_BACK` scancode `count` times

5. **`send_special_key(vk_code)`**
   - Handle Enter, Tab, Arrow keys via scancode

#### Data Structures:

```python
class KeyboardInput(ctypes.Structure):
    _fields_ = [
        ("wVk", ctypes.c_ushort),
        ("wScan", ctypes.c_ushort),
        ("dwFlags", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))
    ]
```

### 1.3 — Debug Checkpoint: Phase 1

```python
# tests/test_injector.py

def test_single_char_injection():
    # Open Notepad manually
    # Inject 'A', verify it appears
    send_key('A')

def test_string_injection():
    # Inject "Hello World", verify timing variance
    send_string("Hello World")

def test_backspace():
    # Inject "ABC", then 3 backspaces, verify empty
    send_string("ABC")
    send_backspace(3)

def test_scancode_mode():
    # Verify dwExtraInfo is set correctly
    # Use Spy++ or API Monitor to inspect SendInput calls

def test_special_keys():
    # Inject Enter, Tab, verify cursor movement
    send_special_key(VK_RETURN)
    send_special_key(VK_TAB)
```

**Validation Criteria:**

- [ ] Characters appear in Notepad with variable timing
- [ ] No clipboard involvement (Ctrl+V not triggered)
- [ ] Spy++ shows `dwExtraInfo = 0xDEADBEEF`
- [ ] Scancodes used instead of virtual keys

---

## PHASE 2: Ghost Hand Motor Control

### 2.1 — Build `core/ghost_hand.py`

#### Components to Code:

1. **`SolutionBuffer` Class**

   ```python
   class SolutionBuffer:
       def __init__(self):
           self.buffer = ""           # Pending characters to type
           self.cursor_pos = 0        # Current injection position
           self.is_paused = False
           self.lock = threading.Lock()

       def load(self, text: str)
       def pop_char(self) -> str | None
       def clear(self)
       def is_empty(self) -> bool
       def get_remaining(self) -> str
   ```

2. **`VacuumState` Class**

   ```python
   class VacuumState:
       def __init__(self):
           self.active = False

       def should_absorb(self, buffer: SolutionBuffer) -> bool:
           # Returns True if buffer is empty (AI thinking)

       def absorb_keystroke(self, event):
           # Suppress the event, return None
   ```

3. **`ElasticSubstitution` Class**

   ```python
   class ElasticSubstitution:
       def __init__(self, buffer: SolutionBuffer):
           self.buffer = buffer

       def on_key_press(self, event) -> bool:
           # If buffer has content:
           #   1. Suppress original keystroke
           #   2. Inject next char from buffer
           #   3. Return True (event consumed)
           # Else:
           #   Return False (vacuum state)
   ```

4. **`SmartEraser` Class**

   ```python
   class SmartEraser:
       def __init__(self):
           self.current_code = ""     # What's currently "typed"

       def calculate_diff(self, new_code: str) -> tuple[int, str]:
           # Returns (backspaces_needed, new_text_to_inject)
           # Uses difflib or simple suffix matching

       def apply_correction(self, new_code: str):
           # 1. Calculate diff
           # 2. Inject backspaces
           # 3. Inject new text
   ```

5. **`GhostHand` Main Controller**

   ```python
   class GhostHand:
       def __init__(self):
           self.buffer = SolutionBuffer()
           self.vacuum = VacuumState()
           self.elastic = ElasticSubstitution(self.buffer)
           self.eraser = SmartEraser()
           self.keyboard_hook = None
           self.running = False

       def start(self)
       def stop(self)
       def pause(self)
       def resume(self)
       def load_solution(self, code: str):
           # ⚠️ CRITICAL: Indentation Normalization
           # AI output uses 4 spaces, user editor might use tabs
           # Mismatch causes IndentationError when bot types into editor
           clean_code = code.replace("\t", "    ")
           self.buffer.load(clean_code)
       def _keyboard_callback(self, event)
   ```

### 2.2 — Build Keyboard Hook Integration

```python
# In ghost_hand.py

def _install_hook(self):
    # Use pynput or keyboard library
    # keyboard.hook(self._keyboard_callback, suppress=True)
    pass

def _keyboard_callback(self, event):
    # 1. Check if paused → pass through
    # 2. Check vacuum state → absorb
    # 3. Elastic substitution → inject from buffer
    pass
```

### 2.3 — Debug Checkpoint: Phase 2

```python
# tests/test_ghost_hand.py

def test_buffer_load_and_pop():
    buf = SolutionBuffer()
    buf.load("ABC")
    assert buf.pop_char() == 'A'
    assert buf.pop_char() == 'B'

def test_vacuum_state():
    # Load empty buffer, press keys, verify nothing appears
    gh = GhostHand()
    gh.start()
    gh.buffer.clear()
    # Simulate key press, verify suppressed

def test_elastic_substitution():
    # Load "HELLO", press 5 random keys, verify "HELLO" appears
    gh = GhostHand()
    gh.load_solution("HELLO")
    gh.start()
    # Type "XXXXX" → should output "HELLO"

def test_smart_eraser():
    eraser = SmartEraser()
    eraser.current_code = "def foo():"
    backspaces, new_text = eraser.calculate_diff("def bar():")
    assert backspaces == 5  # "foo():" → need to erase
    assert "bar():" in new_text

def test_pause_resume():
    # Verify manual typing works when paused
    gh = GhostHand()
    gh.start()
    gh.pause()
    # Type manually, verify it goes through
```

**Validation Criteria:**

- [ ] Random keys map to buffer characters 1:1
- [ ] Empty buffer = no output (vacuum working)
- [ ] Pause allows manual cursor movement
- [ ] SmartEraser calculates correct diff

---

## PHASE 3: Stealth Screen Capture

### 3.1 — Build `core/stealth_capture.py`

#### Components to Code:

1. **`ScreenCapture` Class**

   ```python
   class ScreenCapture:
       def __init__(self):
           self.sct = mss.mss()       # MSS instance

       def capture_full(self) -> bytes:
           # Capture entire primary monitor
           # Return PNG bytes

       def capture_region(self, x, y, w, h) -> bytes:
           # Capture specific region

       def capture_to_base64(self) -> str:
           # Capture and encode for API
   ```

2. **`EvidenceStack` Class**

   ```python
   class EvidenceStack:
       def __init__(self, max_size=10):
           self.stack = []            # List of base64 images
           self.max_size = max_size
           self.lock = threading.Lock()

       def push(self, image_b64: str):
           # Add to stack, enforce max size (FIFO)

       def flush(self) -> list[str]:
           # Return all images and clear stack

       def peek(self) -> list[str]:
           # Return without clearing

       def is_empty(self) -> bool

       def clear(self)
   ```

3. **`StealthPerception` Controller**

   ```python
   class StealthPerception:
       def __init__(self):
           self.capture = ScreenCapture()
           self.evidence = EvidenceStack()

       def add_evidence(self):
           # Alt+S handler: capture and push
           img = self.capture.capture_to_base64()
           self.evidence.push(img)

       def deploy_evidence(self) -> list[str]:
           # Alt+D handler
           if self.evidence.is_empty():
               # Auto-capture current screen
               return [self.capture.capture_to_base64()]
           return self.evidence.flush()
   ```

### 3.2 — Debug Checkpoint: Phase 3

```python
# tests/test_capture.py

def test_mss_capture():
    cap = ScreenCapture()
    img = cap.capture_full()
    assert len(img) > 0
    # Save to file, verify visually
    with open("test_capture.png", "wb") as f:
        f.write(img)

def test_base64_encoding():
    cap = ScreenCapture()
    b64 = cap.capture_to_base64()
    # Verify valid base64
    import base64
    decoded = base64.b64decode(b64)
    assert decoded[:4] == b'\x89PNG'

def test_evidence_stack():
    stack = EvidenceStack(max_size=3)
    stack.push("img1")
    stack.push("img2")
    stack.push("img3")
    stack.push("img4")  # Should evict img1
    assert len(stack.flush()) == 3
    assert stack.is_empty()

def test_auto_capture_on_empty():
    sp = StealthPerception()
    result = sp.deploy_evidence()
    assert len(result) == 1  # Auto-captured

def test_no_focus_loss():
    # Open target window (browser)
    # Capture screenshot
    # Verify window focus unchanged
    # Use pyautogui.getActiveWindow() before/after
    pass
```

**Validation Criteria:**

- [ ] MSS captures without triggering GetDC hooks
- [ ] Evidence stack FIFO works at max capacity
- [ ] Empty stack triggers auto-capture
- [ ] No focus loss detected in target window

---

## PHASE 4: Context Intelligence & AI Integration

### 4.1 — Build `ai/prompt_engine.py`

#### Components to Code:

1. **`SystemPrompt` Builder**

   ````python
   SYSTEM_PROMPT = """
    You are a coding assistant optimized for text injection. Output ONLY raw code.

    CRITICAL RULES:
    1. NO Markdown (no ```python), NO explanations, NO line numbers.
    2. **IF the provided code is empty or just a function header:**
    - Generate the **FULL, COMPLETE solution** (including necessary imports and helper classes).
    3. **IF the provided code has existing logic:**
    - Output **ONLY** the specific block that needs to be fixed or completed.
    - Do NOT repeat the entire file if you are just fixing one function.
    4. Match the indentation (spaces/tabs) of the existing code exactly.
   """

   def build_prompt(images: list[str], ghost_state: str, audio_context: str) -> list[dict]:
       # Construct messages array for API
       pass
   ````

2. **`PromptBuilder` Class**

   ```python
   class PromptBuilder:
       def __init__(self):
           self.system_prompt = SYSTEM_PROMPT

       def build_vision_request(self, images: list[str], context: str) -> list[dict]:
           # Build multi-image message format

       def build_text_request(self, instruction: str, code_context: str) -> list[dict]:
           # Text-only request format
   ```

### 4.2 — Build `ai/api_client.py`

#### Components to Code:

```python
class AIClient:
    def __init__(self, api_key: str, model: str = "gpt-4o"):
        self.client = openai.OpenAI(api_key=api_key)
        self.model = model

    async def generate(self, messages: list[dict]) -> str:
        # Call API, return raw text
        # Strip any accidental markdown

    def generate_sync(self, messages: list[dict]) -> str:
        # Synchronous version
```

### 4.3 — Build `core/context_brain.py`

#### Components to Code:

1. **`SessionMemory` Class**

   ```python
   class SessionMemory:
       def __init__(self, max_turns=20):
           self.history = []          # List of (role, content) tuples
           self.max_turns = max_turns

       def add_user_turn(self, images: list[str], text: str = ""):
           # Add user message with images

       def add_assistant_turn(self, code: str):
           # Add AI response

       def get_history(self) -> list[dict]:
           # Return formatted for API

       def clear(self):
           self.history = []
   ```

2. **`GhostState` Tracker**

   ```python
   class GhostState:
       def __init__(self):
           self.current_code = ""     # What's been "typed"
           self.cursor_position = 0

       def update(self, new_code: str):
           self.current_code = new_code

       def get_context(self) -> str:
           # Return code context for AI
   ```

3. **`ContextBrain` Controller**

   ```python
   class ContextBrain:
       def __init__(self, ai_client: AIClient):
           self.memory = SessionMemory()
           self.ghost_state = GhostState()
           self.prompt_builder = PromptBuilder()
           self.ai = ai_client

       async def process_evidence(self, images: list[str], audio_context: str = "") -> str:
           # 1. Build prompt with images + ghost state + audio
           # 2. Call AI
           # 3. Sanitize response
           # 4. Update memory
           # 5. Return code
   ```

### 4.4 — Build `utils/text_sanitizer.py`

````python
import re

def sanitize_code(raw_output: str) -> str:
    """
    Cleans raw LLM output into executable code.
    Removes Markdown, line numbers, and handles IDE auto-complete conflicts.
    """
    
    # 1. Remove Markdown code fences (e.g., ```cpp, ```python, ```)
    # Checks for optional language identifier and newline
    code = re.sub(r'```\w*\n?', '', raw_output)
    code = re.sub(r'```', '', code)

    # 2. Remove Line Numbers (e.g., "1. ", "12)", " 1. ")
    # Matches digit(s) followed by dot or parenthesis at start of line
    code = re.sub(r'^\s*\d+[\.\)]\s*', '', code, flags=re.MULTILINE)

    # 3. Trim whitespace
    code = code.strip()

    # 4. SAFETY FIX: Trailing Brace Amputation
    # Solves the "Double Brace" issue where IDEs auto-insert the closing '}'.
    # Logic:
    # - If IDE added '}': Bot stops one char early, code lands perfectly inside.
    # - If IDE did NOT add '}': Code is missing one brace. User types it manually (Natural).
    if code.endswith('}'):
        code = code[:-1]

    return code
````

### 4.5 — Debug Checkpoint: Phase 4

````python
# tests/test_ai_integration.py

def test_sanitizer():
    raw = "```python\ndef foo():\n    pass\n```"
    clean = sanitize_code(raw)
    assert "```" not in clean
    assert clean == "def foo():\n    pass"

def test_prompt_builder():
    pb = PromptBuilder()
    msgs = pb.build_vision_request(["base64img"], "fix the bug")
    assert msgs[0]["role"] == "system"
    assert "image" in str(msgs[1])

def test_session_memory():
    mem = SessionMemory(max_turns=3)
    mem.add_user_turn([], "request 1")
    mem.add_assistant_turn("code 1")
    mem.add_user_turn([], "request 2")
    mem.add_assistant_turn("code 2")
    # Verify truncation

def test_api_call():
    # Mock or real API test
    client = AIClient(api_key="test")
    # Test with simple prompt

def test_context_fusion():
    # Verify ghost state + images combined correctly
    brain = ContextBrain(mock_client)
    brain.ghost_state.update("def foo():\n    ")
    result = await brain.process_evidence(["img1"], "add return statement")
    # Verify context was included
````

**Validation Criteria:**

- [ ] Markdown stripped from all outputs
- [ ] Session memory persists across calls
- [ ] Ghost state included in prompts
- [ ] API returns clean code

---

## PHASE 5: Audio Sentry System

### 5.1 — Build `core/audio_sentry.py`

#### Components to Code:

1. **`AudioStream` Class**

   ```python
   class AudioStream:
       def __init__(self, device_id, sample_rate=16000):
           self.device_id = device_id
           self.sample_rate = sample_rate
           self.buffer = queue.Queue()
           self.running = False

       def start(self):
           # Start capture thread

       def stop(self):
           self.running = False

       def get_chunk(self, duration_sec=3) -> np.ndarray:
           # Return audio chunk for transcription
   ```

2. **`LoopbackCapture` (System Audio)**

   ```python
   class LoopbackCapture(AudioStream):
       def __init__(self):
           # Use soundcard to get default loopback
           import soundcard as sc
           loopback = sc.default_speaker()
           # Configure for loopback recording
   ```

3. **`MicrophoneCapture` (User Whispers)**

   ```python
   class MicrophoneCapture(AudioStream):
       def __init__(self):
           # Use soundcard to get default mic
           import soundcard as sc
           mic = sc.default_microphone()
   ```

4. **`Transcriber` Class**

   ```python
   class Transcriber:
       def __init__(self):
           from faster_whisper import WhisperModel
           self.model = WhisperModel(
               "tiny.en",
               device="cpu",
               compute_type="int8"
           )

       def transcribe(self, audio: np.ndarray) -> str:
           segments, _ = self.model.transcribe(
               audio,
               beam_size=1,
               language="en"
           )
           return " ".join([s.text for s in segments])
   ```

5. **`DensityFilter` Class**

   ```python
   class DensityFilter:
       TIER_A = {"hash map": 5, "binary search": 5, "optimize": 5, "time complexity": 5, "space complexity": 5, "edge case": 4, "recursive": 4, "iterative": 4}
       TIER_B = {"change": 2, "fix": 2, "modify": 2, "update": 2, "add": 2, "remove": 2}
       THRESHOLD = 7

       def __init__(self):
           pass

       def calculate_score(self, text: str) -> int:
           score = 0
           text_lower = text.lower()
           for phrase, points in {**self.TIER_A, **self.TIER_B}.items():
               if phrase in text_lower:
                   score += points
           return score

       def should_trigger(self, text: str) -> bool:
           return self.calculate_score(text) >= self.THRESHOLD
   ```

6. **`ShadowCommander` Class**

   ```python
   class ShadowCommander:
       def __init__(self):
           self.last_command = ""

       def process(self, text: str) -> tuple[bool, str]:
           # Any non-empty text from user mic = command
           if text.strip():
               self.last_command = text.strip()
               return (True, text.strip())
           return (False, "")
   ```

7. **`AudioSentry` Controller**

   ```python
   class AudioSentry:
       def __init__(self, on_hot_swap: callable):
           self.loopback = LoopbackCapture()
           self.mic = MicrophoneCapture()
           self.transcriber = Transcriber()
           self.density_filter = DensityFilter()
           self.shadow_commander = ShadowCommander()
           self.on_hot_swap = on_hot_swap
           self.running = False

       def start(self):
           # ⚠️ CRITICAL: Daemon Threads for Audio Processing
           # transcribe() is a heavy, blocking operation (200-500ms)
           # Running in main loop freezes the application
           # daemon=True ensures threads die when main program exits
           self.running = True
           threading.Thread(target=self._process_loopback, daemon=True).start()
           threading.Thread(target=self._process_mic, daemon=True).start()

       def stop(self):
           self.running = False

       def _process_loopback(self):
           # Continuous loop (runs in daemon thread):
           while self.running:
               # 1. Get audio chunk
               # 2. Transcribe (blocking, but in separate thread)
               # 3. Check density filter
               # 4. If triggered, call on_hot_swap
               pass

       def _process_mic(self):
           # Continuous loop (runs in daemon thread):
           while self.running:
               # 1. Get audio chunk
               # 2. Transcribe (blocking, but in separate thread)
               # 3. Shadow commander (always triggers)
               # 4. Call on_hot_swap
               pass
   ```

### 5.2 — Debug Checkpoint: Phase 5

```python
# tests/test_audio.py

def test_loopback_capture():
    # Play audio from system
    # Verify loopback captures it
    cap = LoopbackCapture()
    cap.start()
    time.sleep(2)
    chunk = cap.get_chunk()
    assert len(chunk) > 0
    cap.stop()

def test_mic_capture():
    # Speak into mic
    # Verify capture
    cap = MicrophoneCapture()
    cap.start()
    time.sleep(2)
    chunk = cap.get_chunk()
    assert len(chunk) > 0
    cap.stop()

def test_transcriber():
    trans = Transcriber()
    # Use test audio file
    audio = load_test_audio("test_phrase.wav")
    text = trans.transcribe(audio)
    assert len(text) > 0

def test_density_filter():
    df = DensityFilter()
    assert df.should_trigger("Can you optimize this using a hash map?") == True
    assert df.should_trigger("How are you doing today?") == False
    assert df.calculate_score("fix the edge case") == 6  # 2 + 4

def test_shadow_commander():
    sc = ShadowCommander()
    triggered, cmd = sc.process("use a dictionary instead")
    assert triggered == True
    assert cmd == "use a dictionary instead"

def test_hot_swap_callback():
    triggered = []
    def on_swap(text):
        triggered.append(text)

    sentry = AudioSentry(on_hot_swap=on_swap)
    # Simulate high-density input
    # Verify callback fired
```

**Validation Criteria:**

- [ ] Loopback captures system audio
- [ ] Mic captures physical input
- [ ] Transcription latency < 0.5s
- [ ] Density filter scores correctly
- [ ] Shadow commander always triggers on mic input
- [ ] Hot-swap callback fires appropriately

---

## PHASE 6: Control Protocol & Hotkeys

### 6.1 — Build `core/control_protocol.py`

#### Components to Code:

1. **`HotkeyManager` Class** _(Using `pynput` — NOT `keyboard` library)_

   ```python
   from pynput import keyboard

   class HotkeyManager:
       def __init__(self):
           self.hotkeys = {}          # Maps pynput combo to callback
           self.listener = None
           self.running = False

       def register(self, combo: str, callback: callable):
           # Convert "alt+s" to pynput format "<alt>+s"
           # e.g., "ctrl+shift+k" → "<ctrl>+<shift>+k"
           pynput_combo = self._convert_combo(combo)
           self.hotkeys[pynput_combo] = callback

       def _convert_combo(self, combo: str) -> str:
           # Convert "alt+s" → "<alt>+s"
           parts = combo.lower().split('+')
           converted = []
           for p in parts:
               if p in ('alt', 'ctrl', 'shift', 'cmd'):
                   converted.append(f'<{p}>')
               else:
                   converted.append(p)
           return '+'.join(converted)

       def start(self):
           self.listener = keyboard.GlobalHotKeys(self.hotkeys)
           self.listener.start()
           self.running = True

       def stop(self):
           if self.listener:
               self.listener.stop()
           self.running = False
   ```

2. **`TouchInterrupt` Monitor** _(Using `pynput` — NOT `mouse` library)_

   ```python
   from pynput import mouse, keyboard

   class TouchInterrupt:
       def __init__(self, on_interrupt: callable, on_resume: callable):
           self.on_interrupt = on_interrupt
           self.on_resume = on_resume
           self.mouse_listener = None
           self.keyboard_listener = None
           self.interrupted = False
           self._nav_keys = {keyboard.Key.left, keyboard.Key.right,
                            keyboard.Key.up, keyboard.Key.down}

       def start(self):
           # Hook mouse clicks using pynput
           self.mouse_listener = mouse.Listener(on_click=self._on_click)
           self.mouse_listener.start()

           # Hook arrow keys using pynput
           self.keyboard_listener = keyboard.Listener(on_press=self._on_key)
           self.keyboard_listener.start()

       def stop(self):
           if self.mouse_listener:
               self.mouse_listener.stop()
           if self.keyboard_listener:
               self.keyboard_listener.stop()

       def _on_click(self, x, y, button, pressed):
           if pressed:  # Mouse button down
               self._trigger_interrupt()

       def _on_key(self, key):
           if key in self._nav_keys:
               self._trigger_interrupt()

       def _trigger_interrupt(self):
           if not self.interrupted:
               self.interrupted = True
               self.on_interrupt()

       def reset(self):
           self.interrupted = False
   ```

3. **`ControlProtocol` Controller**

   ```python
   class ControlProtocol:
       def __init__(self, ghost_hand, perception, brain, audio_sentry, cleanup):
           self.ghost_hand = ghost_hand
           self.perception = perception
           self.brain = brain
           self.audio_sentry = audio_sentry
           self.cleanup = cleanup

           self.hotkey_manager = HotkeyManager()
           self.touch_interrupt = TouchInterrupt(
               on_interrupt=self._on_manual_override,
               on_resume=lambda: None
           )

       def setup(self):
           # Alt+S: Add evidence
           self.hotkey_manager.register('alt+s', self._on_add_evidence)
           # Alt+D: Deploy
           self.hotkey_manager.register('alt+d', self._on_deploy)
           # Ctrl+Shift+K: Kill
           self.hotkey_manager.register('ctrl+shift+k', self._on_kill)

       def start(self):
           self.hotkey_manager.start()
           self.touch_interrupt.start()

       def _on_add_evidence(self):
           self.perception.add_evidence()
           # Optional: play subtle sound/notification

       async def _on_deploy(self):
           # 1. Pause ghost hand
           self.ghost_hand.pause()
           # 2. Get evidence
           images = self.perception.deploy_evidence()
           # 3. Get audio context (if any recent)
           audio_ctx = ""  # From audio sentry
           # 4. Process through brain
           code = await self.brain.process_evidence(images, audio_ctx)
           # 5. Load into ghost hand
           self.ghost_hand.load_solution(code)
           # 6. Resume
           self.touch_interrupt.reset()
           self.ghost_hand.resume()

       def _on_kill(self):
           self.cleanup.execute()

       def _on_manual_override(self):
           self.ghost_hand.pause()
   ```

### 6.2 — Debug Checkpoint: Phase 6

```python
# tests/test_control.py
from pynput.keyboard import Key, Controller as KeyboardController
from pynput.mouse import Controller as MouseController

kb = KeyboardController()
mouse_ctrl = MouseController()

def test_hotkey_registration():
    hm = HotkeyManager()
    triggered = []
    hm.register('alt+t', lambda: triggered.append(True))
    hm.start()
    # Simulate hotkey with pynput controller
    with kb.pressed(Key.alt):
        kb.press('t')
        kb.release('t')
    time.sleep(0.1)
    assert len(triggered) == 1
    hm.stop()

def test_touch_interrupt():
    interrupted = []
    ti = TouchInterrupt(
        on_interrupt=lambda: interrupted.append(True),
        on_resume=lambda: None
    )
    ti.start()
    # Simulate mouse click with pynput
    mouse_ctrl.click(pynput.mouse.Button.left)
    time.sleep(0.1)
    assert len(interrupted) == 1
    ti.stop()

def test_alt_s_adds_evidence():
    cp = ControlProtocol(...)
    cp.setup()
    cp.start()
    with kb.pressed(Key.alt):
        kb.press('s')
        kb.release('s')
    time.sleep(0.1)
    assert not cp.perception.evidence.is_empty()

def test_alt_d_deploys():
    # Full integration test
    # Verify: pause → capture → AI call → load buffer → resume

def test_kill_switch():
    cp = ControlProtocol(...)
    cp.start()
    with kb.pressed(Key.ctrl):
        with kb.pressed(Key.shift):
            kb.press('k')
            kb.release('k')
    # Verify all hooks removed
    # Verify cleanup executed
```

**Validation Criteria:**

- [ ] Alt+S captures screenshot silently
- [ ] Alt+D triggers full pipeline
- [ ] Ctrl+Shift+K kills everything
- [ ] Mouse click pauses ghost hand
- [ ] Arrow keys pause ghost hand
- [ ] Alt+D resumes after interrupt

### 6.3 — Master Trigger Flow Verification (`Alt+D`)

> **Use this sequence diagram to verify your implementation logic is correct.**

```
┌─────────┐     ┌─────────────────┐     ┌────────────┐     ┌───────┐     ┌───────────┐
│  User   │     │ ControlProtocol │     │ Perception │     │ Brain │     │ GhostHand │
└────┬────┘     └────────┬────────┘     └─────┬──────┘     └───┬───┘     └─────┬─────┘
     │                   │                    │                │               │
     │  Alt+D pressed    │                    │                │               │
     │──────────────────>│                    │                │               │
     │                   │                    │                │               │
     │                   │  1. pause()        │                │               │
     │                   │────────────────────────────────────────────────────>│
     │                   │                    │                │               │
     │                   │  2. deploy_evidence()               │               │
     │                   │───────────────────>│                │               │
     │                   │                    │                │               │
     │                   │                    │ Check: Stack   │               │
     │                   │                    │ empty?         │               │
     │                   │                    │ ┌──────────┐   │               │
     │                   │                    │ │ YES:     │   │               │
     │                   │                    │ │ Auto-    │   │               │
     │                   │                    │ │ Capture  │   │               │
     │                   │                    │ └──────────┘   │               │
     │                   │                    │                │               │
     │                   │  images[]          │                │               │
     │                   │<───────────────────│                │               │
     │                   │                    │                │               │
     │                   │  3. process_evidence(images, audio_ctx)             │
     │                   │─────────────────────────────────────>               │
     │                   │                    │                │               │
     │                   │                    │                │ API Call      │
     │                   │                    │                │ (async)       │
     │                   │                    │                │               │
     │                   │  code_string       │                │               │
     │                   │<─────────────────────────────────────               │
     │                   │                    │                │               │
     │                   │  4. load_solution(code)             │               │
     │                   │────────────────────────────────────────────────────>│
     │                   │                    │                │               │
     │                   │                    │                │ Tab → 4 spaces│
     │                   │                    │                │ buffer.load() │
     │                   │                    │                │               │
     │                   │  5. touch_interrupt.reset()         │               │
     │                   │──────────┐         │                │               │
     │                   │          │         │                │               │
     │                   │<─────────┘         │                │               │
     │                   │                    │                │               │
     │                   │  6. resume()       │                │               │
     │                   │────────────────────────────────────────────────────>│
     │                   │                    │                │               │
     │  Ready to type    │                    │                │               │
     │<──────────────────│                    │                │               │
     │                   │                    │                │               │
     │  User types keys  │                    │                │               │
     │──────────────────────────────────────────────────────────────────────>│
     │                   │                    │                │               │
     │                   │                    │                │ Elastic       │
     │                   │                    │                │ Substitution  │
     │                   │                    │                │ (buffer→code) │
     │                   │                    │                │               │
```

**Critical Checkpoints in Flow:**

| Step | Component      | Action                | Failure Mode                                      |
| ---- | -------------- | --------------------- | ------------------------------------------------- |
| 1    | GhostHand      | `paused = True`       | Typing continues during API call                  |
| 2    | Perception     | Return `images[]`     | Empty array if both stack empty AND capture fails |
| 2a   | Perception     | Auto-Capture          | Must not trigger focus loss                       |
| 3    | Brain          | Async API call        | Timeout → return empty string                     |
| 4    | GhostHand      | Tab normalization     | `IndentationError` in target editor               |
| 5    | TouchInterrupt | `interrupted = False` | Manual override stays stuck                       |
| 6    | GhostHand      | `paused = False`      | Buffer loaded but typing never starts             |

---

## PHASE 7: Forensic Stealth & Security

### 7.1 — Build `utils/process_mask.py`

```python
import ctypes
import sys
import os

def mask_process_name(new_name: str = "svchost.exe"):
    """
    Rename the current process in memory.
    Note: This is for Task Manager display only.
    """
    # Method 1: Modify sys.argv[0]
    sys.argv[0] = new_name

    # Method 2: ctypes SetConsoleTitleW (if console app)
    ctypes.windll.kernel32.SetConsoleTitleW(new_name)

    # Method 3: Rename executable on disk (if packaged)
    # Only if running from temp directory

def hide_console_window():
    """Hide the console window."""
    hwnd = ctypes.windll.kernel32.GetConsoleWindow()
    if hwnd:
        ctypes.windll.user32.ShowWindow(hwnd, 0)  # SW_HIDE
```

### 7.2 — Build `utils/cleanup.py`

```python
class Cleanup:
    def __init__(self):
        self.hooks = []
        self.temp_files = []
        self.threads = []

    def register_hook(self, unhook_func: callable):
        self.hooks.append(unhook_func)

    def register_temp_file(self, path: str):
        self.temp_files.append(path)

    def register_thread(self, thread: threading.Thread):
        self.threads.append(thread)

    def execute(self):
        # 1. Unhook all keyboard/mouse hooks
        for unhook in self.hooks:
            try:
                unhook()
            except:
                pass

        # 2. Stop all threads
        for t in self.threads:
            # Signal stop (implementation specific)
            pass

        # 3. Delete temp files
        for f in self.temp_files:
            try:
                os.remove(f)
            except:
                pass

        # 4. Clear sensitive memory
        import gc
        gc.collect()

        # 5. Exit
        sys.exit(0)
```

### 7.3 — Debug Checkpoint: Phase 7

```python
# tests/test_security.py

def test_process_mask():
    mask_process_name("RuntimeBroker.exe")
    # Check Task Manager manually
    # Or use psutil to verify name

def test_console_hidden():
    hide_console_window()
    hwnd = ctypes.windll.kernel32.GetConsoleWindow()
    visible = ctypes.windll.user32.IsWindowVisible(hwnd)
    assert visible == 0

def test_cleanup_hooks():
    cleanup = Cleanup()
    unhooked = []
    cleanup.register_hook(lambda: unhooked.append(True))
    cleanup.execute()
    assert len(unhooked) == 1

def test_temp_file_deletion():
    # Create temp file
    with open("temp_test.txt", "w") as f:
        f.write("test")
    cleanup = Cleanup()
    cleanup.register_temp_file("temp_test.txt")
    cleanup.execute()
    assert not os.path.exists("temp_test.txt")
```

**Validation Criteria:**

- [ ] Process name changed in Task Manager
- [ ] Console window hidden
- [ ] All hooks released on kill
- [ ] Temp files deleted
- [ ] Clean exit with no traces

---

## PHASE 8: Main Orchestrator & Integration

### 8.1 — Build `main.py`

```python
import asyncio
from config import *
from core.ghost_hand import GhostHand
from core.stealth_capture import StealthPerception
from core.context_brain import ContextBrain
from core.audio_sentry import AudioSentry
from core.control_protocol import ControlProtocol
from ai.api_client import AIClient
from utils.process_mask import mask_process_name, hide_console_window
from utils.cleanup import Cleanup

class PhantomKey:
    def __init__(self, api_key: str):
        # Initialize cleanup first
        self.cleanup = Cleanup()

        # Initialize components
        self.ghost_hand = GhostHand()
        self.perception = StealthPerception()
        self.ai_client = AIClient(api_key)
        self.brain = ContextBrain(self.ai_client)

        # Audio sentry with hot-swap callback
        self.audio_sentry = AudioSentry(
            on_hot_swap=self._on_hot_swap
        )

        # Control protocol
        self.control = ControlProtocol(
            ghost_hand=self.ghost_hand,
            perception=self.perception,
            brain=self.brain,
            audio_sentry=self.audio_sentry,
            cleanup=self.cleanup
        )

        # Register cleanup hooks
        self.cleanup.register_hook(self.ghost_hand.stop)
        self.cleanup.register_hook(self.audio_sentry.stop)
        self.cleanup.register_hook(self.control.hotkey_manager.stop)

    async def _on_hot_swap(self, transcript: str):
        """Called when audio triggers a new request."""
        self.ghost_hand.pause()
        self.ghost_hand.buffer.clear()

        # Get current screen as context
        images = [self.perception.capture.capture_to_base64()]

        # Process with audio context
        code = await self.brain.process_evidence(images, transcript)

        # Load new solution
        self.ghost_hand.load_solution(code)
        self.ghost_hand.resume()

    def start(self):
        # Apply stealth
        mask_process_name()
        hide_console_window()

        # Start all components
        self.ghost_hand.start()
        self.audio_sentry.start()
        self.control.setup()
        self.control.start()

        print("PhantomKey Active. Ctrl+Shift+K to exit.")

        # Keep alive
        try:
            while True:
                asyncio.get_event_loop().run_until_complete(
                    asyncio.sleep(1)
                )
        except KeyboardInterrupt:
            self.cleanup.execute()

def main():
    import os
    api_key = os.environ.get("OPENAI_API_KEY", "")
    if not api_key:
        print("Error: OPENAI_API_KEY not set")
        return

    phantom = PhantomKey(api_key)
    phantom.start()

if __name__ == "__main__":
    main()
```

### 8.2 — Debug Checkpoint: Phase 8 (Full Integration)

```python
# tests/test_integration.py

def test_full_pipeline_manual():
    """
    Manual test procedure:
    1. Start PhantomKey
    2. Open Notepad
    3. Press Alt+S to capture
    4. Press Alt+D to deploy
    5. Type random keys
    6. Verify code appears
    7. Click mouse
    8. Verify pause
    9. Press Alt+D
    10. Verify resume
    11. Press Ctrl+Shift+K
    12. Verify clean exit
    """
    pass

def test_audio_hot_swap():
    """
    Manual test procedure:
    1. Start PhantomKey
    2. Play audio with "optimize using hash map"
    3. Verify hot-swap triggers
    4. Verify new code loads
    """
    pass

def test_shadow_commander():
    """
    Manual test procedure:
    1. Start PhantomKey
    2. Mute Zoom/Teams
    3. Whisper "use recursion instead"
    4. Verify command processed
    """
    pass

def test_stress_rapid_deploy():
    """
    Rapid Alt+D presses should not crash.
    """
    phantom = PhantomKey("test_key")
    phantom.start()
    for _ in range(10):
        keyboard.press_and_release('alt+d')
        time.sleep(0.1)
    # Should not crash

def test_memory_leak():
    """
    Run for extended period, monitor memory.
    """
    import psutil
    process = psutil.Process()
    initial_mem = process.memory_info().rss

    phantom = PhantomKey("test_key")
    phantom.start()

    # Simulate 100 captures
    for _ in range(100):
        phantom.perception.add_evidence()
        phantom.perception.evidence.flush()

    final_mem = process.memory_info().rss
    # Memory should not grow significantly
    assert final_mem < initial_mem * 2
```

**Validation Criteria:**

- [ ] All modules initialize without error
- [ ] Full Alt+S → Alt+D pipeline works
- [ ] Audio hot-swap interrupts correctly
- [ ] Kill switch stops everything cleanly
- [ ] No memory leaks after extended use
- [ ] Process hidden in Task Manager

---

## Post-Implementation Checklist

### Security Audit

- [ ] No plaintext API keys in code
- [ ] No debug logs in production
- [ ] Process name masked
- [ ] Console window hidden
- [ ] Temp files deleted on exit

### Performance Benchmarks

- [ ] Keystroke injection latency < 10ms
- [ ] Screen capture latency < 50ms
- [ ] Audio transcription latency < 500ms
- [ ] AI response latency < 2s (network dependent)

### Edge Cases Tested

- [ ] Empty buffer behavior (vacuum state)
- [ ] Rapid key presses
- [ ] Long code solutions (>1000 chars)
- [ ] Multi-monitor capture
- [ ] No microphone available
- [ ] No system audio (headphones)
- [ ] API timeout handling
- [ ] Network disconnection

### Final Build

```powershell
# Package with PyInstaller
pip install pyinstaller
pyinstaller --onefile --noconsole --name svchost main.py
```

---

## Quick Reference: Module Dependencies

```
main.py
├── config.py
├── core/
│   ├── ghost_hand.py ─────────► utils/input_injector.py
│   ├── stealth_capture.py ────► (mss)
│   ├── context_brain.py ──────► ai/api_client.py
│   │                          ► ai/prompt_engine.py
│   │                          ► utils/text_sanitizer.py
│   ├── audio_sentry.py ───────► (soundcard, faster-whisper)
│   └── control_protocol.py ───► (keyboard, mouse)
└── utils/
    ├── process_mask.py
    └── cleanup.py
```

---

## Execution Order Summary

| Phase | Module                      | Depends On    | Output               |
| ----- | --------------------------- | ------------- | -------------------- |
| 1     | input_injector.py           | None          | SendInput wrapper    |
| 2     | ghost_hand.py               | Phase 1       | Typing controller    |
| 3     | stealth_capture.py          | None          | Screen capture       |
| 4     | context_brain.py, ai/\*     | Phase 3       | AI integration       |
| 5     | audio_sentry.py             | None          | Audio processing     |
| 6     | control_protocol.py         | Phase 2,3,4,5 | Hotkey orchestration |
| 7     | process_mask.py, cleanup.py | None          | Security layer       |
| 8     | main.py                     | All phases    | Full integration     |
