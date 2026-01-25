# PHANTOMKEY v6.0 — Phase-by-Phase Implementation Guide

---

## ⚠️ CRITICAL IMPLEMENTATION NOTES

> **Read these before coding. These prevent the 3 most common runtime failures.**

### 1. Pure Win32 Architecture (Zero Third-Party Hooks)

**Problem:** Using `keyboard`, `mouse`, or `pynput` libraries creates detectable signatures that anti-cheat tools scan for, and causes Windows "Hook Chain" conflicts → lag, missed inputs.  
**Solution:** This guide uses **100% native Win32 APIs** via `ctypes`:
- `WH_KEYBOARD_LL` for keystroke interception
- `WH_MOUSE_LL` for mouse click detection (touch interrupt)
- `RegisterHotKey` for global hotkeys (Ctrl+Alt+[, Ctrl+Alt+], Ctrl+Shift+K)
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
           # Ctrl+Alt+[ handler: capture and push
           img = self.capture.capture_to_base64()
           self.evidence.push(img)

       def deploy_evidence(self) -> list[str]:
           # Ctrl+Alt+] handler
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



---

## PHASE 5: Control Protocol & Win32 Hotkeys

**Goal:** Implement the trigger system (hotkeys + mouse monitoring) using pure Win32 APIs. This gives you the ability to actually USE your Phases 1-4 work.

**Why This First:** You need Ctrl+Alt+] to trigger your AI pipeline. Without this, you can't test anything interactively.

---

### 5.1 — Win32 Constants for Control Protocol

Add these to `config.py`:

```python
# ============================================================
# Win32 Hotkey Constants (RegisterHotKey API)
# ============================================================
WM_HOTKEY = 0x0312
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_NOREPEAT = 0x4000      # Prevents repeat when held

# Virtual Key Codes for Hotkeys
VK_C = 0x43                 # 'C' key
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

---

### 5.2 — Build `core/hotkey_manager.py`

**Purpose:** Manage global hotkeys using Win32 `RegisterHotKey` API.

**Why RegisterHotKey?**

- Official Windows API for global hotkeys
- OS handles key combination detection
- No hook installation needed (cleaner than WH_KEYBOARD_LL)
- Doesn't interfere with GhostHand's keyboard hook

```python
# core/hotkey_manager.py

import ctypes
from ctypes import wintypes
import threading
from config import *

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

