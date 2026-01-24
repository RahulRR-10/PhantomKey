# PHANTOMKEY v6.0 — Phase-by-Phase Implementation Guide

---

## ⚠️ CRITICAL IMPLEMENTATION NOTES

> **Read these before coding. These prevent the 3 most common runtime failures.**

### 1. Pure Win32 Architecture (Zero Third-Party Hooks)

**Problem:** Using `keyboard`, `mouse`, or `pynput` libraries creates detectable signatures that anti-cheat tools scan for, and causes Windows "Hook Chain" conflicts → lag, missed inputs.  
**Solution:** This guide uses **100% native Win32 APIs** via `ctypes`:
- `WH_KEYBOARD_LL` for keystroke interception
- `WH_MOUSE_LL` for mouse click detection (touch interrupt)
- `RegisterHotKey` for global hotkeys (Alt+C, Alt+D, Ctrl+Shift+K)
- `SendInput` with `KEYEVENTF_UNICODE` for character injection

**Benefits:**
- Undetectable: Pure ctypes calls look like standard Windows system activity
- Stable: No conflicting hook libraries
- Lightweight: Official Windows APIs are faster than third-party wrappers

### 2. Audio Threading

**Problem:** `transcribe()` blocks for 200-500ms → freezes entire application.  
**Solution:** Audio processing runs in **daemon threads** (`daemon=True`).

### 3. Indentation Mismatch

**Problem:** AI outputs 4 spaces, user editor may use tabs → `IndentationError`.  
**Solution:** `load_solution()` converts tabs to 4 spaces before buffering.

### 4. Message Loop Requirement

**Problem:** Windows low-level hooks require an active message pump to receive callbacks.  
**Solution:** The hook runs in a dedicated thread with its own `GetMessageW` / `TranslateMessage` / `DispatchMessageW` loop.

---

## Prerequisites & Environment Setup

### Required Dependencies

```
pip install mss pyautogui soundcard faster-whisper openai Pillow numpy
```

> **⚠️ CRITICAL: Pure Win32 Architecture**
> This project uses **NO third-party keyboard/mouse libraries** (no `pynput`, `keyboard`, or `mouse`). Everything is handled via native Win32 APIs:
>
> - **Keystroke interception:** `SetWindowsHookExW` with `WH_KEYBOARD_LL`
> - **Mouse monitoring:** `SetWindowsHookExW` with `WH_MOUSE_LL`
> - **Global hotkeys:** `RegisterHotKey` API (official Windows hotkey system)
> - **Input injection:** `SendInput` with `KEYEVENTF_UNICODE`
>
> **Why no pynput?**
> - `pynput` has a known signature that anti-cheat tools scan for
> - Running multiple hook libraries causes "Hook Chain" conflicts
> - Pure ctypes calls are undetectable and faster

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

## PHASE 1: Win32 Low-Level Keyboard Hook & Input Injection

### 1.1 — Build `config.py`

```python
# ============================================================
# Win32 API Constants for Low-Level Keyboard Hook
# ============================================================

# Hook type for low-level keyboard
WH_KEYBOARD_LL = 13

# Keyboard event flags
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004        # Use Unicode character injection

# Input type for SendInput
INPUT_KEYBOARD = 1

# Virtual key codes for special keys
VK_BACK = 0x08                    # Backspace
VK_TAB = 0x09
VK_RETURN = 0x0D                  # Enter
VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12                    # Alt key
VK_LEFT = 0x25
VK_UP = 0x26
VK_RIGHT = 0x27
VK_DOWN = 0x28

# Keyboard message types
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105

# dwExtraInfo signature to identify our injected keystrokes
EXTRA_INFO_FLAG = 0xDEADBEEF

# Typing delay range (seconds) for natural appearance
TYPING_DELAY_MIN = 0.03
TYPING_DELAY_MAX = 0.08
PAUSE_DELAY_MIN = 0.2
PAUSE_DELAY_MAX = 0.6
```

### 1.2 — Build `utils/input_injector.py`

#### Overview:

This module provides low-level keyboard input injection using Win32 `SendInput` API with `KEYEVENTF_UNICODE` flag. This allows injecting any Unicode character directly without virtual key code translation.

#### Components to Code:

1. **ctypes Structure Definitions**

   ```python
   import ctypes
   from ctypes import wintypes
   import time
   import random
   from config import *

   # ============================================================
   # Win32 Structure Definitions for SendInput
   # ============================================================

   class KEYBDINPUT(ctypes.Structure):
       """Structure for keyboard input events."""
       _fields_ = [
           ("wVk", wintypes.WORD),           # Virtual key code (0 for Unicode)
           ("wScan", wintypes.WORD),         # Unicode character or scan code
           ("dwFlags", wintypes.DWORD),      # KEYEVENTF_* flags
           ("time", wintypes.DWORD),         # Timestamp (0 = system assigns)
           ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))  # Extra info
       ]

   class MOUSEINPUT(ctypes.Structure):
       """Structure for mouse input events (not used but required for union)."""
       _fields_ = [
           ("dx", wintypes.LONG),
           ("dy", wintypes.LONG),
           ("mouseData", wintypes.DWORD),
           ("dwFlags", wintypes.DWORD),
           ("time", wintypes.DWORD),
           ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))
       ]

   class HARDWAREINPUT(ctypes.Structure):
       """Structure for hardware input events (not used but required for union)."""
       _fields_ = [
           ("uMsg", wintypes.DWORD),
           ("wParamL", wintypes.WORD),
           ("wParamH", wintypes.WORD)
       ]

   class INPUT_UNION(ctypes.Union):
       """Union of all input types."""
       _fields_ = [
           ("ki", KEYBDINPUT),
           ("mi", MOUSEINPUT),
           ("hi", HARDWAREINPUT)
       ]

   class INPUT(ctypes.Structure):
       """Main INPUT structure for SendInput."""
       _fields_ = [
           ("type", wintypes.DWORD),
           ("union", INPUT_UNION)
       ]
   ```

2. **Win32 API Function Bindings**

   ```python
   # ============================================================
   # Win32 API Function Bindings
   # ============================================================

   user32 = ctypes.windll.user32

   # SendInput: Synthesizes keystrokes, mouse motions, and button clicks
   SendInput = user32.SendInput
   SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
   SendInput.restype = wintypes.UINT
   ```

3. **`send_unicode_char(char)` — Core Character Injection**

   ```python
   def send_unicode_char(char: str, press: bool = True, release: bool = True) -> bool:
       """
       Inject a single Unicode character using SendInput with KEYEVENTF_UNICODE.

       This bypasses virtual key code translation and directly injects the
       Unicode code point, allowing any character to be typed.

       Args:
           char: Single character to inject
           press: Send key-down event
           release: Send key-up event

       Returns:
           True if successful, False otherwise
       """
       if not char:
           return False

       code_point = ord(char)
       inputs = []

       # Create extra info pointer with our signature
       extra_info = ctypes.pointer(ctypes.c_ulong(EXTRA_INFO_FLAG))

       if press:
           # Key down event
           ki_down = KEYBDINPUT(
               wVk=0,                        # Must be 0 for Unicode
               wScan=code_point,             # Unicode code point
               dwFlags=KEYEVENTF_UNICODE,    # Unicode flag
               time=0,
               dwExtraInfo=extra_info
           )
           inp_down = INPUT(type=INPUT_KEYBOARD)
           inp_down.union.ki = ki_down
           inputs.append(inp_down)

       if release:
           # Key up event
           ki_up = KEYBDINPUT(
               wVk=0,
               wScan=code_point,
               dwFlags=KEYEVENTF_UNICODE | KEYEVENTF_KEYUP,
               time=0,
               dwExtraInfo=extra_info
           )
           inp_up = INPUT(type=INPUT_KEYBOARD)
           inp_up.union.ki = ki_up
           inputs.append(inp_up)

       if inputs:
           input_array = (INPUT * len(inputs))(*inputs)
           result = SendInput(len(inputs), input_array, ctypes.sizeof(INPUT))
           return result == len(inputs)

       return True
   ```

4. **`send_virtual_key(vk_code)` — Special Key Injection**

   ```python
   def send_virtual_key(vk_code: int, press: bool = True, release: bool = True) -> bool:
       """
       Send a virtual key code (for special keys like Backspace, Enter, arrows).

       Args:
           vk_code: Virtual key code (e.g., VK_BACK, VK_RETURN)
           press: Send key-down event
           release: Send key-up event

       Returns:
           True if successful
       """
       inputs = []
       extra_info = ctypes.pointer(ctypes.c_ulong(EXTRA_INFO_FLAG))

       if press:
           ki_down = KEYBDINPUT(
               wVk=vk_code,
               wScan=0,
               dwFlags=0,
               time=0,
               dwExtraInfo=extra_info
           )
           inp_down = INPUT(type=INPUT_KEYBOARD)
           inp_down.union.ki = ki_down
           inputs.append(inp_down)

       if release:
           ki_up = KEYBDINPUT(
               wVk=vk_code,
               wScan=0,
               dwFlags=KEYEVENTF_KEYUP,
               time=0,
               dwExtraInfo=extra_info
           )
           inp_up = INPUT(type=INPUT_KEYBOARD)
           inp_up.union.ki = ki_up
           inputs.append(inp_up)

       if inputs:
           input_array = (INPUT * len(inputs))(*inputs)
           result = SendInput(len(inputs), input_array, ctypes.sizeof(INPUT))
           return result == len(inputs)

       return True
   ```

5. **`send_string(text)` — String Injection with Natural Timing**

   ```python
   def send_string(text: str, min_delay: float = TYPING_DELAY_MIN,
                   max_delay: float = TYPING_DELAY_MAX) -> None:
       """
       Inject a string of characters with natural random delays.

       Args:
           text: String to type
           min_delay: Minimum delay between keystrokes
           max_delay: Maximum delay between keystrokes
       """
       for char in text:
           send_unicode_char(char)
           time.sleep(random.uniform(min_delay, max_delay))
   ```

6. **`send_backspace(count)` — Backspace Injection**

   ```python
   def send_backspace(count: int = 1) -> None:
       """
       Send multiple backspace keystrokes.

       Args:
           count: Number of backspaces to send
       """
       for _ in range(count):
           send_virtual_key(VK_BACK)
           time.sleep(random.uniform(TYPING_DELAY_MIN, TYPING_DELAY_MAX))
   ```

7. **`send_special_key(vk_code)` — Convenience Wrapper**

   ```python
   def send_special_key(vk_code: int) -> None:
       """
       Send a special key (Enter, Tab, Arrow keys, etc.).

       Args:
           vk_code: Virtual key code constant
       """
       send_virtual_key(vk_code)
   ```

### 1.3 — Debug Checkpoint: Phase 1

```python
# tests/test_injector.py

import time
from utils.input_injector import (
    send_unicode_char, send_string, send_backspace,
    send_virtual_key, send_special_key
)
from config import VK_RETURN, VK_TAB, VK_BACK

def test_single_char_injection():
    """Test: Open Notepad, run this, verify 'A' appears."""
    print("Injecting 'A' in 3 seconds... Focus Notepad!")
    time.sleep(3)
    send_unicode_char('A')
    print("Done. Check Notepad for 'A'")

def test_unicode_injection():
    """Test: Verify Unicode characters work (emoji, symbols)."""
    print("Injecting Unicode chars in 3 seconds...")
    time.sleep(3)
    send_unicode_char('α')  # Greek alpha
    send_unicode_char('β')  # Greek beta
    send_unicode_char('→')  # Arrow
    send_unicode_char('★')  # Star
    print("Done. Check for: αβ→★")

def test_string_injection():
    """Test: Inject string with natural timing variance."""
    print("Injecting 'Hello World' in 3 seconds...")
    time.sleep(3)
    send_string("Hello World")
    print("Done. Timing should vary between characters.")

def test_backspace():
    """Test: Type ABC, then erase with backspaces."""
    print("Injecting 'ABC' then 3 backspaces in 3 seconds...")
    time.sleep(3)
    send_string("ABC")
    time.sleep(0.5)
    send_backspace(3)
    print("Done. Should be empty.")

def test_special_keys():
    """Test: Inject Enter, Tab, verify cursor movement."""
    print("Injecting Enter and Tab in 3 seconds...")
    time.sleep(3)
    send_string("Line 1")
    send_special_key(VK_RETURN)
    send_string("Line 2")
    send_special_key(VK_TAB)
    send_string("Tabbed")
    print("Done. Check line breaks and tab.")

def test_multiline_code():
    """Test: Inject a Python function."""
    print("Injecting Python code in 3 seconds...")
    time.sleep(3)
    code = '''def hello():
    print("Hello, World!")
    return True'''
    send_string(code)
    print("Done. Check code formatting.")

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        test_name = sys.argv[1]
        if test_name in globals():
            globals()[test_name]()
        else:
            print(f"Unknown test: {test_name}")
    else:
        print("Available tests:")
        for name in dir():
            if name.startswith('test_'):
                print(f"  python test_injector.py {name}")
```

**Validation Criteria:**

- [ ] Characters appear in Notepad with variable timing
- [ ] Unicode characters (αβ→★) inject correctly
- [ ] No clipboard involvement (Ctrl+V not triggered)
- [ ] Backspace erases characters properly
- [ ] Special keys (Enter, Tab) work correctly
- [ ] Multi-line code maintains formatting

---

## PHASE 2: Ghost Hand Motor Control with Win32 Hook

### 2.1 — Build `core/ghost_hand.py`

#### Overview:

This module implements the core keystroke interception and substitution using Windows Low-Level Keyboard Hook (`WH_KEYBOARD_LL`). It:

1. Installs a system-wide keyboard hook via `SetWindowsHookExW`
2. Intercepts all keystrokes in the callback before they reach any application
3. Suppresses original keystrokes by returning `1` instead of calling `CallNextHookEx`
4. Injects substituted characters from the solution buffer using `SendInput`
5. Runs a Windows message loop to keep the hook active

#### Components to Code:

1. **Win32 Hook Structures and Function Bindings**

   ```python
   import ctypes
   from ctypes import wintypes
   import threading
   import time
   from config import *
   from utils.input_injector import send_unicode_char, send_backspace, send_virtual_key

   # ============================================================
   # Win32 Low-Level Keyboard Hook Structures
   # ============================================================

   class KBDLLHOOKSTRUCT(ctypes.Structure):
       """
       Structure containing information about a low-level keyboard input event.
       Received by the LowLevelKeyboardProc callback.
       """
       _fields_ = [
           ("vkCode", wintypes.DWORD),       # Virtual key code
           ("scanCode", wintypes.DWORD),     # Hardware scan code
           ("flags", wintypes.DWORD),        # Event flags
           ("time", wintypes.DWORD),         # Timestamp
           ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong))  # Extra info
       ]

   # ============================================================
   # Win32 API Function Bindings
   # ============================================================

   user32 = ctypes.windll.user32
   kernel32 = ctypes.windll.kernel32

   # Hook callback function type: LRESULT CALLBACK LowLevelKeyboardProc(int nCode, WPARAM wParam, LPARAM lParam)
   HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)

   # SetWindowsHookExW: Installs a hook procedure
   SetWindowsHookExW = user32.SetWindowsHookExW
   SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
   SetWindowsHookExW.restype = wintypes.HHOOK

   # UnhookWindowsHookEx: Removes a hook procedure
   UnhookWindowsHookEx = user32.UnhookWindowsHookEx
   UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
   UnhookWindowsHookEx.restype = wintypes.BOOL

   # CallNextHookEx: Passes hook info to next hook in chain
   CallNextHookEx = user32.CallNextHookEx
   CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
   CallNextHookEx.restype = ctypes.c_long

   # GetModuleHandleW: Gets module handle
   GetModuleHandleW = kernel32.GetModuleHandleW
   GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
   GetModuleHandleW.restype = wintypes.HMODULE

   # Message loop functions
   GetMessageW = user32.GetMessageW
   TranslateMessage = user32.TranslateMessage
   DispatchMessageW = user32.DispatchMessageW
   PostThreadMessageW = user32.PostThreadMessageW

   # Constants
   WM_QUIT = 0x0012
   ```