class HotkeyManager:
    """
    Manages global hotkeys using Win32 RegisterHotKey API.
    
    Receives WM_HOTKEY messages when hotkeys are pressed.
    Runs in dedicated thread with message loop.
    """
    
    # Hotkey IDs (arbitrary, just need to be unique)
    HOTKEY_ADD_EVIDENCE = 1      # Ctrl+Alt+[
    HOTKEY_DEPLOY = 2            # Ctrl+Alt+]
    HOTKEY_KILL = 3              # Ctrl+Shift+K
    
    def __init__(self):
        self.callbacks = {}       # Maps hotkey_id -> (modifiers, vk, callback)
        self.running = False
        self.thread = None
        self.thread_id = None
    
    def register(self, hotkey_id: int, modifiers: int, vk: int, callback: callable):
        """
        Register a hotkey with its callback.
        
        Args:
            hotkey_id: Unique identifier for this hotkey
            modifiers: MOD_ALT, MOD_CONTROL, MOD_SHIFT (can be OR'd)
            vk: Virtual key code (e.g., VK_C, VK_D, VK_K)
            callback: Function to call when hotkey is pressed
        """
        self.callbacks[hotkey_id] = (modifiers, vk, callback)
    
    def start(self):
        """Start the hotkey listener thread."""
        if self.running:
            return
        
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
        
        CRITICAL: Hotkeys must be registered on the same thread
        that runs the message loop.
        """
        self.thread_id = kernel32.GetCurrentThreadId()
        
        # Register all hotkeys on this thread
        for hk_id, (mods, vk, _) in self.callbacks.items():
            result = user32.RegisterHotKey(
                None,                    # NULL = current thread
                hk_id,                   # Hotkey ID
                mods | MOD_NOREPEAT,     # Modifiers + no-repeat flag
                vk                       # Virtual key
            )
            if not result:
                error = ctypes.get_last_error()
                print(f"⚠ Failed to register hotkey ID {hk_id}. Error: {error}")
                print(f"  (Hotkey may already be in use by another app)")
        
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
                    # Run callback in separate thread to avoid blocking message loop
                    threading.Thread(
                        target=self._safe_callback,
                        args=(callback,),
                        daemon=True
                    ).start()
            
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
        
        # Cleanup: Unregister all hotkeys
        for hk_id in self.callbacks:
            user32.UnregisterHotKey(None, hk_id)
    
    def _safe_callback(self, callback: callable):
        """Execute callback with exception handling."""
        try:
            callback()
        except Exception as e:
            print(f"⚠ Hotkey callback error: {e}")
            import traceback
            traceback.print_exc()
    
    def stop(self):
        """Stop the hotkey listener."""
        if not self.running:
            return
        
        self.running = False
        
        # Post WM_QUIT to exit message loop
        if self.thread_id:
            user32.PostThreadMessageW(self.thread_id, WM_QUIT, 0, 0)
        
        # Wait for thread to finish
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=2.0)
        
        self.thread = None
        self.thread_id = None
```

---

### 5.3 — Build `core/touch_interrupt.py`

**Purpose:** Monitor mouse clicks to detect when user wants manual control (pause GhostHand).

**Why WH_MOUSE_LL?**

- Same pattern as GhostHand's keyboard hook (consistent architecture)
- Pure Win32 API (undetectable)
- We only observe clicks (don't suppress), so no interference

```python
# core/touch_interrupt.py

import ctypes
from ctypes import wintypes
import threading
from config import *

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

class MSLLHOOKSTRUCT(ctypes.Structure):
    """Structure for low-level mouse hook data."""
    _fields_ = [
        ("pt", wintypes.POINT),      # Mouse position (x, y)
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
        """
        Args:
            on_interrupt: Callback to execute when click detected (e.g., ghost_hand.pause)
        """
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
        if self.running:
            return
        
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
                print(f"⚠ Interrupt callback error: {e}")
    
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
            print(f"⚠ Failed to install mouse hook. Error: {error}")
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
        """Reset interrupt state (called after Ctrl+Alt+] resumes)."""
        self.interrupted = False
    
    def stop(self):
        """Stop the mouse monitor."""
        if not self.running:
            return
        
        self.running = False
        
        if self.thread_id:
            user32.PostThreadMessageW(self.thread_id, WM_QUIT, 0, 0)
        
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=2.0)
        
        self.thread = None
        self.thread_id = None
```

---

### 5.4 — Build `core/control_protocol.py`

**Purpose:** Orchestrate all hotkeys and the main deployment pipeline.

```python
# core/control_protocol.py

import asyncio
import threading
from config import *
from core.hotkey_manager import HotkeyManager
from core.touch_interrupt import TouchInterrupt

class ControlProtocol:
    """
    Orchestrates hotkeys, touch interrupts, and the main deploy pipeline.
    
    Pure Win32 implementation:
    - RegisterHotKey for Ctrl+Alt+[, Ctrl+Alt+], Ctrl+Shift+K
    - WH_MOUSE_LL for touch interrupt detection
    """
    
    def __init__(self, ghost_hand, perception, brain, cleanup):
        """
        Args:
            ghost_hand: GhostHand instance
            perception: StealthPerception instance
            brain: ContextBrain instance
            cleanup: Cleanup instance
        """
        self.ghost_hand = ghost_hand
        self.perception = perception
        self.brain = brain
        self.cleanup = cleanup
        
        self.hotkey_manager = HotkeyManager()
        self.touch_interrupt = TouchInterrupt(
            on_interrupt=self._on_manual_override
        )
        
        # Track if deployment is in progress
        self.deploying = False
        self.deploy_lock = threading.Lock()
    
    def setup(self):
        """Register all hotkeys with Win32 RegisterHotKey API."""
        # Ctrl+Alt+[: Add evidence (screenshot)
        self.hotkey_manager.register(
            HotkeyManager.HOTKEY_ADD_EVIDENCE,
            MOD_ALT,
            VK_C,
            self._on_add_evidence
        )
        
        # Ctrl+Alt+]: Deploy (trigger AI pipeline)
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
        print("✓ Control Protocol active")
        print("  Ctrl+Alt+[: Capture screenshot")
        print("  Ctrl+Alt+]: Deploy AI solution")
        print("  Mouse Click: Pause")
        print("  Ctrl+Shift+K: Kill")
    
    def stop(self):
        """Stop all listeners."""
        self.hotkey_manager.stop()
        self.touch_interrupt.stop()
    
    def _on_add_evidence(self):
        """Ctrl+Alt+[ handler: Capture and stack screenshot."""
        print("📸 Capturing screenshot...")
        self.perception.add_evidence()
        print(f"✓ Screenshot added (stack size: {len(self.perception.evidence.stack)})")
    
    def _on_deploy(self):
        """
        Ctrl+Alt+] handler: Main deployment pipeline.
        
        Flow:
        1. Pause ghost hand (stop substitution)
        2. Gather evidence (screenshots)
        3. Call AI with evidence
        4. Load solution into buffer
        5. Resume (user types → elastic substitution)
        """
        # Prevent multiple simultaneous deployments
        with self.deploy_lock:
            if self.deploying:
                print("⚠ Deployment already in progress...")
                return
            self.deploying = True
        
        print("\n" + "="*50)
        print("🚀 DEPLOYING...")
        print("="*50)
        
        try:
            # 1. Pause ghost hand
            self.ghost_hand.pause()
            print("⏸ Ghost Hand paused")
            
            # 2. Get evidence
            images = self.perception.deploy_evidence()
            print(f"📸 Evidence gathered ({len(images)} image{'s' if len(images) != 1 else ''})")
            
            # 3. Get audio context (empty for now - Phase 8 will add this)
            audio_ctx = ""
            
            # 4. Process through brain (async call)
            print("🧠 Querying AI...")
            
            # Handle async in different contexts
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    # Already in async context
                    asyncio.create_task(self._async_deploy(images, audio_ctx))
                    return  # Will complete asynchronously
                else:
                    # No running loop, run synchronously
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
        
        except Exception as e:
            print(f"❌ Deployment error: {e}")
            import traceback
            traceback.print_exc()
            
            # Resume ghost hand even on error
            self.ghost_hand.resume()
            with self.deploy_lock:
                self.deploying = False
    
    async def _async_deploy(self, images, audio_ctx):
        """Async version of deploy for when called from async context."""
        try:
            code = await self.brain.process_evidence(images, audio_ctx)
            self._finish_deploy(code)
        except Exception as e:
            print(f"❌ Async deployment error: {e}")
            self.ghost_hand.resume()
            with self.deploy_lock:
                self.deploying = False
    
    def _finish_deploy(self, code: str):
        """Complete the deploy process after AI returns."""
        try:
            if not code or not code.strip():
                print("⚠ AI returned empty code")
                self.ghost_hand.resume()
                return
            
            print(f"✓ Code received ({len(code)} chars)")
            
            # 5. Load into ghost hand (triggers Smart Eraser)
            self.ghost_hand.load_solution(code)
            print("✓ Solution loaded into buffer")
            
            # 6. Reset touch interrupt and resume
            self.touch_interrupt.reset()
            self.ghost_hand.resume()
            
            print("▶ Ghost Hand resumed - start typing!")
            print("="*50 + "\n")
        
        finally:
            with self.deploy_lock:
                self.deploying = False
    
    def _on_kill(self):
        """Ctrl+Shift+K handler: Emergency kill switch."""
        print("\n💀 KILL SWITCH ACTIVATED")
        self.cleanup.execute()
    
    def _on_manual_override(self):
        """Mouse click handler: Pause for manual control."""
        if not self.deploying:  # Don't interrupt during deployment
            print("🖱 Mouse click detected - pausing")
            self.ghost_hand.pause()
```

---

### 5.5 — Debug Checkpoint: Phase 5

Create `tests/test_control_protocol.py`:

```python
# tests/test_control_protocol.py

import time
import ctypes
from ctypes import wintypes
from config import *
from core.hotkey_manager import HotkeyManager
from core.touch_interrupt import TouchInterrupt

user32 = ctypes.windll.user32

def test_hotkey_manager_basic():
    """Test HotkeyManager can start and stop."""
    hm = HotkeyManager()
    
    triggered = []
    hm.register(
        HotkeyManager.HOTKEY_ADD_EVIDENCE,
        MOD_ALT,
        VK_C,
        lambda: triggered.append(True)
    )
    
    hm.start()
    time.sleep(0.2)
    assert hm.running == True
    
    hm.stop()
    time.sleep(0.2)
    assert hm.running == False
    
    print("✓ HotkeyManager start/stop works")

def test_touch_interrupt_basic():
    """Test TouchInterrupt can start and stop."""
    interrupted = []
    
    ti = TouchInterrupt(on_interrupt=lambda: interrupted.append(True))
    
    ti.start()
    time.sleep(0.2)
    assert ti.running == True
    
    ti.stop()
    time.sleep(0.2)
    assert ti.running == False
    
    print("✓ TouchInterrupt start/stop works")

def test_touch_interrupt_reset():
    """Test interrupt reset functionality."""
    ti = TouchInterrupt(on_interrupt=lambda: None)
    
    ti.interrupted = True
    assert ti.interrupted == True
    
    ti.reset()
    assert ti.interrupted == False
    
    print("✓ TouchInterrupt reset works")

def test_hotkey_manual():
    """
    MANUAL TEST: Hotkey detection.
    
    Instructions:
    1. Run this test
    2. Press Ctrl+Alt+[ within 5 seconds
    3. Should see "Hotkey triggered!" message
    """
    print("\n" + "="*50)
    print("MANUAL TEST: Hotkey Detection")
    print("="*50)
    print("Press Ctrl+Alt+[ within 5 seconds...")
    print("="*50 + "\n")
    
    triggered = []
    
    def on_trigger():
        print("✓ Hotkey triggered!")
        triggered.append(True)
    
    hm = HotkeyManager()
    hm.register(HotkeyManager.HOTKEY_ADD_EVIDENCE, MOD_ALT, VK_C, on_trigger)
    hm.start()
    
    time.sleep(5)
    
    hm.stop()
    
    if len(triggered) > 0:
        print("✓ PASS: Hotkey was detected")
    else:
        print("⚠ FAIL: No hotkey detected (did you press Ctrl+Alt+[?)")

def test_mouse_click_manual():
    """
    MANUAL TEST: Mouse click detection.
    
    Instructions:
    1. Run this test
    2. Click anywhere within 5 seconds
    3. Should see "Mouse click detected!" message
    """
    print("\n" + "="*50)
    print("MANUAL TEST: Mouse Click Detection")
    print("="*50)
    print("Click anywhere within 5 seconds...")
    print("="*50 + "\n")
    
    clicked = []
    
    def on_click():
        print("✓ Mouse click detected!")
        clicked.append(True)
    
    ti = TouchInterrupt(on_interrupt=on_click)
    ti.start()
    
    time.sleep(5)
    
    ti.stop()
    
    if len(clicked) > 0:
        print("✓ PASS: Click was detected")
    else:
        print("⚠ FAIL: No click detected (did you click?)")

if __name__ == "__main__":
    import sys
    
    # Run unit tests
    test_hotkey_manager_basic()
    test_touch_interrupt_basic()
    test_touch_interrupt_reset()
    
    print("\n" + "="*50)
    print("All unit tests passed!")
    print("="*50)
    
    # Optional manual tests
    if len(sys.argv) > 1:
        if sys.argv[1] == "hotkey":
            test_hotkey_manual()
        elif sys.argv[1] == "mouse":
            test_mouse_click_manual()
    else:
        print("\nFor manual tests, run:")
        print("  python test_control_protocol.py hotkey")
        print("  python test_control_protocol.py mouse")
```

**Run Tests:**

```bash
# Unit tests
python tests/test_control_protocol.py

# Manual hotkey test
python tests/test_control_protocol.py hotkey

# Manual mouse test
python tests/test_control_protocol.py mouse
```

**Validation Criteria:**

- [ ] HotkeyManager starts/stops cleanly
- [ ] RegisterHotKey successfully registers Ctrl+Alt+[, Ctrl+Alt+], Ctrl+Shift+K
- [ ] WM_HOTKEY messages received when hotkeys pressed
- [ ] Callbacks execute correctly
- [ ] TouchInterrupt starts/stops cleanly
- [ ] WH_MOUSE_LL hook installs successfully
- [ ] Mouse clicks detected (any button)
- [ ] Callbacks execute in separate thread (don't block message loop)
- [ ] No pynput/keyboard/mouse dependencies (pure Win32)

---

## PHASE 6: Main Integration & MVP

**Goal:** Wire all components together to create a working end-to-end system. After this phase, you'll have a fully functional vision-based coding assistant (without audio).

**What You'll Test:**

1. Ctrl+Alt+[ → capture screenshots ✓
2. Ctrl+Alt+] → send to AI → get code → elastic typing ✓
3. Mouse click → pause ✓
4. Ctrl+Alt+] → resume ✓
5. Smart Eraser → corrections ✓

---

### 6.1 — Build `utils/cleanup.py`

**Purpose:** Clean shutdown of all hooks, threads, and resources.

```python
# utils/cleanup.py

import sys
import os
import threading
import gc

class Cleanup:
    """
    Manages clean shutdown of all PhantomKey components.
    
    Ensures:
    - All Win32 hooks are unregistered
    - All threads are stopped
    - Temp files are deleted
    - Memory is cleared
    """
    
    def __init__(self):
        self.hooks = []           # List of unhook functions
        self.temp_files = []      # List of temp file paths
        self.threads = []         # List of (thread, stop_func) tuples
        self.components = []      # List of (name, component) with .stop() method
    
    def register_hook(self, unhook_func: callable):
        """Register a hook unhook function (e.g., UnhookWindowsHookEx wrapper)."""
        self.hooks.append(unhook_func)
    
    def register_temp_file(self, path: str):
        """Register a temporary file for deletion on exit."""
        self.temp_files.append(path)
    
    def register_thread(self, thread: threading.Thread, stop_func: callable = None):
        """Register a thread for cleanup."""
        self.threads.append((thread, stop_func))
    
    def register_component(self, name: str, component):
        """Register a component with a .stop() method."""
        self.components.append((name, component))
    
    def execute(self):
        """Execute cleanup sequence."""
        print("\n" + "="*50)
        print("🧹 CLEANUP INITIATED")
        print("="*50)
        
        # 1. Stop all registered components
        for name, component in self.components:
            try:
                if hasattr(component, 'stop'):
                    print(f"Stopping {name}...")
                    component.stop()
            except Exception as e:
                print(f"⚠ Error stopping {name}: {e}")
        
        # 2. Unhook all Win32 hooks
        for unhook in self.hooks:
            try:
                unhook()
            except Exception as e:
                print(f"⚠ Error unhooking: {e}")
        
        # 3. Stop all threads
        for thread, stop_func in self.threads:
            try:
                if stop_func:
                    stop_func()
                if thread.is_alive():
                    thread.join(timeout=1.0)
            except Exception as e:
                print(f"⚠ Error stopping thread: {e}")
        
        # 4. Delete temp files
        for filepath in self.temp_files:
            try:
                if os.path.exists(filepath):
                    os.remove(filepath)
                    print(f"Deleted temp file: {filepath}")
            except Exception as e:
                print(f"⚠ Error deleting {filepath}: {e}")
        
        # 5. Clear sensitive memory
        gc.collect()
        
        print("✓ Cleanup complete")
        print("="*50)
        
        # 6. Exit
        sys.exit(0)
```

---

### 6.2 — Build `main.py` (MVP Version)

**Purpose:** Main entry point that wires everything together.

```python
# main.py

import asyncio
import time
from config import *
from core.ghost_hand import GhostHand
from core.stealth_capture import StealthPerception
from core.context_brain import ContextBrain
from core.control_protocol import ControlProtocol
from ai.api_client import AIClient
from utils.cleanup import Cleanup

class PhantomKey:
    """
    PhantomKey v6.0 - AI-Powered Coding Assistant
    
    MVP Version: Vision + Elastic Typing
    (Audio will be added in Phase 8)
    """
    
    def __init__(self, api_key: str, endpoint: str, deployment_name: str):
        """
        Initialize PhantomKey.
        
        Args:
            api_key: Azure OpenAI API key
            endpoint: Azure OpenAI endpoint URL
            deployment_name: GPT-4o deployment name
        """
        print("\n" + "="*50)
        print("PhantomKey v6.0 - Initializing...")
        print("="*50)
        
        # Initialize cleanup first
        self.cleanup = Cleanup()
        
        # Initialize core components
        print("⚙ Initializing Ghost Hand...")
        self.ghost_hand = GhostHand()
        self.cleanup.register_component("GhostHand", self.ghost_hand)
        
        print("⚙ Initializing Screen Capture...")
        self.perception = StealthPerception()
        
        print("⚙ Initializing AI Client...")
        self.ai_client = AIClient(
            api_key=api_key,
            endpoint=endpoint,
            deployment_name=deployment_name
        )
        
        print("⚙ Initializing Context Brain...")
        self.brain = ContextBrain(self.ai_client)
        
        print("⚙ Initializing Control Protocol...")
        self.control = ControlProtocol(
            ghost_hand=self.ghost_hand,
            perception=self.perception,
            brain=self.brain,
            cleanup=self.cleanup
        )
        self.cleanup.register_component("ControlProtocol", self.control)
        
        print("✓ Initialization complete")
        print("="*50 + "\n")
    
    def start(self):
        """Start PhantomKey."""
        print("🚀 Starting PhantomKey...")
        print()
        
        # Start Ghost Hand (keyboard hook)
        self.ghost_hand.start()
        time.sleep(0.2)  # Let hook initialize
        
        # Setup and start control protocol (hotkeys + mouse)
        self.control.setup()
        self.control.start()
        
        print("\n" + "="*50)
        print("✓ PhantomKey is now ACTIVE")
        print("="*50)
        print("Controls:")
        print("  Ctrl+Alt+[       → Capture screenshot (stack)")
        print("  Ctrl+Alt+]       → Deploy AI solution")
        print("  Mouse Click → Pause (manual typing)")
        print("  Ctrl+Shift+K → Kill switch")
        print("="*50 + "\n")
        
        # Keep alive
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n⚠ Keyboard interrupt received")
            self.cleanup.execute()

def main():
    """Entry point."""
    import os
    from dotenv import load_dotenv
    
    # Load environment variables
    load_dotenv()
    
    # Get Azure OpenAI credentials
    api_key = os.getenv("AZURE_OPENAI_API_KEY")
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
    deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT")
    
    # Validate configuration
    if not api_key:
        print("❌ Error: AZURE_OPENAI_API_KEY not set in environment")
        print("Create a .env file with:")
        print("  AZURE_OPENAI_API_KEY=your_key_here")
        print("  AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/")
        print("  AZURE_OPENAI_DEPLOYMENT=your_gpt4o_deployment_name")
        return
    
    if not endpoint:
        print("❌ Error: AZURE_OPENAI_ENDPOINT not set")
        return
    
    if not deployment:
        print("❌ Error: AZURE_OPENAI_DEPLOYMENT not set")
        return
    
    # Create and start PhantomKey
    phantom = PhantomKey(
        api_key=api_key,
        endpoint=endpoint,
        deployment_name=deployment
    )
    phantom.start()

if __name__ == "__main__":
    main()
```

---

### 6.3 — Create `.env` Configuration File

Create a `.env` file in your project root:

```env
# Azure OpenAI Configuration
AZURE_OPENAI_API_KEY=your_api_key_here
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT=your_gpt4o_deployment_name
```

Install python-dotenv:

```bash
pip install python-dotenv
```

---

### 6.4 — Integration Test Protocol

Create `tests/test_integration.py`:

```python
# tests/test_integration.py

"""
Integration tests for PhantomKey MVP.

These tests verify the complete end-to-end flow:
Ctrl+Alt+[ → Ctrl+Alt+] → AI → Code → Elastic Typing
"""

import time
import os

def test_phase_1_4_integration():
    """
    Verify Phases 1-4 are working together.
    
    Prerequisites:
    - Phases 1-4 completed
    - Azure OpenAI configured in .env
    """
    from core.ghost_hand import GhostHand
    from core.stealth_capture import StealthPerception
    from core.context_brain import ContextBrain
    from ai.api_client import AIClient
    
    # Load config
    from dotenv import load_dotenv
    load_dotenv()
    
    api_key = os.getenv("AZURE_OPENAI_API_KEY")
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
    deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT")
    
    assert api_key, "AZURE_OPENAI_API_KEY not set"
    assert endpoint, "AZURE_OPENAI_ENDPOINT not set"
    assert deployment, "AZURE_OPENAI_DEPLOYMENT not set"
    
    # Initialize components
    ghost_hand = GhostHand()
    perception = StealthPerception()
    ai_client = AIClient(api_key, endpoint, deployment)
    brain = ContextBrain(ai_client)
    
    # Start ghost hand
    ghost_hand.start()
    time.sleep(0.2)
    
    assert ghost_hand.running, "GhostHand failed to start"
    assert ghost_hand.hook_handle is not None, "Hook not installed"
    
    # Test screen capture
    img = perception.capture.capture_to_base64()
    assert len(img) > 0, "Screen capture failed"
    
    print("✓ Phases 1-4 integration working")
    
    ghost_hand.stop()

def test_full_pipeline_manual():
    """
    MANUAL TEST: Full Ctrl+Alt+] pipeline.
    
    Instructions:
    1. Run: python main.py
    2. Open a code editor (VS Code, Notepad++)
    3. Write a comment: "# TODO: write fibonacci function"
    4. Press Ctrl+Alt+[ (captures the screen)
    5. Press Ctrl+Alt+] (triggers AI)
    6. Wait for AI response (2-5 seconds)
    7. Start typing random keys
    8. Verify: Your random keys become the AI's code
    9. Press Ctrl+Shift+K to exit
    
    Expected Behavior:
    - Ctrl+Alt+[: Console shows "📸 Capturing screenshot..."
    - Ctrl+Alt+]: Console shows "🚀 DEPLOYING..."
    - After AI responds: "✓ Solution loaded into buffer"
    - When you type: Characters get substituted with AI code
    - Random keystrokes → AI code appears in editor
    """
    print("\n" + "="*50)
    print("MANUAL TEST: Full Pipeline")
    print("="*50)
    print("1. Run: python main.py")
    print("2. Follow instructions in terminal")
    print("3. Test Ctrl+Alt+[, Ctrl+Alt+], typing flow")
    print("="*50)

def test_mouse_interrupt_manual():
    """
    MANUAL TEST: Mouse interrupt functionality.
    
    Instructions:
    1. Run: python main.py
    2. Open a code editor
    3. Press Ctrl+Alt+] (start deployment)
    4. While waiting for AI, click anywhere
    5. Verify: Console shows "🖱 Mouse click detected - pausing"
    6. Type normally (should NOT substitute)
    7. Press Ctrl+Alt+] again to resume
    8. Now typing should substitute again
    """
    print("\n" + "="*50)
    print("MANUAL TEST: Mouse Interrupt")
    print("="*50)
    print("1. Run: python main.py")
    print("2. Press Ctrl+Alt+]")
    print("3. Click mouse while waiting")
    print("4. Verify pause/resume behavior")
    print("="*50)

def test_smart_eraser_manual():
    """
    MANUAL TEST: Smart Eraser corrections.
    
    Instructions:
    1. Run: python main.py
    2. Open code editor
    3. Write: "def foo():"
    4. Press Ctrl+Alt+[, then Ctrl+Alt+]
    5. Say/type: "change function name to bar"
    6. AI should return: "def bar():"
    7. Smart Eraser should:
        a. Auto-backspace "foo" (3 chars)
        b. Load "bar" into buffer
    8. When you type next 3 keys, should see "bar"
    
    Expected Behavior:
    - Backspaces happen automatically (fast)
    - Then buffer loads "bar():"
    - Your next keystrokes → "bar():" appears
    """
    print("\n" + "="*50)
    print("MANUAL TEST: Smart Eraser")
    print("="*50)
    print("1. Type: def foo():")
    print("2. Ask AI to rename to bar")
    print("3. Watch auto-backspace + new code load")
    print("="*50)

def test_stress_rapid_alt_d():
    """
    Stress test: Rapid Ctrl+Alt+] presses should not crash.
    """
    print("\n⚠ This test requires main.py to be running")
    print("Press Ctrl+Alt+] rapidly 10 times and verify no crash")

if __name__ == "__main__":
    import sys
    
    # Unit test
    try:
        test_phase_1_4_integration()
        print("\n✓ Integration test passed")
    except Exception as e:
        print(f"\n❌ Integration test failed: {e}")
        import traceback
        traceback.print_exc()
    
    # Manual tests
    print("\n" + "="*50)
    print("Manual tests available:")
    print("="*50)
    print("python test_integration.py pipeline")
    print("python test_integration.py mouse")
    print("python test_integration.py eraser")
    print("="*50)
    
    if len(sys.argv) > 1:
        if sys.argv[1] == "pipeline":
            test_full_pipeline_manual()
        elif sys.argv[1] == "mouse":
            test_mouse_interrupt_manual()
        elif sys.argv[1] == "eraser":
            test_smart_eraser_manual()
```

---

### 6.5 — Validation Checklist: Phase 6

**Basic Functionality:**

- [ ] `python main.py` starts without errors
- [ ] Console shows "PhantomKey is now ACTIVE"
- [ ] Ghost Hand hook installs (no error messages)
- [ ] Hotkeys register successfully (no registration failures)

**Ctrl+Alt+[ (Evidence Capture):**

- [ ] Ctrl+Alt+[ captures screenshot silently
- [ ] Console shows: "📸 Capturing screenshot..."
- [ ] Stack size increases with each Ctrl+Alt+[
- [ ] No focus loss to active window

**Ctrl+Alt+] (Full Pipeline):**

- [ ] Ctrl+Alt+] pauses Ghost Hand
- [ ] Console shows deployment progress
- [ ] AI API call completes (2-5 seconds)
- [ ] Code loads into buffer
- [ ] Ghost Hand resumes automatically
- [ ] Typing random keys → AI code appears in editor

**Elastic Substitution:**

- [ ] Random keystrokes get substituted with buffer content
- [ ] Timing looks natural (variable delays)
- [ ] Unicode characters work (if in code)
- [ ] Multi-line code maintains formatting

**Mouse Interrupt:**

- [ ] Click during typing → pauses immediately
- [ ] Console shows "🖱 Mouse click detected"
- [ ] Typing after click is normal (no substitution)
- [ ] Ctrl+Alt+] resumes elastic typing

**Smart Eraser:**

- [ ] Load new code while buffer has content
- [ ] Auto-backspaces divergent suffix
- [ ] Loads only new content into buffer
- [ ] No duplicate/missing characters

**Kill Switch:**

- [ ] Ctrl+Shift+K stops everything
- [ ] Hooks unregister cleanly
- [ ] Process exits gracefully
- [ ] No hung threads

**Edge Cases:**

- [ ] Ctrl+Alt+] with empty evidence stack → auto-captures current screen
- [ ] Ctrl+Alt+] while already deploying → ignores duplicate request
- [ ] Empty AI response → resumes without loading (no crash)
- [ ] Very long code (1000+ chars) → works correctly
- [ ] Rapid Ctrl+Alt+] spam → doesn't crash

---

## PHASE 7: Security & Process Masking

**Goal:** Add stealth features to reduce detectability. These are optional but recommended for production use.

**Features:**

- Process name masking (Task Manager shows different name)
- Console window hiding
- Memory clearing on exit

---

### 7.1 — Build `utils/process_mask.py`

```python
# utils/process_mask.py

import ctypes
import sys
import os

def mask_process_name(new_name: str = "RuntimeBroker.exe"):
    """
    Rename the current process in memory.
    
    This changes how the process appears in Task Manager.
    Note: This is cosmetic only - doesn't hide from kernel-level inspection.
    
    Args:
        new_name: Process name to display (default: RuntimeBroker.exe)
                 Common Windows processes: svchost.exe, RuntimeBroker.exe,
                 dwm.exe, ctfmon.exe
    """
    try:
        # Method 1: Modify sys.argv[0] (affects Python-level inspection)
        sys.argv[0] = new_name
        
        # Method 2: Set console title (if console app)
        kernel32 = ctypes.windll.kernel32
        kernel32.SetConsoleTitleW(new_name)
        
        print(f"✓ Process masked as: {new_name}")
    
    except Exception as e:
        print(f"⚠ Process masking failed: {e}")

def hide_console_window():
    """
    Hide the console window.
    
    Makes the application run in the background without a visible terminal.
    The process still runs, but user won't see the console.
    """
    try:
        kernel32 = ctypes.windll.kernel32
        user32 = ctypes.windll.user32
        
        # Get console window handle
        hwnd = kernel32.GetConsoleWindow()
        
        if hwnd:
            # SW_HIDE = 0 (hide window)
            user32.ShowWindow(hwnd, 0)
            print("✓ Console window hidden")
            return True
        else:
            # No console window (already hidden or not a console app)
            return False
    
    except Exception as e:
        print(f"⚠ Failed to hide console: {e}")
        return False

def show_console_window():
    """
    Show the console window (for debugging).
    
    Useful during development to re-show console after hiding it.
    """
    try:
        kernel32 = ctypes.windll.kernel32
        user32 = ctypes.windll.user32
        
        hwnd = kernel32.GetConsoleWindow()
        
        if hwnd:
            # SW_SHOW = 5 (show window)
            user32.ShowWindow(hwnd, 5)
            print("✓ Console window shown")
            return True
        return False
    
    except Exception as e:
        print(f"⚠ Failed to show console: {e}")
        return False
```

---

### 7.2 — Update `utils/cleanup.py` (Add Memory Clearing)

Add to the existing `cleanup.py`:

```python
# Add this method to the Cleanup class

def clear_sensitive_memory(self):
    """
    Clear sensitive data from memory before exit.
    
    Overwrites sensitive variables and forces garbage collection.
    Note: This is basic protection - determined attackers with memory dumps
    can still potentially recover data.
    """
    try:
        # Import garbage collector
        import gc
        
        # List of sensitive variable names to clear
        # (Add more as needed based on your implementation)
        sensitive_vars = [
            'api_key',
            'AZURE_OPENAI_API_KEY',
            'access_token',
            'session_token'
        ]
        
        # Clear from globals
        for var in sensitive_vars:
            if var in globals():
                globals()[var] = None
        
        # Force garbage collection multiple times
        for _ in range(3):
            gc.collect()
        
        print("✓ Sensitive memory cleared")
    
    except Exception as e:
        print(f"⚠ Memory clearing failed: {e}")
```

Update the `execute()` method to call it:

```python
def execute(self):
    """Execute cleanup sequence."""
    print("\n" + "="*50)
    print("🧹 CLEANUP INITIATED")
    print("="*50)
    
    # ... existing cleanup code ...
    
    # 5. Clear sensitive memory (NEW)
    self.clear_sensitive_memory()
    
    print("✓ Cleanup complete")
    print("="*50)
    
    # 6. Exit
    sys.exit(0)
```

---

### 7.3 — Update `main.py` (Add Stealth Mode)

Add stealth features to main.py:

```python
# Add to PhantomKey class

def __init__(self, api_key: str, endpoint: str, deployment_name: str,
             stealth_mode: bool = True):
    """
    Initialize PhantomKey.
    
    Args:
        api_key: Azure OpenAI API key
        endpoint: Azure OpenAI endpoint URL
        deployment_name: GPT-4o deployment name
        stealth_mode: Enable process masking and console hiding
    """
    self.stealth_mode = stealth_mode
    
    # ... existing initialization ...

def start(self):
    """Start PhantomKey."""
    
    # Apply stealth features (NEW)
    if self.stealth_mode:
        from utils.process_mask import mask_process_name, hide_console_window
        
        print("🕵 Applying stealth mode...")
        mask_process_name("RuntimeBroker.exe")
        time.sleep(0.1)
        hide_console_window()
    
    print("🚀 Starting PhantomKey...")
    
    # ... rest of start() method ...
```

Update the main() function:

```python
def main():
    """Entry point."""
    import os
    import argparse
    from dotenv import load_dotenv
    
    # Parse command line arguments (NEW)
    parser = argparse.ArgumentParser(description="PhantomKey v6.0")
    parser.add_argument(
        "--no-stealth",
        action="store_true",
        help="Disable stealth mode (keep console visible)"
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Debug mode (implies --no-stealth)"
    )
    args = parser.parse_args()
    
    # Load environment variables
    load_dotenv()
    
    # ... existing config validation ...
    
    # Create and start PhantomKey
    phantom = PhantomKey(
        api_key=api_key,
        endpoint=endpoint,
        deployment_name=deployment,
        stealth_mode=not (args.no_stealth or args.debug)  # NEW
    )
    phantom.start()
```

---

### 7.4 — Debug Checkpoint: Phase 7

Create `tests/test_security.py`:

```python
# tests/test_security.py

import time
import ctypes
from utils.process_mask import mask_process_name, hide_console_window, show_console_window

def test_process_masking():
    """Test process name masking."""
    print("Testing process name masking...")
    
    original_name = "test_security.py"
    masked_name = "RuntimeBroker.exe"
    
    mask_process_name(masked_name)
    
    # Verify console title changed
    kernel32 = ctypes.windll.kernel32
    buffer = ctypes.create_unicode_buffer(256)
    kernel32.GetConsoleTitleW(buffer, 256)
    
    title = buffer.value
    print(f"Console title: {title}")
    
    # Note: Process name in Task Manager requires manual verification
    print("✓ Process masking applied")
    print("⚠ Check Task Manager to verify process name")

def test_console_hide_show():
    """Test console window hiding/showing."""
    print("Testing console hide/show...")
    
    kernel32 = ctypes.windll.kernel32
    user32 = ctypes.windll.user32
    hwnd = kernel32.GetConsoleWindow()
    
    if not hwnd:
        print("⚠ No console window found (not a console app)")
        return
    
    # Test hiding
    print("Hiding console in 2 seconds...")
    time.sleep(2)
    hide_console_window()
    time.sleep(2)
    
    # Test showing
    show_console_window()
    print("✓ Console window shown again")

def test_memory_clearing():
    """Test sensitive memory clearing."""
    from utils.cleanup import Cleanup
    
    cleanup = Cleanup()
    
    # Set some "sensitive" test variables
    globals()['api_key'] = "test_secret_key_12345"
    globals()['access_token'] = "test_token_67890"
    
    print("Before cleanup:")
    print(f"  api_key: {globals().get('api_key')}")
    print(f"  access_token: {globals().get('access_token')}")
    
    cleanup.clear_sensitive_memory()
    
    print("After cleanup:")
    print(f"  api_key: {globals().get('api_key')}")
    print(f"  access_token: {globals().get('access_token')}")
    
    assert globals().get('api_key') is None
    assert globals().get('access_token') is None
    
    print("✓ Sensitive memory cleared successfully")

def test_task_manager_manual():
    """
    MANUAL TEST: Verify process masking in Task Manager.
    
    Instructions:
    1. Run: python main.py
    2. Open Task Manager (Ctrl+Shift+Esc)
    3. Go to "Details" tab
    4. Look for process named "RuntimeBroker.exe" or "python.exe"
    5. Verify the masked name appears
    
    Note: Masking may not work in all scenarios (depends on how
    Python is launched, whether it's packaged with PyInstaller, etc.)
    """
    print("\n" + "="*50)
    print("MANUAL TEST: Task Manager Verification")
    print("="*50)
    print("1. Run: python main.py")
    print("2. Open Task Manager → Details tab")
    print("3. Look for RuntimeBroker.exe or python.exe")
    print("4. Verify process name masking")
    print("="*50)

if __name__ == "__main__":
    import sys
    
    # Run tests
    print("="*50)
    print("Security Tests")
    print("="*50 + "\n")
    
    if len(sys.argv) > 1 and sys.argv[1] == "hide":
        test_console_hide_show()
    elif len(sys.argv) > 1 and sys.argv[1] == "manual":
        test_task_manager_manual()
    else:
        test_process_masking()
        test_memory_clearing()
        
        print("\nAdditional tests:")
        print("  python test_security.py hide    # Test console hiding")
        print("  python test_security.py manual  # Task Manager verification")
```

**Validation Criteria:**

- [ ] Process name changes in Task Manager (check Details tab)
- [ ] Console window hides successfully
- [ ] Console can be re-shown for debugging
- [ ] Sensitive variables cleared from memory
- [ ] Garbage collection runs multiple times
- [ ] Kill switch still works with stealth enabled
- [ ] `--no-stealth` flag keeps console visible
- [ ] `--debug` flag disables stealth

**Usage Examples:**

```bash
# Normal mode (stealth enabled)
python main.py

# Debug mode (no stealth, console visible)
python main.py --debug

# No stealth but not debug
python main.py --no-stealth
```

---

## PHASE 8: Audio Sentry System

**Goal:** Add audio intelligence for hot-swap and shadow commander features.

**Features:**

1. **Loopback Capture:** Monitor system audio (Zoom/Teams conversations)
2. **Microphone Capture:** Monitor user whispers
3. **Density Filter:** Trigger on high-density coding phrases
4. **Shadow Commander:** Any mic input = instant command
5. **Hot-Swap:** Interrupt current typing, inject new solution

**Why This is Last:**

- Most complex subsystem (hardware dependencies, latency tuning)
- MVP works perfectly without it (vision + elastic typing is enough)
- Easier to debug when core system is stable

---

### 8.1 — Install Audio Dependencies

```bash
pip install soundcard faster-whisper
```

**Note:** `faster-whisper` will download the Whisper model on first run (~40MB for tiny.en).

---

### 8.2 — Build `core/audio_stream.py`

**Purpose:** Base class for audio capture with threading support.

```python
# core/audio_stream.py

import numpy as np
import queue
import threading
import time

class AudioStream:
    """
    Base class for audio capture with threaded buffering.
    
    Captures audio in a background thread and buffers chunks
    for transcription processing.
    """
    
    def __init__(self, sample_rate: int = 16000, chunk_duration: float = 3.0):
        """
        Args:
            sample_rate: Audio sample rate in Hz (16000 for Whisper)
            chunk_duration: Duration of audio chunks in seconds
        """
        self.sample_rate = sample_rate
        self.chunk_duration = chunk_duration
        self.chunk_size = int(sample_rate * chunk_duration)
        
        self.buffer = queue.Queue(maxsize=10)
        self.running = False
        self.thread = None
    
    def start(self):
        """Start the audio capture thread."""
        if self.running:
            return
        
        self.running = True
        self.thread = threading.Thread(
            target=self._capture_loop,
            daemon=True,
            name=f"{self.__class__.__name__}-Thread"
        )
        self.thread.start()
    
    def stop(self):
        """Stop the audio capture thread."""
        self.running = False
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=2.0)
        self.thread = None
    
    def _capture_loop(self):
        """
        Audio capture loop (runs in background thread).
        Override this in subclasses.
        """
        raise NotImplementedError("Subclasses must implement _capture_loop")
    
    def get_chunk(self, timeout: float = 1.0) -> np.ndarray | None:
        """
        Get the next audio chunk from buffer.
        
        Args:
            timeout: Max time to wait for chunk (seconds)
        
        Returns:
            Audio chunk as numpy array, or None if timeout
        """
        try:
            return self.buffer.get(timeout=timeout)
        except queue.Empty:
            return None
```

---

### 8.3 — Build `core/loopback_capture.py`

**Purpose:** Capture system audio (e.g., Zoom calls, YouTube, etc.)

```python
# core/loopback_capture.py

import soundcard as sc
import numpy as np
from core.audio_stream import AudioStream

class LoopbackCapture(AudioStream):
    """
    Captures system audio using soundcard loopback.
    
    This monitors all audio playing on the computer (Zoom calls,
    YouTube videos, system sounds, etc.)
    """
    
    def __init__(self, sample_rate: int = 16000, chunk_duration: float = 3.0):
        super().__init__(sample_rate, chunk_duration)
        
        # Get default speaker (loopback device)
        try:
            self.device = sc.default_speaker()
            print(f"✓ Loopback device: {self.device.name}")
        except Exception as e:
            print(f"⚠ Failed to get loopback device: {e}")
            self.device = None
    
    def _capture_loop(self):
        """Capture audio from system loopback."""
        if not self.device:
            print("⚠ No loopback device available")
            return
        
        try:
            with self.device.recorder(samplerate=self.sample_rate) as mic:
                while self.running:
                    # Record chunk
                    chunk = mic.record(numframes=self.chunk_size)
                    
                    # Convert to mono if stereo
                    if chunk.ndim > 1:
                        chunk = chunk.mean(axis=1)
                    
                    # Add to buffer (non-blocking)
                    try:
                        self.buffer.put_nowait(chunk)
                    except queue.Full:
                        # Buffer full, drop oldest
                        try:
                            self.buffer.get_nowait()
                            self.buffer.put_nowait(chunk)
                        except:
                            pass
        
        except Exception as e:
            print(f"⚠ Loopback capture error: {e}")
```

---

### 8.4 — Build `core/microphone_capture.py`

**Purpose:** Capture user's microphone input (whispered commands).

```python
# core/microphone_capture.py

import soundcard as sc
import numpy as np
from core.audio_stream import AudioStream

class MicrophoneCapture(AudioStream):
    """
    Captures microphone audio for Shadow Commander.
    
    This monitors the user's physical microphone for whispered
    commands (e.g., "use recursion instead").
    """
    
    def __init__(self, sample_rate: int = 16000, chunk_duration: float = 3.0):
        super().__init__(sample_rate, chunk_duration)
        
        # Get default microphone
        try:
            self.device = sc.default_microphone()
            print(f"✓ Microphone device: {self.device.name}")
        except Exception as e:
            print(f"⚠ Failed to get microphone: {e}")
            self.device = None
    
    def _capture_loop(self):
        """Capture audio from microphone."""
        if not self.device:
            print("⚠ No microphone available")
            return
        
        try:
            with self.device.recorder(samplerate=self.sample_rate) as mic:
                while self.running:
                    # Record chunk
                    chunk = mic.record(numframes=self.chunk_size)
                    
                    # Convert to mono if stereo
                    if chunk.ndim > 1:
                        chunk = chunk.mean(axis=1)
                    
                    # Add to buffer (non-blocking)
                    try:
                        self.buffer.put_nowait(chunk)
                    except queue.Full:
                        # Buffer full, drop oldest
                        try:
                            self.buffer.get_nowait()
                            self.buffer.put_nowait(chunk)
                        except:
                            pass
        
        except Exception as e:
            print(f"⚠ Microphone capture error: {e}")
```

---

### 8.5 — Build `core/transcriber.py`

**Purpose:** Convert audio to text using Whisper.

```python
# core/transcriber.py

import numpy as np
from faster_whisper import WhisperModel

class Transcriber:
    """
    Transcribes audio to text using faster-whisper.
    
    Uses the 'tiny.en' model for speed (200-500ms latency).
    Larger models (base, small) are more accurate but slower.
    """
    
    def __init__(self, model_size: str = "tiny.en"):
        """
        Args:
            model_size: Whisper model size
                       - tiny.en: Fastest, least accurate (~40MB)
                       - base.en: Balanced (~140MB)
                       - small.en: Better accuracy (~460MB)
        """
        print(f"Loading Whisper model: {model_size}...")
        
        self.model = WhisperModel(
            model_size,
            device="cpu",           # Use "cuda" if GPU available
            compute_type="int8"     # Quantized for speed
        )
        
        print(f"✓ Whisper model loaded: {model_size}")
    
    def transcribe(self, audio: np.ndarray) -> str:
        """
        Transcribe audio chunk to text.
        
        Args:
            audio: Audio data as numpy array (mono, 16kHz)
        
        Returns:
            Transcribed text (empty string if no speech detected)
        """
        try:
            # Whisper expects float32 normalized to [-1, 1]
            if audio.dtype != np.float32:
                audio = audio.astype(np.float32)
            
            # Normalize if needed
            if audio.max() > 1.0 or audio.min() < -1.0:
                audio = audio / np.abs(audio).max()
            
            # Transcribe
            segments, info = self.model.transcribe(
                audio,
                beam_size=1,         # Faster, less accurate
                language="en",       # English only
                vad_filter=True,     # Filter non-speech
                vad_parameters=dict(
                    min_silence_duration_ms=500  # Ignore brief pauses
                )
            )
            
            # Collect text from segments
            text = " ".join([seg.text for seg in segments])
            return text.strip()
        
        except Exception as e:
            print(f"⚠ Transcription error: {e}")
            return ""
```

---

### 8.6 — Build `core/density_filter.py`

**Purpose:** Detect high-density coding phrases to trigger hot-swap.

```python
# core/density_filter.py

class DensityFilter:
    """
    Filters transcribed text for coding-related phrases.
    
    Triggers hot-swap only when density score exceeds threshold,
    preventing false positives from casual conversation.
    
    Example:
    - "Can you optimize this using a hash map?" → Score: 10 → TRIGGER
    - "How are you doing today?" → Score: 0 → IGNORE
    """
    
    # Tier A: High-value technical phrases (5 points each)
    TIER_A = {
        "hash map": 5,
        "dictionary": 5,
        "binary search": 5,
        "optimize": 5,
        "time complexity": 5,
        "space complexity": 5,
        "edge case": 4,
        "recursive": 4,
        "iterative": 4,
        "dynamic programming": 5,
        "two pointer": 4,
        "sliding window": 4,
        "breadth first": 4,
        "depth first": 4,
        "memoization": 4,
    }
    
    # Tier B: Generic action words (2 points each)
    TIER_B = {
        "change": 2,
        "fix": 2,
        "modify": 2,
        "update": 2,
        "add": 2,
        "remove": 2,
        "refactor": 3,
        "implement": 3,
        "create": 2,
        "delete": 2,
    }
    
    # Threshold: Require at least 7 points to trigger
    THRESHOLD = 7
    
    def __init__(self, threshold: int = None):
        """
        Args:
            threshold: Minimum score to trigger (default: 7)
        """
        self.threshold = threshold or self.THRESHOLD
    
    def calculate_score(self, text: str) -> int:
        """
        Calculate density score for text.
        
        Args:
            text: Transcribed text to analyze
        
        Returns:
            Total score (sum of matched phrase points)
        """
        score = 0
        text_lower = text.lower()
        
        # Check Tier A phrases
        for phrase, points in self.TIER_A.items():
            if phrase in text_lower:
                score += points
        
        # Check Tier B phrases
        for phrase, points in self.TIER_B.items():
            if phrase in text_lower:
                score += points
        
        return score
    
    def should_trigger(self, text: str) -> bool:
        """
        Determine if text should trigger hot-swap.
        
        Args:
            text: Transcribed text
        
        Returns:
            True if score >= threshold, False otherwise
        """
        score = self.calculate_score(text)
        return score >= self.threshold
    
    def analyze(self, text: str) -> dict:
        """
        Detailed analysis of text (for debugging).
        
        Returns:
            {
                "text": original text,
                "score": total score,
                "threshold": threshold value,
                "should_trigger": bool,
                "matched_phrases": [(phrase, points), ...]
            }
        """
        score = 0
        matched = []
        text_lower = text.lower()
        
        # Check all phrases
        for phrase, points in {**self.TIER_A, **self.TIER_B}.items():
            if phrase in text_lower:
                score += points
                matched.append((phrase, points))
        
        return {
            "text": text,
            "score": score,
            "threshold": self.threshold,
            "should_trigger": score >= self.threshold,
            "matched_phrases": matched
        }
```

---

### 8.7 — Build `core/shadow_commander.py`

**Purpose:** Process microphone input as instant commands (no density filter).

```python
# core/shadow_commander.py

class ShadowCommander:
    """
    Processes microphone input as instant commands.
    
    Unlike density filter, ANY non-empty mic input triggers a command.
    This allows whispered directives like:
    - "use recursion instead"
    - "add error handling"
    - "make it faster"
    
    The AI receives this as additional context for the next solution.
    """
    
    def __init__(self):
        self.last_command = ""
        self.command_history = []
        self.max_history = 10
    
    def process(self, text: str) -> tuple[bool, str]:
        """
        Process microphone transcription as command.
        
        Args:
            text: Transcribed text from microphone
        
        Returns:
            (should_trigger, command_text)
            - should_trigger: True if non-empty text
            - command_text: The command string
        """
        text = text.strip()
        
        if not text:
            return (False, "")
        
        # Any non-empty text = command
        self.last_command = text
        self.command_history.append(text)
        
        # Limit history
        if len(self.command_history) > self.max_history:
            self.command_history = self.command_history[-self.max_history:]
        
        return (True, text)
    
    def get_last_command(self) -> str:
        """Get the most recent command."""
        return self.last_command
    
    def get_history(self) -> list[str]:
        """Get command history."""
        return self.command_history.copy()
    
    def clear(self):
        """Clear command history."""
        self.last_command = ""
        self.command_history = []
```

---

### 8.8 — Build `core/audio_sentry.py`

**Purpose:** Main controller for audio intelligence system.

```python
# core/audio_sentry.py

import threading
import time
from core.loopback_capture import LoopbackCapture
from core.microphone_capture import MicrophoneCapture
from core.transcriber import Transcriber
from core.density_filter import DensityFilter
from core.shadow_commander import ShadowCommander

class AudioSentry:
    """
    Main audio intelligence controller.
    
    Orchestrates:
    1. Loopback capture (system audio) + density filter → hot-swap
    2. Microphone capture + shadow commander → instant commands
    
    Both trigger the on_hot_swap callback with transcribed text.
    """
    
    def __init__(self, on_hot_swap: callable):
        """
        Args:
            on_hot_swap: Callback function(text: str) to execute
                        when audio triggers new solution request
        """
        self.on_hot_swap = on_hot_swap
        
        # Audio capture
        self.loopback = LoopbackCapture()
        self.mic = MicrophoneCapture()
        
        # Processing
        self.transcriber = Transcriber()
        self.density_filter = DensityFilter()
        self.shadow_commander = ShadowCommander()
        
        self.running = False
        self.loopback_thread = None
        self.mic_thread = None
    
    def start(self):
        """Start audio monitoring."""
        if self.running:
            return
        
        print("🎤 Starting Audio Sentry...")
        
        self.running = True
        
        # Start audio capture
        self.loopback.start()
        self.mic.start()
        
        # Start processing threads (daemon=True for auto-cleanup)
        self.loopback_thread = threading.Thread(
            target=self._process_loopback,
            daemon=True,
            name="AudioSentry-Loopback"
        )
        self.loopback_thread.start()
        
        self.mic_thread = threading.Thread(
            target=self._process_mic,
            daemon=True,
            name="AudioSentry-Mic"
        )
        self.mic_thread.start()
        
        print("✓ Audio Sentry active")
    
    def stop(self):
        """Stop audio monitoring."""
        if not self.running:
            return
        
        print("🎤 Stopping Audio Sentry...")
        
        self.running = False
        
        # Stop capture
        self.loopback.stop()
        self.mic.stop()
        
        # Wait for threads
        if self.loopback_thread and self.loopback_thread.is_alive():
            self.loopback_thread.join(timeout=2.0)
        if self.mic_thread and self.mic_thread.is_alive():
            self.mic_thread.join(timeout=2.0)
        
        print("✓ Audio Sentry stopped")
    
    def _process_loopback(self):
        """
        Process loopback audio (system sounds).
        
        Runs in daemon thread:
        1. Get audio chunk
        2. Transcribe (blocking, but in separate thread)
        3. Check density filter
        4. If triggered, call on_hot_swap
        """
        print("  Loopback processor started")
        
        while self.running:
            # Get audio chunk (blocks up to 1 second)
            chunk = self.loopback.get_chunk(timeout=1.0)
            
            if chunk is None:
                continue
            
            # Transcribe (this is the slow part: 200-500ms)
            text = self.transcriber.transcribe(chunk)
            
            if not text:
                continue
            
            # Check density filter
            if self.density_filter.should_trigger(text):
                score = self.density_filter.calculate_score(text)
                print(f"🔊 Loopback trigger (score: {score}): {text}")
                
                # Call hot-swap callback
                try:
                    self.on_hot_swap(text)
                except Exception as e:
                    print(f"⚠ Hot-swap callback error: {e}")
    
    def _process_mic(self):
        """
        Process microphone audio (user whispers).
        
        Runs in daemon thread:
        1. Get audio chunk
        2. Transcribe (blocking, but in separate thread)
        3. Shadow commander (always triggers on non-empty)
        4. Call on_hot_swap
        """
        print("  Microphone processor started")
        
        while self.running:
            # Get audio chunk (blocks up to 1 second)
            chunk = self.mic.get_chunk(timeout=1.0)
            
            if chunk is None:
                continue
            
            # Transcribe
            text = self.transcriber.transcribe(chunk)
            
            if not text:
                continue
            
            # Shadow commander (always triggers)
            should_trigger, command = self.shadow_commander.process(text)
            
            if should_trigger:
                print(f"🎙 Shadow command: {command}")
                
                # Call hot-swap callback
                try:
                    self.on_hot_swap(command)
                except Exception as e:
                    print(f"⚠ Hot-swap callback error: {e}")
```

---

### 8.9 — Update `main.py` (Add Audio Integration)

Update the `PhantomKey` class:

```python
# Update __init__ method

def __init__(self, api_key: str, endpoint: str, deployment_name: str,
             stealth_mode: bool = True, enable_audio: bool = True):
    """
    Initialize PhantomKey.
    
    Args:
        api_key: Azure OpenAI API key
        endpoint: Azure OpenAI endpoint URL
        deployment_name: GPT-4o deployment name
        stealth_mode: Enable process masking and console hiding
        enable_audio: Enable audio sentry (hot-swap + shadow commander)
    """
    self.stealth_mode = stealth_mode
    self.enable_audio = enable_audio
    
    # ... existing initialization ...
    
    # Audio sentry (OPTIONAL - NEW)
    self.audio_sentry = None
    if enable_audio:
        print("⚙ Initializing Audio Sentry...")
        from core.audio_sentry import AudioSentry
        self.audio_sentry = AudioSentry(on_hot_swap=self._on_hot_swap)
        self.cleanup.register_component("AudioSentry", self.audio_sentry)
    
    # Update control protocol to include audio (if enabled)
    print("⚙ Initializing Control Protocol...")
    self.control = ControlProtocol(
        ghost_hand=self.ghost_hand,
        perception=self.perception,
        brain=self.brain,
        cleanup=self.cleanup,
        audio_sentry=self.audio_sentry  # NEW: can be None
    )
    self.cleanup.register_component("ControlProtocol", self.control)
    
    print("✓ Initialization complete")
    print("="*50 + "\n")

# Add hot-swap callback method

async def _on_hot_swap(self, transcript: str):
    """
    Called when audio triggers a new request.
    
    This is the hot-swap mechanism:
    1. Pause current typing
    2. Clear buffer (abandon current solution)
    3. Get current screen as context
    4. Process with audio transcript
    5. Load new solution
    6. Resume
    """
    print(f"\n⚡ HOT-SWAP triggered: {transcript}")
    
    # 1. Pause and clear
    self.ghost_hand.pause()
    self.ghost_hand.buffer.clear()
    
    # 2. Get current screen as context
    images = [self.perception.capture.capture_to_base64()]
    
    # 3. Process with audio context
    print("🧠 Querying AI with audio context...")
    code = await self.brain.process_evidence(images, transcript)
    
    if code and code.strip():
        print(f"✓ New solution received ({len(code)} chars)")
        
        # 4. Load new solution
        self.ghost_hand.load_solution(code)
        
        # 5. Resume
        self.ghost_hand.resume()
        print("▶ Hot-swap complete - start typing!\n")
    else:
        print("⚠ AI returned empty code")
        self.ghost_hand.resume()

# Update start method

def start(self):
    """Start PhantomKey."""
    
    # ... existing stealth code ...
    
    print("🚀 Starting PhantomKey...")
    print()
    
    # Start Ghost Hand (keyboard hook)
    self.ghost_hand.start()
    time.sleep(0.2)
    
    # Start Audio Sentry (if enabled) - NEW
    if self.audio_sentry:
        self.audio_sentry.start()
        time.sleep(0.2)
    
    # Setup and start control protocol
    self.control.setup()
    self.control.start()
    
    print("\n" + "="*50)
    print("✓ PhantomKey is now ACTIVE")
    print("="*50)
    print("Controls:")
    print("  Ctrl+Alt+[       → Capture screenshot (stack)")
    print("  Ctrl+Alt+]       → Deploy AI solution")
    print("  Mouse Click → Pause (manual typing)")
    print("  Ctrl+Shift+K → Kill switch")
    
    if self.audio_sentry:
        print("\nAudio Features:")
        print("  🔊 Loopback  → Auto-detect coding phrases")
        print("  🎙 Microphone → Whispered commands (instant)")
    
    print("="*50 + "\n")
    
    # ... rest of start() method ...

# Update main() function

def main():
    """Entry point."""
    import os
    import argparse
    from dotenv import load_dotenv
    
    # Parse command line arguments
    parser = argparse.ArgumentParser(description="PhantomKey v6.0")
    parser.add_argument(
        "--no-stealth",
        action="store_true",
        help="Disable stealth mode (keep console visible)"
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Debug mode (implies --no-stealth)"
    )
    parser.add_argument(
        "--no-audio",
        action="store_true",
        help="Disable audio sentry (vision-only mode)"
    )
    args = parser.parse_args()
    
    # ... existing config validation ...
    
    # Create and start PhantomKey
    phantom = PhantomKey(
        api_key=api_key,
        endpoint=endpoint,
        deployment_name=deployment,
        stealth_mode=not (args.no_stealth or args.debug),
        enable_audio=not args.no_audio  # NEW
    )
    phantom.start()
```

---

### 8.10 — Update `core/control_protocol.py`

Update to include audio context in deployment:

```python
# Update _on_deploy method

def _on_deploy(self):
    """
    Ctrl+Alt+] handler: Main deployment pipeline.
    """
    # ... existing code ...
    
    # 2. Get evidence
    images = self.perception.deploy_evidence()
    print(f"📸 Evidence gathered ({len(images)} image{'s' if len(images) != 1 else ''})")
    
    # 3. Get audio context (NEW)
    audio_ctx = ""
    if hasattr(self, 'audio_sentry') and self.audio_sentry:
        # Get last shadow command if available
        audio_ctx = self.audio_sentry.shadow_commander.get_last_command()
        if audio_ctx:
            print(f"🎙 Audio context: {audio_ctx}")
    
    # ... rest of method ...
```

---

### 8.11 — Debug Checkpoint: Phase 8

Create `tests/test_audio.py`:

```python
# tests/test_audio.py

import time
import numpy as np
from core.loopback_capture import LoopbackCapture
from core.microphone_capture import MicrophoneCapture
from core.transcriber import Transcriber
from core.density_filter import DensityFilter
from core.shadow_commander import ShadowCommander

def test_transcriber_basic():
    """Test Whisper transcriber initialization."""
    print("Testing Whisper transcriber...")
    
    transcriber = Transcriber()
    
    # Create test audio (1 second of silence)
    audio = np.zeros(16000, dtype=np.float32)
    
    # Should not crash
    text = transcriber.transcribe(audio)
    print(f"Transcribed silence: '{text}'")
    
    print("✓ Transcriber works")

def test_density_filter():
    """Test density filter scoring."""
    df = DensityFilter()
    
    # High-density phrase
    text1 = "Can you optimize this using a hash map?"
    score1 = df.calculate_score(text1)
    trigger1 = df.should_trigger(text1)
    print(f"Text: {text1}")
    print(f"  Score: {score1}, Trigger: {trigger1}")
    assert trigger1 == True, "Should trigger on high-density phrase"
    
    # Low-density phrase
    text2 = "How are you doing today?"
    score2 = df.calculate_score(text2)
    trigger2 = df.should_trigger(text2)
    print(f"Text: {text2}")
    print(f"  Score: {score2}, Trigger: {trigger2}")
    assert trigger2 == False, "Should not trigger on casual conversation"
    
    # Medium-density phrase
    text3 = "Can you fix the edge case?"
    score3 = df.calculate_score(text3)
    trigger3 = df.should_trigger(text3)
    print(f"Text: {text3}")
    print(f"  Score: {score3}, Trigger: {trigger3}")
    print(f"  Expected: {score3 >= df.threshold}")
    
    print("✓ Density filter works")

def test_shadow_commander():
    """Test shadow commander processing."""
    sc = ShadowCommander()
    
    # Non-empty text should trigger
    triggered, cmd = sc.process("use recursion instead")
    assert triggered == True
    assert cmd == "use recursion instead"
    
    # Empty text should not trigger
    triggered2, cmd2 = sc.process("")
    assert triggered2 == False
    assert cmd2 == ""
    
    # Check history
    history = sc.get_history()
    assert len(history) == 1
    assert history[0] == "use recursion instead"
    
    print("✓ Shadow commander works")

def test_loopback_manual():
    """
    MANUAL TEST: Loopback capture.
    
    Instructions:
    1. Play some audio (YouTube video, music, etc.)
    2. Run this test
    3. Should capture system audio
    """
    print("\n" + "="*50)
    print("MANUAL TEST: Loopback Capture")
    print("="*50)
    print("Play some audio now...")
    print("Capturing for 5 seconds...")
    print("="*50 + "\n")
    
    loopback = LoopbackCapture()
    loopback.start()
    
    time.sleep(5)
    
    # Get chunk
    chunk = loopback.get_chunk(timeout=1.0)
    
    loopback.stop()
    
    if chunk is not None:
        print(f"✓ Captured chunk: {chunk.shape}")
        print(f"  RMS level: {np.sqrt(np.mean(chunk**2)):.4f}")
    else:
        print("⚠ No audio captured (is audio playing?)")

def test_microphone_manual():
    """
    MANUAL TEST: Microphone capture.
    
    Instructions:
    1. Speak into your microphone
    2. Run this test
    3. Should capture your voice
    """
    print("\n" + "="*50)
    print("MANUAL TEST: Microphone Capture")
    print("="*50)
    print("Speak now...")
    print("Capturing for 5 seconds...")
    print("="*50 + "\n")
    
    mic = MicrophoneCapture()
    mic.start()
    
    time.sleep(5)
    
    # Get chunk
    chunk = mic.get_chunk(timeout=1.0)
    
    mic.stop()
    
    if chunk is not None:
        print(f"✓ Captured chunk: {chunk.shape}")
        print(f"  RMS level: {np.sqrt(np.mean(chunk**2)):.4f}")
    else:
        print("⚠ No audio captured (is mic working?)")

def test_transcription_manual():
    """
    MANUAL TEST: Full transcription pipeline.
    
    Instructions:
    1. Speak clearly: "Can you optimize this using a hash map?"
    2. Run this test
    3. Should transcribe and trigger density filter
    """
    print("\n" + "="*50)
    print("MANUAL TEST: Transcription Pipeline")
    print("="*50)
    print('Say: "Can you optimize this using a hash map?"')
    print("Starting in 3 seconds...")
    print("="*50 + "\n")
    
    time.sleep(3)
    
    mic = MicrophoneCapture()
    transcriber = Transcriber()
    df = DensityFilter()
    
    mic.start()
    
    print("🎙 Recording...")
    time.sleep(5)
    
    chunk = mic.get_chunk(timeout=1.0)
    mic.stop()
    
    if chunk is not None:
        print("📝 Transcribing...")
        text = transcriber.transcribe(chunk)
        
        print(f"Transcribed: '{text}'")
        
        analysis = df.analyze(text)
        print(f"Score: {analysis['score']}")
        print(f"Trigger: {analysis['should_trigger']}")
        print(f"Matched phrases: {analysis['matched_phrases']}")
    else:
        print("⚠ No audio captured")

if __name__ == "__main__":
    import sys
    
    # Run unit tests
    test_transcriber_basic()
    test_density_filter()
    test_shadow_commander()
    
    print("\n" + "="*50)
    print("All unit tests passed!")
    print("="*50)
    
    # Manual tests
    print("\nManual tests available:")
    print("  python test_audio.py loopback")
    print("  python test_audio.py mic")
    print("  python test_audio.py transcribe")
    print("="*50)
    
    if len(sys.argv) > 1:
        if sys.argv[1] == "loopback":
            test_loopback_manual()
        elif sys.argv[1] == "mic":
            test_microphone_manual()
        elif sys.argv[1] == "transcribe":
            test_transcription_manual()
```

**Run Tests:**

```bash
# Unit tests
python tests/test_audio.py

# Test loopback capture (play music first)
python tests/test_audio.py loopback

# Test microphone capture (speak)
python tests/test_audio.py mic

# Test full transcription pipeline
python tests/test_audio.py transcribe
```

**Validation Criteria:**

- [ ] Whisper model loads successfully
- [ ] Loopback captures system audio
- [ ] Microphone captures user input
- [ ] Transcription works (recognizes speech)
- [ ] Density filter scores correctly
- [ ] Shadow commander triggers on any mic input
- [ ] Hot-swap callback executes
- [ ] Audio threads are daemon (auto-cleanup)
- [ ] No blocking of main thread

**Usage Examples:**

```bash
# Full mode (vision + audio)
python main.py

# Vision-only (no audio)
python main.py --no-audio

# Debug mode (no stealth, no audio)
python main.py --debug --no-audio
```

---

## Final Integration Test

Create a comprehensive end-to-end test scenario:

```python
# tests/test_final_integration.py

"""
Final integration test for PhantomKey v6.0.