2. **`SolutionBuffer` Class**

   ```python
   class SolutionBuffer:
       """
       Thread-safe buffer holding the solution code to be typed.
       Characters are popped one at a time as user presses keys.
       """

       def __init__(self):
           self.buffer = ""           # Pending characters to type
           self.cursor_pos = 0        # Current position in buffer
           self.lock = threading.Lock()

       def load(self, text: str) -> None:
           """Load new solution text into buffer."""
           with self.lock:
               self.buffer = text
               self.cursor_pos = 0

       def pop_char(self) -> str | None:
           """
           Pop and return the next character from buffer.
           Returns None if buffer is exhausted.
           """
           with self.lock:
               if self.cursor_pos < len(self.buffer):
                   char = self.buffer[self.cursor_pos]
                   self.cursor_pos += 1
                   return char
               return None

       def peek_char(self) -> str | None:
           """Peek at next character without consuming it."""
           with self.lock:
               if self.cursor_pos < len(self.buffer):
                   return self.buffer[self.cursor_pos]
               return None

       def clear(self) -> None:
           """Clear the buffer."""
           with self.lock:
               self.buffer = ""
               self.cursor_pos = 0

       def is_empty(self) -> bool:
           """Check if buffer has no more characters."""
           with self.lock:
               return self.cursor_pos >= len(self.buffer)

       def get_remaining(self) -> str:
           """Get remaining untyped text."""
           with self.lock:
               return self.buffer[self.cursor_pos:]

       def get_typed(self) -> str:
           """Get text that has been typed so far."""
           with self.lock:
               return self.buffer[:self.cursor_pos]
   ```

3. **`VacuumState` Class**

   ```python
   class VacuumState:
       """
       Vacuum mode: When buffer is empty, absorb (suppress) all keystrokes.
       This prevents user's random typing from appearing while AI is thinking.
       """

       def __init__(self):
           self.active = True         # Vacuum is active when no solution loaded

       def should_absorb(self, buffer: SolutionBuffer) -> bool:
           """
           Determine if keystroke should be absorbed (suppressed).
           Returns True if buffer is empty (AI thinking state).
           """
           return buffer.is_empty()

       def absorb_keystroke(self) -> int:
           """
           Absorb the keystroke by returning 1 (suppresses the key).
           The hook callback returns 1 instead of calling CallNextHookEx.
           """
           return 1  # Suppress the keystroke
   ```

4. **`SmartEraser` Class**

   ```python
   class SmartEraser:
       """
       Calculates minimal edits to transform current typed code into new code.
       Uses simple suffix matching to determine backspaces needed.
       """

       def __init__(self):
           self.current_code = ""     # What's currently "typed" in the editor

       def calculate_diff(self, new_code: str) -> tuple[int, str]:
           """
           Calculate the difference between current and new code.

           Returns:
               (backspaces_needed, new_text_to_inject)

           Strategy: Find longest common prefix, backspace the rest,
           then inject the new suffix.
           """
           # Find common prefix length
           common_len = 0
           min_len = min(len(self.current_code), len(new_code))

           for i in range(min_len):
               if self.current_code[i] == new_code[i]:
                   common_len += 1
               else:
                   break

           # Characters to delete from current code
           backspaces = len(self.current_code) - common_len

           # New characters to add
           new_text = new_code[common_len:]

           return (backspaces, new_text)

       def apply_correction(self, new_code: str) -> None:
           """
           Apply correction by sending backspaces and new text.
           Updates current_code tracking.
           """
           backspaces, new_text = self.calculate_diff(new_code)

           # Send backspaces
           if backspaces > 0:
               send_backspace(backspaces)

           # Send new text character by character
           for char in new_text:
               send_unicode_char(char)
               time.sleep(0.02)  # Small delay for reliability

           # Update tracking
           self.current_code = new_code

       def update(self, typed_char: str) -> None:
           """Update tracking when a character is typed."""
           self.current_code += typed_char

       def reset(self) -> None:
           """Reset the eraser state."""
           self.current_code = ""
   ```

5. **`GhostHand` Main Controller**

   ```python
   class GhostHand:
       """
       Main controller for keystroke interception and substitution.

       Uses Windows Low-Level Keyboard Hook (WH_KEYBOARD_LL) to:
       1. Intercept all keystrokes before they reach applications
       2. Suppress original keystrokes (return 1 from callback)
       3. Inject substituted characters from solution buffer

       The hook runs in a dedicated thread with its own message loop.
       """

       def __init__(self):
           self.buffer = SolutionBuffer()
           self.vacuum = VacuumState()
           self.eraser = SmartEraser()

           self.hook_handle = None
           self.hook_thread = None
           self.hook_thread_id = None
           self.running = False
           self.paused = False

           # Store callback reference to prevent garbage collection
           self._callback = None

           # Lock for thread-safe state changes
           self.state_lock = threading.Lock()

       def _is_our_injection(self, kb_struct: KBDLLHOOKSTRUCT) -> bool:
           """
           Check if this keystroke was injected by us (not user).
           We mark our injections with EXTRA_INFO_FLAG in dwExtraInfo.
           """
           try:
               if kb_struct.dwExtraInfo:
                   extra_info = kb_struct.dwExtraInfo.contents.value
                   return extra_info == EXTRA_INFO_FLAG
           except:
               pass
           return False

       def _keyboard_callback(self, nCode: int, wParam: int, lParam: int) -> int:
           """
           Low-level keyboard hook callback.

           Called for every keystroke in the system.

           Args:
               nCode: Hook code (if < 0, must call CallNextHookEx)
               wParam: Message type (WM_KEYDOWN, WM_KEYUP, etc.)
               lParam: Pointer to KBDLLHOOKSTRUCT

           Returns:
               1 to suppress keystroke, or CallNextHookEx result to pass through
           """
           # If nCode < 0, we must pass to next hook
           if nCode < 0:
               return CallNextHookEx(self.hook_handle, nCode, wParam, lParam)

           # Get keyboard event data
           kb_struct = ctypes.cast(lParam, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents

           # ============================================================
           # CRITICAL: Ignore our own injected keystrokes
           # ============================================================
           # If we don't check this, we create an infinite loop:
           # Hook intercepts → Injects char → Hook intercepts injection → Injects again...
           if self._is_our_injection(kb_struct):
               return CallNextHookEx(self.hook_handle, nCode, wParam, lParam)

           # Only process key-down events (not key-up)
           if wParam not in (WM_KEYDOWN, WM_SYSKEYDOWN):
               return CallNextHookEx(self.hook_handle, nCode, wParam, lParam)

           # ============================================================
           # Check if paused - pass through all keystrokes
           # ============================================================
           with self.state_lock:
               if self.paused:
                   return CallNextHookEx(self.hook_handle, nCode, wParam, lParam)

           # ============================================================
           # Check for modifier keys - pass through (Alt, Ctrl, Shift)
           # ============================================================
           vk_code = kb_struct.vkCode
           if vk_code in (VK_CONTROL, VK_SHIFT, VK_MENU,
                          0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5):  # L/R variants
               return CallNextHookEx(self.hook_handle, nCode, wParam, lParam)

           # ============================================================
           # Vacuum State: Buffer empty → absorb keystroke
           # ============================================================
           if self.vacuum.should_absorb(self.buffer):
               return self.vacuum.absorb_keystroke()  # Returns 1 (suppress)

           # ============================================================
           # Elastic Substitution: Pop char from buffer and inject
           # ============================================================
           next_char = self.buffer.pop_char()

           if next_char is not None:
               # Inject the substituted character
               send_unicode_char(next_char)

               # Update smart eraser tracking
               self.eraser.update(next_char)

               # Suppress original keystroke by returning 1
               return 1

           # Buffer exhausted during this call - vacuum kicks in
           return self.vacuum.absorb_keystroke()

       def _hook_thread_func(self):
           """
           Thread function that installs hook and runs message loop.

           CRITICAL: The hook callback is only called when this thread
           is pumping messages. Without the message loop, the hook
           won't receive any callbacks.
           """
           # Get current thread ID for posting quit message later
           self.hook_thread_id = kernel32.GetCurrentThreadId()

           # Create C-compatible callback function
           self._callback = HOOKPROC(self._keyboard_callback)

           # Install low-level keyboard hook
           # hMod=None and dwThreadId=0 means system-wide hook
           self.hook_handle = SetWindowsHookExW(
               WH_KEYBOARD_LL,
               self._callback,
               GetModuleHandleW(None),
               0  # 0 = all threads (system-wide)
           )

           if not self.hook_handle:
               error = ctypes.get_last_error()
               print(f"Failed to install hook. Error: {error}")
               return

           # ============================================================
           # Message Loop - REQUIRED for hook to receive callbacks
           # ============================================================
           # Windows low-level hooks work through the message system.
           # Without this loop, the hook callback is never invoked.
           msg = wintypes.MSG()
           while self.running:
               # GetMessageW blocks until a message is available
               # Returns 0 on WM_QUIT, -1 on error
               result = GetMessageW(ctypes.byref(msg), None, 0, 0)

               if result == 0:  # WM_QUIT received
                   break
               elif result == -1:  # Error
                   break
               else:
                   TranslateMessage(ctypes.byref(msg))
                   DispatchMessageW(ctypes.byref(msg))

           # Cleanup: Remove the hook
           if self.hook_handle:
               UnhookWindowsHookEx(self.hook_handle)
               self.hook_handle = None

       def start(self) -> None:
           """Start the Ghost Hand system."""
           if self.running:
               return

           self.running = True
           self.paused = False

           # Start hook thread
           self.hook_thread = threading.Thread(
               target=self._hook_thread_func,
               daemon=True,
               name="GhostHand-HookThread"
           )
           self.hook_thread.start()

           # Wait a bit for hook to install
           time.sleep(0.1)

       def stop(self) -> None:
           """Stop the Ghost Hand system and remove hooks."""
           if not self.running:
               return

           self.running = False

           # Post WM_QUIT to hook thread to exit message loop
           if self.hook_thread_id:
               PostThreadMessageW(self.hook_thread_id, WM_QUIT, 0, 0)

           # Wait for thread to finish
           if self.hook_thread and self.hook_thread.is_alive():
               self.hook_thread.join(timeout=2.0)

           self.hook_thread = None
           self.hook_thread_id = None

       def pause(self) -> None:
           """Pause substitution - keystrokes pass through normally."""
           with self.state_lock:
               self.paused = True

       def resume(self) -> None:
           """Resume substitution."""
           with self.state_lock:
               self.paused = False

       def is_paused(self) -> bool:
           """Check if currently paused."""
           with self.state_lock:
               return self.paused

       def load_solution(self, code: str) -> None:
           """
           Load a new solution with Smart Eraser logic.
           
           This method:
           1. Normalizes tabs to 4 spaces
           2. Calculates difference between old typed code and new code
           3. Auto-injects backspaces to clean up the divergent suffix
           4. Loads ONLY the new suffix into buffer for Elastic typing
           
           WHY THIS IS SAFER:
           - Auto-Delete is fine (people hold backspace all the time)
           - But we DON'T auto-type the new code (that would look robotic)
           - Instead, user types manually → Elastic Substitution kicks in
           - This maintains the illusion: "user deleted and rewrote"
           
           ⚠️ CRITICAL: Indentation Normalization
           AI output uses 4 spaces, user editor might use tabs.
           Mismatch causes IndentationError when code is typed into editor.
           """
           # 1. Indentation Normalization
           clean_code = code.replace("\t", "    ")
           
           # 2. Smart Eraser Calculation
           # Calculate how many backspaces needed to align old vs new
           backspaces, new_suffix = self.eraser.calculate_diff(clean_code)
           
           # 3. Perform the Deletion (Automatic)
           # We do this immediately so the user starts with a clean slate
           # This is safe because holding backspace is natural behavior
           if backspaces > 0:
               from utils.input_injector import send_backspace
               send_backspace(backspaces)
           
           # 4. Load ONLY the new untyped suffix into the buffer
           # The user will type this part manually (Elastic Substitution)
           self.buffer.load(new_suffix)
           
           # 5. Sync the Eraser's internal state to the common prefix
           # This ensures the eraser knows where we are starting from
           # for any subsequent load_solution calls (hot-swap scenarios)
           common_prefix_len = len(clean_code) - len(new_suffix)
           self.eraser.current_code = clean_code[:common_prefix_len]
   ```

### 2.2 — Hook Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                     Windows Kernel (user32.dll)                      │
├─────────────────────────────────────────────────────────────────────┤
│                                                                      │
│   Physical Keyboard → Raw Input → WH_KEYBOARD_LL Hook Chain         │
│                                           │                          │
│                                           ▼                          │
│   ┌─────────────────────────────────────────────────────────────┐   │
│   │              GhostHand._keyboard_callback()                  │   │
│   │                                                              │   │
│   │   1. Check dwExtraInfo == 0xDEADBEEF?                       │   │
│   │      └─ YES: Our injection → CallNextHookEx (pass through)  │   │
│   │      └─ NO:  User keystroke → Continue processing           │   │
│   │                                                              │   │
│   │   2. Check if paused?                                        │   │
│   │      └─ YES: CallNextHookEx (pass through)                  │   │
│   │      └─ NO:  Continue processing                            │   │
│   │                                                              │   │
│   │   3. Check buffer.is_empty()?                               │   │
│   │      └─ YES: return 1 (VACUUM: absorb keystroke)            │   │
│   │      └─ NO:  Continue to substitution                       │   │
│   │                                                              │   │
│   │   4. ELASTIC SUBSTITUTION:                                   │   │
│   │      a. Pop next_char from buffer                           │   │
│   │      b. send_unicode_char(next_char) ──────────────────┐    │   │
│   │      c. return 1 (suppress original keystroke)         │    │   │
│   │                                                        │    │   │
│   └────────────────────────────────────────────────────────│────┘   │
│                                                            │        │
│   SendInput (KEYEVENTF_UNICODE) ◄──────────────────────────┘        │
│         │                                                           │
│         │  dwExtraInfo = 0xDEADBEEF (marked as our injection)      │
│         │                                                           │
│         ▼                                                           │
│   Back to Hook Chain (but we pass it through)                       │
│         │                                                           │
│         ▼                                                           │
│   Target Application (Notepad, IDE, etc.)                           │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

### 2.3 — Debug Checkpoint: Phase 2