This test validates the complete system:
- Phases 1-4: Ghost Hand + Vision + AI
- Phase 5: Control Protocol (hotkeys + mouse)
- Phase 6: Full integration
- Phase 7: Security features
- Phase 8: Audio intelligence
"""

def test_full_system_manual():
    """
    COMPREHENSIVE MANUAL TEST
    
    Prerequisites:
    - All phases 1-8 completed
    - Azure OpenAI configured
    - Microphone available
    
    Test Scenario:
    1. Vision-Only Mode
       a. python main.py --no-audio
       b. Open code editor
       c. Write: "# TODO: binary search function"
       d. Ctrl+Alt+[ (capture)
       e. Ctrl+Alt+] (deploy)
       f. Type random keys → should become binary search code
    
    2. Audio Hot-Swap Mode
       a. python main.py (full mode)
       b. Continue typing from step 1
       c. Say aloud: "optimize using binary search tree instead"
       d. Should auto-pause, get new code, resume
       e. Continue typing → new code appears
    
    3. Shadow Commander Mode
       a. Mute Zoom/Teams (if in call)
       b. Whisper: "add error handling"
       c. Ctrl+Alt+]
       d. New code should include error handling
    
    4. Mouse Interrupt
       a. During typing, click anywhere
       b. Should pause immediately
       c. Type normally (no substitution)
       d. Ctrl+Alt+] to resume
    
    5. Kill Switch
       a. Ctrl+Shift+K
       b. Everything stops cleanly
       c. No hung processes
    
    Expected Results:
    - All features work seamlessly
    - No crashes or hangs
    - Smooth hot-swaps
    - Natural typing feel
    """
    pass

if __name__ == "__main__":
    test_full_system_manual()
```

---

## Performance Benchmarks

Expected latencies for each component:

|Component|Latency|Notes|
|---|---|---|
|**Keystroke Injection**|< 10ms|SendInput with KEYEVENTF_UNICODE|
|**Hook Callback**|< 5ms|WH_KEYBOARD_LL processing time|
|**Screen Capture**|20-50ms|MSS full screen capture|
|**Base64 Encoding**|10-30ms|Depends on image size|
|**AI API Call**|2-5s|Network + Azure OpenAI processing|
|**Code Sanitization**|< 5ms|Regex operations|
|**Buffer Load**|< 1ms|String operations|
|**Smart Eraser Diff**|< 5ms|String comparison algorithm|
|**Audio Transcription**|200-500ms|Whisper tiny.en model|
|**Density Filter**|< 1ms|Simple string matching|
|**Hotkey Detection**|< 5ms|RegisterHotKey callback|
|**Mouse Hook**|< 5ms|WH_MOUSE_LL callback|

**Total Pipeline (Ctrl+Alt+]):**

- **Without Audio**: ~3-6 seconds (mostly API call)
- **With Audio Hot-Swap**: +500ms (transcription overhead)

**Memory Usage:**

- **Base System**: ~150-200 MB (Python + libraries)
- **Whisper Model (tiny.en)**: +40 MB
- **Image Evidence Stack**: ~5-10 MB per screenshot (10 max = 100 MB)
- **Total**: ~300-400 MB typical

---

## Troubleshooting Guide

### Common Issues & Solutions

#### 1. Hotkeys Not Working

**Symptoms:**

- Ctrl+Alt+[, Ctrl+Alt+] don't trigger
- Console shows "Failed to register hotkey"

**Causes:**

- Hotkey already in use by another application
- Insufficient permissions
- Running inside a virtual machine

**Solutions:**

```python
# Change hotkey combinations in config.py
VK_C = 0x43  # Change to different key
VK_D = 0x44  # Change to different key

# Or use different modifiers
MOD_ALT | MOD_SHIFT  # Alt+Shift instead of just Alt
```

**Test:**

```bash
# Try with different hotkeys
python main.py --debug
# Press your new hotkey combinations
```

---

#### 2. Keyboard Hook Not Installing

**Symptoms:**

- Console shows "Failed to install hook. Error: 5"
- Ghost Hand doesn't start
- Typing not intercepted

**Causes:**

- Access denied (Error 5 = ERROR_ACCESS_DENIED)
- Running as non-administrator
- Antivirus blocking

**Solutions:**

```bash
# Run as administrator
# Right-click → Run as Administrator

# Or disable antivirus temporarily
# Add exception for your Python script
```

**Alternative:**

```python
# Check for specific error codes
if not self.hook_handle:
    error = ctypes.get_last_error()
    if error == 5:  # ERROR_ACCESS_DENIED
        print("Run as Administrator")
    elif error == 1428:  # ERROR_HOOK_NEEDS_HMOD
        print("Module handle issue")
```

---

#### 3. Azure OpenAI API Errors

**Symptoms:**

- "API call failed"
- "Deployment not found"
- "Rate limit exceeded"

**Causes:**

- Invalid credentials
- Wrong deployment name
- Quota exceeded

**Solutions:**

```python
# Verify .env configuration
AZURE_OPENAI_API_KEY=your_actual_key_here
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT=gpt-4o  # Exact deployment name

# Test API manually
from ai.api_client import AIClient

client = AIClient(
    api_key="your_key",
    endpoint="your_endpoint",
    deployment_name="your_deployment"
)

# Simple test
messages = [{"role": "user", "content": "Say hello"}]
response = client.generate_sync(messages)
print(response)
```

---

#### 4. Audio Not Capturing

**Symptoms:**

- "No loopback device available"
- "No microphone available"
- Audio chunks are silent (RMS ≈ 0)

**Causes:**

- No audio device detected
- Wrong device selected
- Permissions not granted

**Solutions:**

```python
# List available devices
import soundcard as sc

print("Speakers:")
for speaker in sc.all_speakers():
    print(f"  {speaker.name}")

print("\nMicrophones:")
for mic in sc.all_microphones():
    print(f"  {mic.name}")

# Specify device manually
loopback = sc.get_speaker('Your Speaker Name')
mic = sc.get_microphone('Your Mic Name')
```

**Windows-Specific:**

- Settings → Privacy → Microphone → Allow apps
- Settings → Sound → Advanced → App volume and device preferences

---

#### 5. Whisper Model Download Fails

**Symptoms:**

- "Failed to load Whisper model"
- Stuck at "Downloading model..."

**Causes:**

- Network issues
- Firewall blocking
- Insufficient disk space

**Solutions:**

```bash
# Pre-download model manually
pip install faster-whisper
python -c "from faster_whisper import WhisperModel; WhisperModel('tiny.en')"

# Use local model path
model = WhisperModel('path/to/local/model')
```

---

#### 6. IndentationError When Code is Typed

**Symptoms:**

- Code looks correct in console
- IndentationError when run in editor
- Mixed tabs and spaces

**Causes:**

- AI output uses 4 spaces
- Editor uses tabs
- Normalization failed

**Solutions:**

```python
# Verify tab normalization in ghost_hand.py
def load_solution(self, code: str):
    # This should be present:
    clean_code = code.replace("\t", "    ")  # Tab → 4 spaces
    
    # Debug: print before/after
    print(f"Before: {repr(code[:50])}")
    print(f"After: {repr(clean_code[:50])}")
```

**Editor Settings:**

```python
# VS Code: settings.json
{
    "editor.detectIndentation": false,
    "editor.insertSpaces": true,
    "editor.tabSize": 4
}
```

---

#### 7. Buffer Not Substituting

**Symptoms:**

- Ctrl+Alt+] completes successfully
- "Solution loaded into buffer"
- But typing produces normal characters

**Causes:**

- Ghost Hand paused but not resumed
- Hook not intercepting keystrokes
- Buffer actually empty

**Solutions:**

```python
# Add debug logging to ghost_hand.py
def _keyboard_callback(self, nCode, wParam, lParam):
    if nCode >= 0:
        print(f"Key intercepted: {kb_struct.vkCode}")
        print(f"Paused: {self.paused}")
        print(f"Buffer empty: {self.buffer.is_empty()}")
        print(f"Next char: {self.buffer.peek_char()}")
```

**Manual Resume:**

```python
# In Python console while PhantomKey running
phantom.ghost_hand.resume()
phantom.ghost_hand.paused = False
```

---

#### 8. Smart Eraser Backspacing Too Much

**Symptoms:**

- Too many backspaces sent
- Deletes correct code
- Buffer calculation wrong

**Causes:**

- Eraser state out of sync
- Tracking wrong position

**Solutions:**

```python
# Add logging to SmartEraser
def calculate_diff(self, new_code: str):
    print(f"Current code: {repr(self.current_code[:50])}")
    print(f"New code: {repr(new_code[:50])}")
    
    backspaces, new_text = self._do_calculation(new_code)
    
    print(f"Backspaces: {backspaces}")
    print(f"New text: {repr(new_text[:50])}")
    
    return (backspaces, new_text)
```

---

#### 9. Process Masking Not Working

**Symptoms:**

- Process still shows as "python.exe" in Task Manager
- Console title unchanged

**Causes:**

- Masking only affects current process
- Packaged executables work better
- Not supported in some environments

**Solutions:**

```bash
# Package with PyInstaller for better masking
pip install pyinstaller

pyinstaller --onefile --noconsole --name RuntimeBroker main.py

# Run the .exe instead of Python script
dist/RuntimeBroker.exe
```

---

#### 10. Kill Switch Not Working

**Symptoms:**

- Ctrl+Shift+K pressed but nothing happens
- Hotkey registered but callback not firing

**Causes:**

- Hotkey conflict
- Callback exception
- Thread deadlock

**Solutions:**

```python
# Add logging to kill callback
def _on_kill(self):
    print("💀 KILL SWITCH TRIGGERED")
    print(f"Cleanup object: {self.cleanup}")
    
    try:
        self.cleanup.execute()
    except Exception as e:
        print(f"Cleanup error: {e}")
        import traceback
        traceback.print_exc()
        
        # Force exit
        import os
        os._exit(1)
```

---

## Deployment Checklist

### Pre-Production

- [ ] **Testing**
    
    - [ ] All unit tests passing
    - [ ] Manual integration tests completed
    - [ ] Stress tested with rapid Ctrl+Alt+] presses
    - [ ] Long-running stability test (1+ hour)
    - [ ] Memory leak test passed
- [ ] **Configuration**
    
    - [ ] Azure OpenAI credentials validated
    - [ ] Hotkeys don't conflict with target applications
    - [ ] Audio devices detected correctly
    - [ ] .env file configured (not committed to git)
- [ ] **Security**
    
    - [ ] API keys in .env, not hardcoded
    - [ ] Process masking tested
    - [ ] Console hiding tested
    - [ ] Cleanup on exit verified
    - [ ] No debug logging in production
- [ ] **Performance**
    
    - [ ] AI response time < 5s
    - [ ] Keystroke latency < 10ms
    - [ ] Screen capture < 50ms
    - [ ] Memory usage < 500 MB
    - [ ] No memory leaks

---

### Production Build

**Option 1: Run from Source**

```bash
# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your credentials

# Run
python main.py
```

**Option 2: Package as Executable (Recommended)**

```bash
# Install PyInstaller
pip install pyinstaller

# Create standalone executable
pyinstaller \
  --onefile \
  --noconsole \
  --name RuntimeBroker \
  --add-data ".env:." \
  --hidden-import=soundcard \
  --hidden-import=faster_whisper \
  main.py

# Output: dist/RuntimeBroker.exe

# Run
dist/RuntimeBroker.exe
```

**Option 3: Advanced Packaging**

```python
# spec file: RuntimeBroker.spec

# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[('.env', '.')],
    hiddenimports=['soundcard', 'faster_whisper', 'openai'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='RuntimeBroker',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,  # No console window
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon='icon.ico'  # Optional custom icon
)

# Build with: pyinstaller RuntimeBroker.spec
```

---

### Distribution

**Create requirements.txt:**

```bash
pip freeze > requirements.txt
```

**Create .env.example:**

```env
# Azure OpenAI Configuration
AZURE_OPENAI_API_KEY=your_api_key_here
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT=your_gpt4o_deployment_name
```

**Create README.md:**

```markdown
# PhantomKey v6.0

AI-powered coding assistant with vision and audio intelligence.

## Quick Start

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
```

2. Configure Azure OpenAI:
    
    ```bash
    cp .env.example .env
    # Edit .env with your credentials
    ```
    
3. Run:
    
    ```bash
    python main.py
    ```
    

## Controls

- **Ctrl+Alt+[**: Capture screenshot
- **Ctrl+Alt+]**: Deploy AI solution
- **Mouse Click**: Pause (manual typing)
- **Ctrl+Shift+K**: Kill switch

## Modes

```bash
# Full mode (vision + audio)
python main.py

# Vision only
python main.py --no-audio

# Debug mode
python main.py --debug
```

## Requirements

- Windows 10/11
- Python 3.8+
- Microphone (for audio features)
- Azure OpenAI API access

````

---

## Advanced Configuration

### Custom Density Filter

```python
# config.py - Add custom phrases

CUSTOM_TIER_A = {
    "neural network": 5,
    "gradient descent": 5,
    "backpropagation": 5,
    # Add your domain-specific terms
}

CUSTOM_TIER_B = {
    "refactor": 3,
    "debug": 2,
    # Add your common commands
}

# In density_filter.py
class DensityFilter:
    TIER_A = {**TIER_A, **CUSTOM_TIER_A}
    TIER_B = {**TIER_B, **CUSTOM_TIER_B}
````

### Custom Hotkeys

```python
# config.py
VK_F1 = 0x70   # F1 key
VK_F2 = 0x71   # F2 key

# In control_protocol.py
self.hotkey_manager.register(
    HotkeyManager.HOTKEY_ADD_EVIDENCE,
    MOD_CONTROL,  # Ctrl+F1 instead of Ctrl+Alt+[
    VK_F1,
    self._on_add_evidence
)
```

### Custom AI Prompts

```python
# ai/prompt_engine.py

CUSTOM_SYSTEM_PROMPT = """
You are a {language} coding expert optimized for {use_case}.