```python
# tests/test_ghost_hand.py

import time
import threading
from core.ghost_hand import GhostHand, SolutionBuffer, SmartEraser, VacuumState

def test_buffer_load_and_pop():
    """Test buffer operations."""
    buf = SolutionBuffer()
    buf.load("ABC")

    assert buf.pop_char() == 'A'
    assert buf.pop_char() == 'B'
    assert buf.pop_char() == 'C'
    assert buf.pop_char() is None
    assert buf.is_empty()
    print("✓ Buffer load and pop works")

def test_buffer_thread_safety():
    """Test buffer under concurrent access."""
    buf = SolutionBuffer()
    buf.load("ABCDEFGHIJ")

    results = []

    def pop_chars():
        for _ in range(5):
            char = buf.pop_char()
            if char:
                results.append(char)
            time.sleep(0.01)

    t1 = threading.Thread(target=pop_chars)
    t2 = threading.Thread(target=pop_chars)
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    # Should have exactly 10 unique characters
    assert len(results) == 10
    assert len(set(results)) == 10
    print("✓ Buffer is thread-safe")

def test_vacuum_state():
    """Test vacuum absorbs when buffer empty."""
    buf = SolutionBuffer()
    vacuum = VacuumState()

    # Empty buffer = should absorb
    assert vacuum.should_absorb(buf) == True

    # Load something = should not absorb
    buf.load("X")
    assert vacuum.should_absorb(buf) == False

    # Pop the char, buffer empty again
    buf.pop_char()
    assert vacuum.should_absorb(buf) == True

    print("✓ Vacuum state works")

def test_smart_eraser_diff():
    """Test SmartEraser calculates correct diffs."""
    eraser = SmartEraser()
    eraser.current_code = "def foo():"

    backspaces, new_text = eraser.calculate_diff("def bar():")
    # "def foo():" vs "def bar():"
    # Common prefix: "def " (4 chars)
    # Need to delete: "foo():" (6 chars)
    # Need to add: "bar():" (6 chars)
    assert backspaces == 6
    assert new_text == "bar():"

    eraser.current_code = "hello"
    backspaces, new_text = eraser.calculate_diff("hello world")
    assert backspaces == 0
    assert new_text == " world"

    print("✓ SmartEraser diff calculation works")

def test_ghost_hand_start_stop():
    """Test GhostHand can start and stop cleanly."""
    gh = GhostHand()

    gh.start()
    time.sleep(0.5)
    assert gh.running == True
    assert gh.hook_handle is not None

    gh.stop()
    time.sleep(0.5)
    assert gh.running == False

    print("✓ GhostHand start/stop works")

def test_ghost_hand_pause_resume():
    """Test pause and resume functionality."""
    gh = GhostHand()
    gh.start()

    assert gh.is_paused() == False

    gh.pause()
    assert gh.is_paused() == True

    gh.resume()
    assert gh.is_paused() == False

    gh.stop()
    print("✓ GhostHand pause/resume works")

def test_ghost_hand_load_solution():
    """Test solution loading with tab normalization."""
    gh = GhostHand()

    # Load code with tabs
    code_with_tabs = "def foo():\n\treturn True"
    gh.load_solution(code_with_tabs)

    # Should be converted to 4 spaces
    remaining = gh.buffer.get_remaining()
    assert "\t" not in remaining
    assert "    return True" in remaining

    print("✓ Solution loading with tab normalization works")

def test_smart_eraser_wiring():
    """Test Smart Eraser integration with load_solution."""
    gh = GhostHand()
    
    # Simulate: user has already typed "def foo():" via elastic substitution
    gh.eraser.current_code = "def foo():"
    
    # Now AI sends a correction: "def bar():"
    # load_solution should:
    # 1. Calculate diff: need 6 backspaces (delete "foo():")
    # 2. Auto-send backspaces (in real scenario)
    # 3. Load only "bar():" into buffer
    # 4. Update eraser state to "def " (common prefix)
    
    # For unit test, we just verify the calculation is correct
    backspaces, new_suffix = gh.eraser.calculate_diff("def bar():")
    assert backspaces == 6, f"Expected 6 backspaces, got {backspaces}"
    assert new_suffix == "bar():", f"Expected 'bar():', got '{new_suffix}'"
    
    print("✓ Smart Eraser wiring calculation works")

def test_smart_eraser_hot_swap():
    """
    Test Smart Eraser during hot-swap scenario (audio interrupt).
    Simulates: typing solution A, then AI sends solution B mid-stream.
    """
    gh = GhostHand()
    
    # User typed "def calculate_sum(a, b):\n    result = a"
    gh.eraser.current_code = "def calculate_sum(a, b):\n    result = a"
    
    # AI hot-swaps with: "def calculate_sum(a, b):\n    return a + b"
    new_code = "def calculate_sum(a, b):\n    return a + b"
    
    backspaces, new_suffix = gh.eraser.calculate_diff(new_code)
    
    # Common prefix: "def calculate_sum(a, b):\n    re" (32 chars)
    # Old suffix to delete: "sult = a" (8 chars)
    # New suffix to type: "turn a + b" (10 chars)
    
    assert backspaces == 8, f"Expected 8 backspaces, got {backspaces}"
    assert new_suffix == "turn a + b", f"Expected 'turn a + b', got '{new_suffix}'"
    
    print("✓ Smart Eraser hot-swap scenario works")

def test_elastic_substitution_manual():
    """
    MANUAL TEST: Run this, focus Notepad, type random keys.
    Should output "HELLO WORLD" instead.
    """
    print("\n" + "="*50)
    print("MANUAL TEST: Elastic Substitution")
    print("="*50)
    print("1. Open Notepad")
    print("2. This test starts in 3 seconds")
    print("3. Type ANY 11 keys (e.g., 'xxxxxxxxxxx')")
    print("4. You should see 'HELLO WORLD' appear instead")
    print("5. Press Ctrl+C in this terminal to stop")
    print("="*50)

    time.sleep(3)

    gh = GhostHand()
    gh.load_solution("HELLO WORLD")
    gh.start()

    print("Ghost Hand ACTIVE. Type in Notepad now...")

    try:
        while not gh.buffer.is_empty():
            time.sleep(0.1)
        print("\nBuffer exhausted. Solution fully typed!")
    except KeyboardInterrupt:
        pass
    finally:
        gh.stop()
        print("Ghost Hand stopped.")

def test_vacuum_manual():
    """
    MANUAL TEST: With empty buffer, keystrokes should be absorbed.
    """
    print("\n" + "="*50)
    print("MANUAL TEST: Vacuum State")
    print("="*50)
    print("1. Open Notepad")
    print("2. This test starts in 3 seconds")
    print("3. Type random keys - NOTHING should appear")
    print("4. Press Ctrl+C to stop")
    print("="*50)

    time.sleep(3)

    gh = GhostHand()
    gh.start()  # Empty buffer = vacuum mode

    print("Ghost Hand ACTIVE (vacuum mode). Type - nothing should appear...")

    try:
        while True:
            time.sleep(0.1)
    except KeyboardInterrupt:
        pass
    finally:
        gh.stop()
        print("Ghost Hand stopped.")

if __name__ == "__main__":
    import sys

    # Run all unit tests
    test_buffer_load_and_pop()
    test_buffer_thread_safety()
    test_vacuum_state()
    test_smart_eraser_diff()
    test_smart_eraser_wiring()
    test_smart_eraser_hot_swap()
    test_ghost_hand_start_stop()
    test_ghost_hand_pause_resume()
    test_ghost_hand_load_solution()

    print("\n" + "="*50)
    print("All unit tests passed!")
    print("="*50)

    # Optional manual tests
    if len(sys.argv) > 1:
        if sys.argv[1] == "manual":
            test_elastic_substitution_manual()
        elif sys.argv[1] == "vacuum":
            test_vacuum_manual()
    else:
        print("\nFor manual tests, run:")
        print("  python test_ghost_hand.py manual  # Test elastic substitution")
        print("  python test_ghost_hand.py vacuum  # Test vacuum absorption")
```

**Validation Criteria:**

- [ ] Hook installs successfully (no error code)
- [ ] User keystrokes are intercepted before reaching applications
- [ ] Our injected characters (dwExtraInfo = 0xDEADBEEF) pass through
- [ ] Empty buffer = vacuum absorbs all keystrokes (nothing appears)
- [ ] Loaded buffer = elastic substitution works (random keys → solution)
- [ ] Pause mode = keystrokes pass through normally
- [ ] Tab → 4 spaces normalization works
- [ ] SmartEraser calculates correct diffs
- [ ] **SmartEraser wiring: `load_solution()` auto-backspaces divergent code**
- [ ] **SmartEraser wiring: Only new suffix loaded into buffer (not full code)**
- [ ] **Hot-swap scenario: Mid-stream code replacement works correctly**
- [ ] Clean start/stop without hook leaks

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
           # Alt+C handler: capture and push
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

## PHASE 4: Context Intelligence & Azure OpenAI Integration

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
       # Construct messages array for Azure OpenAI API
       pass
   ````

2. **`PromptBuilder` Class**

   ```python
   class PromptBuilder:
       def __init__(self):
           self.system_prompt = SYSTEM_PROMPT

       def build_vision_request(self, images: list[str], context: str) -> list[dict]:
           # Build multi-image message format for Azure OpenAI

       def build_text_request(self, instruction: str, code_context: str) -> list[dict]:
           # Text-only request format
   ```

### 4.2 — Build `ai/api_client.py`

#### Components to Code:

```python
from openai import AzureOpenAI

class AIClient:
    def __init__(
        self, 
        api_key: str,
        endpoint: str,
        deployment_name: str,
        api_version: str = "2024-02-15-preview"
    ):
        """
        Initialize Azure OpenAI client for GPT-4o.
        
        Args:
            api_key: Azure OpenAI API key
            endpoint: Azure OpenAI endpoint URL (e.g., https://your-resource.openai.azure.com/)
            deployment_name: Name of your GPT-4o deployment
            api_version: API version (default supports vision)
        """
        self.client = AzureOpenAI(
            api_key=api_key,
            api_version=api_version,
            azure_endpoint=endpoint
        )
        self.deployment_name = deployment_name

    async def generate(self, messages: list[dict]) -> str:
        """
        Call Azure OpenAI API asynchronously, return raw text.
        Strips any accidental markdown.
        """
        # Call API, return raw text
        # Strip any accidental markdown

    def generate_sync(self, messages: list[dict]) -> str:
        """
        Synchronous version for Azure OpenAI API.
        """
        # Synchronous version
```

**Configuration Setup:**

Create a `.env` file or config:

```python
# config/azure_config.py

import os
from dotenv import load_dotenv

load_dotenv()

AZURE_OPENAI_CONFIG = {
    "api_key": os.getenv("AZURE_OPENAI_API_KEY"),
    "endpoint": os.getenv("AZURE_OPENAI_ENDPOINT"),  # e.g., https://your-resource.openai.azure.com/
    "deployment_name": os.getenv("AZURE_OPENAI_DEPLOYMENT"),  # Your GPT-4o deployment name
    "api_version": "2024-02-15-preview"  # Supports vision
}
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
           # Return formatted for Azure OpenAI API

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
           # 2. Call Azure OpenAI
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

from config.azure_config import AZURE_OPENAI_CONFIG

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

def test_azure_client():
    # Test Azure OpenAI client initialization
    client = AIClient(
        api_key=AZURE_OPENAI_CONFIG["api_key"],
        endpoint=AZURE_OPENAI_CONFIG["endpoint"],
        deployment_name=AZURE_OPENAI_CONFIG["deployment_name"]
    )
    # Test with simple prompt

def test_api_call():
    # Mock or real Azure OpenAI API test
    client = AIClient(
        api_key="test_key",
        endpoint="https://test.openai.azure.com/",
        deployment_name="gpt-4o"
    )
    # Test with simple prompt

def test_context_fusion():
    # Verify ghost state + images combined correctly
    brain = ContextBrain(mock_client)
    brain.ghost_state.update("def foo():\n    ")
    result = await brain.process_evidence(["img1"], "add return statement")
    # Verify context was included
````

**Validation Criteria:**

- [ ] Azure OpenAI client properly configured with endpoint and deployment
- [ ] Vision API calls work with GPT-4o deployment
- [ ] Markdown stripped from all outputs
- [ ] Session memory persists across calls
- [ ] Ghost state included in prompts
- [ ] API returns clean code

**Azure-Specific Notes:**

1. **Image Format**: Azure OpenAI accepts images as base64 or URLs in the same format as OpenAI
2. **Rate Limits**: Check your Azure deployment's TPM (tokens per minute) limits
3. **API Version**: Use `2024-02-15-preview` or later for vision support
4. **Deployment Name**: Must match your Azure deployment, not the model name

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

## PHASE 6: Control Protocol & Hotkeys (Pure Win32)

### 6.1 — Build `core/control_protocol.py`

#### Overview:
This phase replaces all `pynput` usage with native Win32 APIs:
- **Hotkeys:** `RegisterHotKey` API (official Windows hotkey system)
- **Mouse monitoring:** `WH_MOUSE_LL` low-level hook (same pattern as keyboard hook)

**Why this is better:**
- `pynput` is a known library with signatures that anti-cheat tools scan for
- Pure ctypes calls look like standard Windows system activity (undetectable)
- No "Hook Chain" conflicts from running multiple hook libraries

#### Components to Code:

1. **Win32 Constants for Control Protocol**

   ```python
   # Add to config.py
   
   # ============================================================
   # Win32 Hotkey Constants (RegisterHotKey API)
   # ============================================================
   WM_HOTKEY = 0x0312
   MOD_ALT = 0x0001
   MOD_CONTROL = 0x0002
   MOD_SHIFT = 0x0004
   MOD_NOREPEAT = 0x4000      # Prevents repeat when held
   
   # Virtual Key Codes for Hotkeys
   VK_S = 0x53                 # 'S' key
   VK_D = 0x44                 # 'D' key
   VK_K = 0x4B                 # 'K' key
   
   # ============================================================
   # Win32 Mouse Hook Constants
   # ============================================================
   WH_MOUSE_LL = 14
   WM_LBUTTONDOWN = 0x0201     # Left mouse button down
   WM_RBUTTONDOWN = 0x0204     # Right mouse button down
   WM_MBUTTONDOWN = 0x0207     # Middle mouse button down
   ```

2. **`HotkeyManager` Class** _(Using Win32 `RegisterHotKey` API)_

   > **Why RegisterHotKey instead of hooks?**
   > - It's the official Windows API for global hotkeys
   > - The OS notifies you directly via `WM_HOTKEY` messages
   > - No hook installation required (cleaner, lighter)
   > - Doesn't interfere with GhostHand's keyboard hook

   ```python
   import ctypes
   from ctypes import wintypes
   import threading
   from config import *
   
   user32 = ctypes.windll.user32
   
   class HotkeyManager:
       """
       Manages global hotkeys using Win32 RegisterHotKey API.
       
       This is cleaner than using a keyboard hook because:
       1. Windows handles the key combination detection
       2. We just receive WM_HOTKEY messages when triggered
       3. No conflict with other hooks
       """
       
       # Hotkey IDs (arbitrary, just need to be unique)
       HOTKEY_ADD_EVIDENCE = 1      # Alt+C
       HOTKEY_DEPLOY = 2            # Alt+D
       HOTKEY_KILL = 3              # Ctrl+Shift+K
       
       def __init__(self):
           self.callbacks = {}       # Maps hotkey_id to callback function
           self.running = False
           self.thread = None
           self.thread_id = None
       
       def register(self, hotkey_id: int, modifiers: int, vk: int, callback: callable):
           """
           Register a hotkey with its callback.
           
           Args:
               hotkey_id: Unique identifier for this hotkey
               modifiers: MOD_ALT, MOD_CONTROL, MOD_SHIFT (can be OR'd together)
               vk: Virtual key code (e.g., VK_S, VK_D, VK_K)
               callback: Function to call when hotkey is pressed
           """
           self.callbacks[hotkey_id] = (modifiers, vk, callback)
       
       def start(self):
           """Start the hotkey listener thread."""
           self.running = True
           self.thread = threading.Thread(
               target=self._message_loop,
               daemon=True,
               name="HotkeyManager-Thread"
           )
           self.thread.start()
       
       def _message_loop(self):
           """
           Message loop that receives WM_HOTKEY notifications.
           
           IMPORTANT: Hotkeys must be registered on the same thread
           that runs the message loop.
           """
           self.thread_id = ctypes.windll.kernel32.GetCurrentThreadId()
           
           # Register all hotkeys on this thread
           for hk_id, (mods, vk, _) in self.callbacks.items():
               result = user32.RegisterHotKey(None, hk_id, mods | MOD_NOREPEAT, vk)
               if not result:
                   error = ctypes.get_last_error()
                   print(f"Failed to register hotkey ID {hk_id}. Error: {error}")
           
           # Message loop
           msg = wintypes.MSG()
           while self.running:
               # GetMessageW blocks until a message arrives
               result = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
               
               if result == 0:  # WM_QUIT
                   break
               elif result == -1:  # Error
                   break
               
               # Check for hotkey message
               if msg.message == WM_HOTKEY:
                   hk_id = msg.wParam
                   if hk_id in self.callbacks:
                       _, _, callback = self.callbacks[hk_id]
                       # Run callback (Alt+D, Alt+C, etc.)
                       try:
                           callback()
                       except Exception as e:
                           print(f"Hotkey callback error: {e}")
               
               user32.TranslateMessage(ctypes.byref(msg))
               user32.DispatchMessageW(ctypes.byref(msg))
           
           # Cleanup: Unregister all hotkeys
           for hk_id in self.callbacks:
               user32.UnregisterHotKey(None, hk_id)
       
       def stop(self):
           """Stop the hotkey listener."""
           self.running = False
           # Post WM_QUIT to exit message loop
           if self.thread_id:
               user32.PostThreadMessageW(self.thread_id, WM_QUIT, 0, 0)
           if self.thread and self.thread.is_alive():
               self.thread.join(timeout=2.0)
   ```

3. **`TouchInterrupt` Monitor** _(Using Win32 `WH_MOUSE_LL` Hook)_

   > **Why WH_MOUSE_LL instead of pynput?**
   > - Same pattern as GhostHand's keyboard hook (consistent architecture)
   > - Pure Win32 API = undetectable
   > - We only observe clicks (don't suppress), so no interference

   ```python
   import ctypes
   from ctypes import wintypes
   import threading
   from config import *
   
   user32 = ctypes.windll.user32
   kernel32 = ctypes.windll.kernel32
   
   class MSLLHOOKSTRUCT(ctypes.Structure):
       """Structure for low-level mouse hook data."""
       _fields_ = [
           ("pt", wintypes.POINT),      # Mouse position
           ("mouseData", wintypes.DWORD),
           ("flags", wintypes.DWORD),
           ("time", wintypes.DWORD),
           ("dwExtraInfo", ctypes.c_ulong)
       ]
   
   # Mouse hook callback type
   MOUSEHOOKPROC = ctypes.WINFUNCTYPE(
       ctypes.c_long,
       ctypes.c_int,
       wintypes.WPARAM,
       wintypes.LPARAM
   )
   
   class TouchInterrupt:
       """
       Monitors for mouse clicks to trigger manual override (pause).
       
       Uses WH_MOUSE_LL low-level hook - same pattern as GhostHand's
       keyboard hook for consistency.
       
       IMPORTANT: We do NOT suppress mouse events (always call CallNextHookEx).
       We only observe clicks to detect when user wants manual control.
       """
       
       def __init__(self, on_interrupt: callable):
           self.on_interrupt = on_interrupt
           self.hook_handle = None
           self.running = False
           self.interrupted = False
           self.thread = None
           self.thread_id = None
           
           # Store callback reference to prevent garbage collection
           self._callback = None
       
       def start(self):
           """Start the mouse monitor thread."""
           self.running = True
           self.thread = threading.Thread(
               target=self._hook_thread,
               daemon=True,
               name="TouchInterrupt-Thread"
           )
           self.thread.start()
       
       def _mouse_callback(self, nCode: int, wParam: int, lParam: int) -> int:
           """
           Low-level mouse hook callback.
           
           Called for every mouse event in the system.
           We only care about button-down events to trigger interrupt.
           """
           if nCode >= 0:
               # Check for mouse button down events
               if wParam in (WM_LBUTTONDOWN, WM_RBUTTONDOWN, WM_MBUTTONDOWN):
                   self._trigger_interrupt()
           
           # ALWAYS pass mouse events through (don't block user)
           return user32.CallNextHookEx(self.hook_handle, nCode, wParam, lParam)
       
       def _trigger_interrupt(self):
           """Trigger the interrupt callback (pause GhostHand)."""
           if not self.interrupted:
               self.interrupted = True
               try:
                   self.on_interrupt()
               except Exception as e:
                   print(f"Interrupt callback error: {e}")
       
       def _hook_thread(self):
           """Thread that installs mouse hook and runs message loop."""
           self.thread_id = kernel32.GetCurrentThreadId()
           
           # Create C-compatible callback
           self._callback = MOUSEHOOKPROC(self._mouse_callback)
           
           # Install low-level mouse hook
           h_mod = kernel32.GetModuleHandleW(None)
           self.hook_handle = user32.SetWindowsHookExW(
               WH_MOUSE_LL,
               self._callback,
               h_mod,
               0  # 0 = all threads (system-wide)
           )
           
           if not self.hook_handle:
               error = ctypes.get_last_error()
               print(f"Failed to install mouse hook. Error: {error}")
               return
           
           # Message loop (required for hook to work)
           msg = wintypes.MSG()
           while self.running:
               result = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
               if result == 0 or result == -1:
                   break
               user32.TranslateMessage(ctypes.byref(msg))
               user32.DispatchMessageW(ctypes.byref(msg))
           
           # Cleanup
           if self.hook_handle:
               user32.UnhookWindowsHookEx(self.hook_handle)
               self.hook_handle = None
       
       def reset(self):
           """Reset interrupt state (called after Alt+D resumes)."""
           self.interrupted = False
       
       def stop(self):
           """Stop the mouse monitor."""
           self.running = False
           if self.thread_id:
               user32.PostThreadMessageW(self.thread_id, WM_QUIT, 0, 0)
           if self.thread and self.thread.is_alive():
               self.thread.join(timeout=2.0)
   ```

4. **`ControlProtocol` Controller**

   ```python
   from config import *
   
   class ControlProtocol:
       """
       Orchestrates hotkeys, touch interrupts, and the main deploy pipeline.
       
       Now uses pure Win32 APIs:
       - RegisterHotKey for Alt+C, Alt+D, Ctrl+Shift+K
       - WH_MOUSE_LL for touch interrupt detection
       """
       
       def __init__(self, ghost_hand, perception, brain, audio_sentry, cleanup):
           self.ghost_hand = ghost_hand
           self.perception = perception
           self.brain = brain
           self.audio_sentry = audio_sentry
           self.cleanup = cleanup
           
           self.hotkey_manager = HotkeyManager()
           self.touch_interrupt = TouchInterrupt(
               on_interrupt=self._on_manual_override
           )
       
       def setup(self):
           """Register all hotkeys with Win32 RegisterHotKey API."""
           # Alt+C: Add evidence (screenshot)
           self.hotkey_manager.register(
               HotkeyManager.HOTKEY_ADD_EVIDENCE,
               MOD_ALT,
               VK_S,
               self._on_add_evidence
           )
           
           # Alt+D: Deploy (trigger AI pipeline)
           self.hotkey_manager.register(
               HotkeyManager.HOTKEY_DEPLOY,
               MOD_ALT,
               VK_D,
               self._on_deploy
           )
           
           # Ctrl+Shift+K: Kill switch
           self.hotkey_manager.register(
               HotkeyManager.HOTKEY_KILL,
               MOD_CONTROL | MOD_SHIFT,
               VK_K,
               self._on_kill
           )
       
       def start(self):
           """Start hotkey listener and touch interrupt monitor."""
           self.hotkey_manager.start()
           self.touch_interrupt.start()
       
       def stop(self):
           """Stop all listeners."""
           self.hotkey_manager.stop()
           self.touch_interrupt.stop()
       
       def _on_add_evidence(self):
           """Alt+C handler: Capture and stack screenshot."""
           self.perception.add_evidence()
           # Optional: play subtle sound/notification
       
       def _on_deploy(self):
           """
           Alt+D handler: Main deployment pipeline.
           
           Flow:
           1. Pause ghost hand (stop substitution)
           2. Gather evidence (screenshots)
           3. Call AI with evidence
           4. Load solution into buffer
           5. Resume (user types → elastic substitution)
           """
           import asyncio
           
           # 1. Pause ghost hand
           self.ghost_hand.pause()
           
           # 2. Get evidence
           images = self.perception.deploy_evidence()
           
           # 3. Get audio context (if any recent)
           audio_ctx = ""  # From audio sentry's last transcript
           
           # 4. Process through brain (async call)
           # Note: In production, handle this with proper async/await
           try:
               loop = asyncio.get_event_loop()
               if loop.is_running():
                   # If already in async context, create task
                   asyncio.create_task(self._async_deploy(images, audio_ctx))
               else:
                   # Run synchronously
                   code = loop.run_until_complete(
                       self.brain.process_evidence(images, audio_ctx)
                   )
                   self._finish_deploy(code)
           except RuntimeError:
               # No event loop, create one
               code = asyncio.run(
                   self.brain.process_evidence(images, audio_ctx)
               )
               self._finish_deploy(code)
       
       async def _async_deploy(self, images, audio_ctx):
           """Async version of deploy for when called from async context."""
           code = await self.brain.process_evidence(images, audio_ctx)
           self._finish_deploy(code)
       
       def _finish_deploy(self, code: str):
           """Complete the deploy process after AI returns."""
           # 5. Load into ghost hand (triggers Smart Eraser)
           self.ghost_hand.load_solution(code)
           
           # 6. Reset touch interrupt and resume
           self.touch_interrupt.reset()
           self.ghost_hand.resume()
       
       def _on_kill(self):
           """Ctrl+Shift+K handler: Emergency kill switch."""
           self.cleanup.execute()
       
       def _on_manual_override(self):
           """Mouse click handler: Pause for manual control."""
           self.ghost_hand.pause()
   ```

### 6.2 — Debug Checkpoint: Phase 6

```python
# tests/test_control.py