CRITICAL RULES:
1. Output ONLY executable code
2. NO markdown, NO explanations
3. Match existing indentation style
4. Optimize for {optimization_goal}

Additional context: {context}
"""

class PromptBuilder:
    def __init__(self, language="Python", use_case="competitive programming"):
        self.language = language
        self.use_case = use_case
        self.system_prompt = CUSTOM_SYSTEM_PROMPT.format(
            language=language,
            use_case=use_case,
            optimization_goal="speed and clarity",
            context=""
        )
```

---

## Optimization Tips

### 1. Reduce AI Latency

```python
# Use streaming responses (Azure OpenAI SDK supports this)
from openai import AzureOpenAI

client = AzureOpenAI(...)

response = client.chat.completions.create(
    model=deployment_name,
    messages=messages,
    stream=True  # Enable streaming
)

# Process chunks as they arrive
code = ""
for chunk in response:
    if chunk.choices[0].delta.content:
        code += chunk.choices[0].delta.content
        # Can start loading buffer incrementally
```

### 2. Optimize Screen Capture

```python
# Capture specific region instead of full screen
from core.stealth_capture import ScreenCapture

capture = ScreenCapture()

# Only capture code editor region
x, y, w, h = 100, 100, 1200, 800  # Editor window bounds
img = capture.capture_region(x, y, w, h)

# Smaller image = faster upload
```

### 3. Audio Processing Optimization

```python
# Use GPU for Whisper (if available)
from faster_whisper import WhisperModel

model = WhisperModel(
    "tiny.en",
    device="cuda",  # Instead of "cpu"
    compute_type="float16"
)

# Or use smaller chunk duration
loopback = LoopbackCapture(chunk_duration=2.0)  # Instead of 3.0
```

### 4. Memory Management

```python
# Clear evidence stack periodically
class EvidenceStack:
    def auto_clear(self):
        if len(self.stack) >= self.max_size:
            # Keep only most recent 3
            self.stack = self.stack[-3:]

# In control_protocol.py
def _finish_deploy(self, code: str):
    # ... existing code ...
    
    # Clear evidence after successful deployment
    self.perception.evidence.clear()
```

---

## Logging & Monitoring

### Enable Detailed Logging

```python
# config.py
import logging

logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('phantomkey.log'),
        logging.StreamHandler()
    ]
)

# In each module
logger = logging.getLogger(__name__)

# Use instead of print
logger.info("Ghost Hand started")
logger.debug(f"Buffer size: {len(self.buffer)}")
logger.error(f"API call failed: {e}")
```

### Performance Monitoring

```python
# utils/profiler.py

import time
from functools import wraps

class PerformanceMonitor:
    def __init__(self):
        self.timings = {}
    
    def measure(self, name):
        def decorator(func):
            @wraps(func)
            def wrapper(*args, **kwargs):
                start = time.perf_counter()
                result = func(*args, **kwargs)
                elapsed = time.perf_counter() - start
                
                if name not in self.timings:
                    self.timings[name] = []
                self.timings[name].append(elapsed)
                
                return result
            return wrapper
        return decorator
    
    def report(self):
        for name, times in self.timings.items():
            avg = sum(times) / len(times)
            print(f"{name}: {avg*1000:.2f}ms avg ({len(times)} calls)")

# Usage
monitor = PerformanceMonitor()

@monitor.measure("screen_capture")
def capture_to_base64(self):
    # ... existing code ...

@monitor.measure("ai_call")
async def process_evidence(self, images, audio_ctx):
    # ... existing code ...

# Print report on exit
monitor.report()
```

---

## Final Notes

### What You've Built

After completing all phases, you have:

✅ **Pure Win32 Architecture** - Undetectable, no third-party hook libraries  
✅ **Elastic Substitution** - Natural typing feel, variable delays  
✅ **Smart Eraser** - Intelligent code corrections, minimal backspaces  
✅ **Vision Intelligence** - Screenshot analysis, multi-image context  
✅ **Audio Intelligence** - Hot-swap, shadow commands, density filtering  
✅ **Forensic Stealth** - Process masking, console hiding, memory clearing  
✅ **Robust Error Handling** - Graceful degradation, comprehensive cleanup

### Ethical Considerations

**This tool is designed for:**

- Personal coding practice
- Learning and education
- Accessibility assistance
- Development workflow automation

**NOT for:**

- Academic dishonesty
- Competitive programming competitions
- Job interviews or assessments
- Any context where external assistance is prohibited

**Use responsibly.**

---

## Support & Troubleshooting

**If something doesn't work:**

1. Check the Troubleshooting Guide above
2. Run with `--debug` flag for detailed logs
3. Test each phase independently using unit tests
4. Verify .env configuration
5. Check Windows permissions (run as Administrator)

**Common "gotchas":**

- Hotkeys already in use by other apps
- Antivirus blocking hooks
- Wrong Azure deployment name
- Microphone permissions not granted
- Editor using tabs instead of spaces

**Remember:** The MVP (Phases 1-6) is the core value. Audio (Phase 8) is an enhancement.

---

## Next Steps

1. **Complete Phase 5** (Control Protocol) - Get Ctrl+Alt+] working
2. **Complete Phase 6** (Integration) - Full MVP ready
3. **Test thoroughly** - Use manual test scenarios
4. **Optional:** Add Phase 7 (Stealth)
5. **Optional:** Add Phase 8 (Audio)
6. **Package** - Create standalone executable
7. **Iterate** - Customize for your workflow

Good luck with your implementation! 🚀