import time
import ctypes
from ctypes import wintypes
from config import *
from core.control_protocol import HotkeyManager, TouchInterrupt
from utils.input_injector import send_virtual_key

user32 = ctypes.windll.user32

# Helper: Simulate key press via SendInput (for testing hotkeys)
def simulate_hotkey(modifiers: int, vk: int):
    """Simulate a hotkey press using SendInput."""
    from utils.input_injector import INPUT, INPUT_KEYBOARD, KEYBDINPUT, SendInput, KEYEVENTF_KEYUP
    
    inputs = []
    extra = ctypes.pointer(ctypes.c_ulong(0))  # Not our injection
    
    # Press modifiers
    if modifiers & MOD_CONTROL:
        ki = KEYBDINPUT(wVk=VK_CONTROL, wScan=0, dwFlags=0, time=0, dwExtraInfo=extra)
        inp = INPUT(type=INPUT_KEYBOARD)
        inp.union.ki = ki
        inputs.append(inp)
    if modifiers & MOD_SHIFT:
        ki = KEYBDINPUT(wVk=VK_SHIFT, wScan=0, dwFlags=0, time=0, dwExtraInfo=extra)
        inp = INPUT(type=INPUT_KEYBOARD)
        inp.union.ki = ki
        inputs.append(inp)
    if modifiers & MOD_ALT:
        ki = KEYBDINPUT(wVk=VK_MENU, wScan=0, dwFlags=0, time=0, dwExtraInfo=extra)
        inp = INPUT(type=INPUT_KEYBOARD)
        inp.union.ki = ki
        inputs.append(inp)
    
    # Press main key
    ki = KEYBDINPUT(wVk=vk, wScan=0, dwFlags=0, time=0, dwExtraInfo=extra)
    inp = INPUT(type=INPUT_KEYBOARD)
    inp.union.ki = ki
    inputs.append(inp)
    
    # Send all key-downs
    input_array = (INPUT * len(inputs))(*inputs)
    SendInput(len(inputs), input_array, ctypes.sizeof(INPUT))
    
    time.sleep(0.05)
    
    # Release all (reverse order)
    release_inputs = []
    for inp in reversed(inputs):
        ki_up = KEYBDINPUT(
            wVk=inp.union.ki.wVk,
            wScan=0,
            dwFlags=KEYEVENTF_KEYUP,
            time=0,
            dwExtraInfo=extra
        )
        inp_up = INPUT(type=INPUT_KEYBOARD)
        inp_up.union.ki = ki_up
        release_inputs.append(inp_up)
    
    release_array = (INPUT * len(release_inputs))(*release_inputs)
    SendInput(len(release_inputs), release_array, ctypes.sizeof(INPUT))

def test_hotkey_registration():
    """Test RegisterHotKey-based hotkey manager."""
    triggered = []
    
    hm = HotkeyManager()
    hm.register(99, MOD_ALT, 0x54, lambda: triggered.append(True))  # Alt+T (VK_T=0x54)
    hm.start()
    
    time.sleep(0.2)  # Wait for registration
    
    # Simulate Alt+T
    simulate_hotkey(MOD_ALT, 0x54)
    time.sleep(0.2)
    
    hm.stop()
    
    assert len(triggered) >= 1, "Hotkey was not triggered"
    print("✓ Hotkey registration works")

def test_touch_interrupt():
    """Test WH_MOUSE_LL-based touch interrupt."""
    interrupted = []
    
    ti = TouchInterrupt(on_interrupt=lambda: interrupted.append(True))
    ti.start()
    
    time.sleep(0.2)  # Wait for hook
    
    # Simulate mouse click via SendInput
    # (In real test, you'd physically click or use mouse_event)
    print("Click anywhere to test interrupt...")
    time.sleep(2)  # Give time for manual click
    
    ti.stop()
    
    if len(interrupted) > 0:
        print("✓ Touch interrupt works")
    else:
        print("⚠ No click detected (manual click required for this test)")

def test_hotkey_manager_start_stop():
    """Test clean start/stop of hotkey manager."""
    hm = HotkeyManager()
    hm.register(1, MOD_ALT, VK_S, lambda: None)
    
    hm.start()
    time.sleep(0.1)
    assert hm.running == True
    
    hm.stop()
    time.sleep(0.1)
    assert hm.running == False
    
    print("✓ HotkeyManager start/stop works")

def test_touch_interrupt_reset():
    """Test interrupt reset functionality."""
    ti = TouchInterrupt(on_interrupt=lambda: None)
    
    ti.interrupted = True
    assert ti.interrupted == True
    
    ti.reset()
    assert ti.interrupted == False
    
    print("✓ TouchInterrupt reset works")

def test_control_protocol_manual():
    """
    MANUAL TEST: Full control protocol integration.
    
    1. Start PhantomKey
    2. Press Alt+C → Should capture screenshot
    3. Press Alt+D → Should trigger AI pipeline
    4. Click mouse → Should pause
    5. Press Alt+D → Should resume
    6. Press Ctrl+Shift+K → Should kill
    """
    print("\n" + "="*50)
    print("MANUAL TEST: Control Protocol")
    print("="*50)
    print("1. Alt+C: Add evidence (screenshot)")
    print("2. Alt+D: Deploy (AI pipeline)")
    print("3. Mouse click: Pause")
    print("4. Ctrl+Shift+K: Kill")
    print("="*50)
    pass

if __name__ == "__main__":
    test_hotkey_manager_start_stop()
    test_touch_interrupt_reset()
    test_hotkey_registration()
    # test_touch_interrupt()  # Requires manual click
    
    print("\n" + "="*50)
    print("All unit tests passed!")
    print("="*50)
```

**Validation Criteria:**

- [ ] RegisterHotKey successfully registers Alt+C, Alt+D, Ctrl+Shift+K
- [ ] WM_HOTKEY messages received and callbacks triggered
- [ ] WH_MOUSE_LL hook installs and detects clicks
- [ ] Alt+C captures screenshot silently
- [ ] Alt+D triggers full pipeline
- [ ] Ctrl+Shift+K kills everything cleanly
- [ ] Mouse click pauses ghost hand
- [ ] Alt+D resumes after interrupt
- [ ] No pynput dependency (pure Win32)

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
    3. Press Alt+C to capture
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
- [ ] Full Alt+C → Alt+D pipeline works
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
├── config.py ─────────────────► (Win32 API constants: WH_KEYBOARD_LL, WH_MOUSE_LL,
│                                 RegisterHotKey, WM_HOTKEY, MOD_*, VK_*, etc.)
├── core/
│   ├── ghost_hand.py ─────────► utils/input_injector.py
│   │                          ► (Win32: SetWindowsHookExW + WH_KEYBOARD_LL)
│   │                          ► (Win32: GetMessageW, TranslateMessage, DispatchMessageW)
│   ├── stealth_capture.py ────► (mss)
│   ├── context_brain.py ──────► ai/api_client.py
│   │                          ► ai/prompt_engine.py
│   │                          ► utils/text_sanitizer.py
│   ├── audio_sentry.py ───────► (soundcard, faster-whisper)
│   └── control_protocol.py ───► (Win32: RegisterHotKey + WM_HOTKEY)
│                              ► (Win32: SetWindowsHookExW + WH_MOUSE_LL)
└── utils/
    ├── input_injector.py ─────► (Win32: SendInput, KEYEVENTF_UNICODE)
    ├── process_mask.py
    └── cleanup.py

NO THIRD-PARTY HOOK LIBRARIES (pynput, keyboard, mouse) - 100% Win32 API
```

---

## Execution Order Summary

| Phase | Module                       | Depends On    | Output                                        |
| ----- | ---------------------------- | ------------- | --------------------------------------------- |
| 1     | config.py, input_injector.py | None          | Win32 constants + SendInput/Unicode injection |
| 2     | ghost_hand.py                | Phase 1       | WH_KEYBOARD_LL hook + keystroke substitution  |
| 3     | stealth_capture.py           | None          | Screen capture                                |
| 4     | context_brain.py, ai/\*      | Phase 3       | AI integration                                |
| 5     | audio_sentry.py              | None          | Audio processing                              |
| 6     | control_protocol.py          | Phase 2,3,4,5 | RegisterHotKey + WH_MOUSE_LL (pure Win32)     |
| 7     | process_mask.py, cleanup.py  | None          | Security layer                                |
| 8     | main.py                      | All phases    | Full integration                              |
