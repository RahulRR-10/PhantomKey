# ============================================================
# PhantomKey v6.0 - Ghost Hand Motor Control Module
# ============================================================
# Implements keystroke interception and substitution using
# Windows Low-Level Keyboard Hook (WH_KEYBOARD_LL).
#
# Architecture:
# 1. Installs system-wide keyboard hook via SetWindowsHookExW
# 2. Intercepts all keystrokes in callback before they reach apps
# 3. Suppresses original keystrokes by returning 1
# 4. Injects substituted characters from solution buffer
# 5. Runs Windows message loop to keep hook active
# ============================================================

import ctypes
from ctypes import wintypes
import threading
import time
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import (
    WH_KEYBOARD_LL,
    WM_KEYDOWN,
    WM_KEYUP,
    WM_SYSKEYDOWN,
    WM_SYSKEYUP,
    WM_QUIT,
    VK_CONTROL,
    VK_SHIFT,
    VK_MENU,
    VK_RETURN,
    VK_TAB,
    VK_DOWN,
    VK_UP,
    VK_LEFT,
    VK_RIGHT,
    VK_BACK,
    VK_HOME,
    VK_END,
    EXTRA_INFO_FLAG,
)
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

# GetCurrentThreadId: Gets current thread ID
GetCurrentThreadId = kernel32.GetCurrentThreadId
GetCurrentThreadId.argtypes = []
GetCurrentThreadId.restype = wintypes.DWORD

# Message loop functions
GetMessageW = user32.GetMessageW
TranslateMessage = user32.TranslateMessage
DispatchMessageW = user32.DispatchMessageW
PostThreadMessageW = user32.PostThreadMessageW


# ============================================================
# SolutionBuffer Class
# ============================================================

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


# ============================================================
# VacuumState Class
# ============================================================

class VacuumState:
    """
    Vacuum mode: When buffer is empty, absorb (suppress) all keystrokes.
    This prevents user's random typing from appearing while AI is thinking.
    
    Auto-release: If buffer is empty for 2 seconds, automatically disable
    suppression to prevent hanging.
    """
    
    # Seconds to suppress keystrokes when buffer is empty before auto-releasing
    EMPTY_BUFFER_TIMEOUT = 2.0

    def __init__(self):
        self.active = True         # Vacuum is active when no solution loaded
        self._empty_start_time = None  # Timestamp when buffer first became empty

    def should_absorb(self, buffer: SolutionBuffer) -> bool:
        """
        Determine if keystroke should be absorbed (suppressed).
        Returns True if buffer is empty (AI thinking state).
        
        Auto-releases suppression after EMPTY_BUFFER_TIMEOUT seconds
        with an empty buffer to prevent hanging.
        """
        if buffer.is_empty():
            current_time = time.time()
            
            # Start the timer if this is the first empty check
            if self._empty_start_time is None:
                self._empty_start_time = current_time
            
            # Auto-release: If buffer has been empty for too long,
            # stop suppressing to prevent the UI from hanging
            elapsed = current_time - self._empty_start_time
            if elapsed >= self.EMPTY_BUFFER_TIMEOUT:
                return False  # Don't absorb - let keys through
            
            return True  # Still absorbing
        else:
            # Buffer has content - reset timer
            self._empty_start_time = None
            return False

    def absorb_keystroke(self) -> int:
        """
        Absorb the keystroke by returning 1 (suppresses the key).
        The hook callback returns 1 instead of calling CallNextHookEx.
        """
        return 1  # Suppress the keystroke
    
    def reset_empty_timer(self) -> None:
        """Reset the empty buffer timer."""
        self._empty_start_time = None
        self._empty_press_count = 0


# ============================================================
# SmartEraser Class
# ============================================================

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


# ============================================================
# GhostHand Main Controller
# ============================================================

class GhostHand:
    """
    Main controller for keystroke interception and substitution.

    Uses Windows Low-Level Keyboard Hook (WH_KEYBOARD_LL) to:
    1. Intercept all keystrokes before they reach applications
    2. Suppress original keystrokes (return 1 from callback)
    3. Inject substituted characters from solution buffer

    The hook runs in a dedicated thread with its own message loop.
    
    Priority Hotkeys:
    - Supports registering high-priority hotkey callbacks that are detected
      at the low-level keyboard hook level, ensuring they're never missed
      even during heavy processing (e.g., audio classification).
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
        
        # Priority hotkeys - detected at hook level for guaranteed delivery
        # Format: {(modifiers_tuple, vk_code): callback}
        # modifiers_tuple = (ctrl: bool, alt: bool, shift: bool)
        self._priority_hotkeys = {}
        self._priority_hotkey_lock = threading.Lock()
    
    def register_priority_hotkey(self, ctrl: bool, alt: bool, shift: bool, 
                                  vk_code: int, callback) -> None:
        """
        Register a priority hotkey that's detected at the low-level hook.
        
        These hotkeys are guaranteed to be detected even during heavy processing
        because they're checked at the keyboard hook level before any other processing.
        
        Args:
            ctrl: Require Ctrl modifier
            alt: Require Alt modifier  
            shift: Require Shift modifier
            vk_code: Virtual key code (e.g., VK_OEM_4 for '[')
            callback: Function to call when hotkey is pressed (runs in separate thread)
        """
        with self._priority_hotkey_lock:
            key = ((ctrl, alt, shift), vk_code)
            self._priority_hotkeys[key] = callback
    
    def unregister_priority_hotkey(self, ctrl: bool, alt: bool, shift: bool, 
                                    vk_code: int) -> None:
        """Unregister a priority hotkey."""
        with self._priority_hotkey_lock:
            key = ((ctrl, alt, shift), vk_code)
            if key in self._priority_hotkeys:
                del self._priority_hotkeys[key]
    
    def _check_priority_hotkeys(self, vk_code: int) -> bool:
        """
        Check if the current key press matches a priority hotkey.
        
        Args:
            vk_code: The virtual key code being pressed
            
        Returns:
            True if a priority hotkey was triggered (suppress the key)
        """
        # Get current modifier state using GetAsyncKeyState
        GetAsyncKeyState = ctypes.windll.user32.GetAsyncKeyState
        
        ctrl_pressed = GetAsyncKeyState(VK_CONTROL) & 0x8000 != 0
        alt_pressed = GetAsyncKeyState(VK_MENU) & 0x8000 != 0
        shift_pressed = GetAsyncKeyState(VK_SHIFT) & 0x8000 != 0
        
        key = ((ctrl_pressed, alt_pressed, shift_pressed), vk_code)
        
        with self._priority_hotkey_lock:
            callback = self._priority_hotkeys.get(key)
            if callback:
                # Run callback in separate thread to not block the hook
                threading.Thread(target=callback, daemon=True).start()
                return True
        
        return False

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

        # Get virtual key code early for priority hotkey check
        vk_code = kb_struct.vkCode

        # ============================================================
        # PRIORITY HOTKEYS: Check FIRST before any other processing
        # ============================================================
        # These are high-priority shortcuts (like screenshot Ctrl+Alt+[)
        # that must be detected even during heavy audio processing.
        # Check this BEFORE the pause check so hotkeys work even when paused.
        if self._check_priority_hotkeys(vk_code):
            # Priority hotkey was triggered - suppress the key and let callback handle it
            return 1

        # ============================================================
        # Check if paused - pass through all keystrokes
        # ============================================================
        with self.state_lock:
            if self.paused:
                return CallNextHookEx(self.hook_handle, nCode, wParam, lParam)

        # ============================================================
        # Check for modifier keys - pass through (Alt, Ctrl, Shift)
        # ============================================================
        # VK_CONTROL=0x11, VK_SHIFT=0x10, VK_MENU=0x12 (Alt)
        # Also include left/right variants: 0xA0-0xA5
        if vk_code in (VK_CONTROL, VK_SHIFT, VK_MENU,
                       0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5):
            return CallNextHookEx(self.hook_handle, nCode, wParam, lParam)

        # ============================================================
        # Vacuum State: Buffer empty → check if should absorb or pass through
        # ============================================================
        if self.buffer.is_empty():
            if self.vacuum.should_absorb(self.buffer):
                return self.vacuum.absorb_keystroke()  # Returns 1 (suppress)
            else:
                # Vacuum has released (after 3 empty presses) - let keystroke through
                return CallNextHookEx(self.hook_handle, nCode, wParam, lParam)

        # ============================================================
        # Elastic Substitution: Pop char from buffer and inject
        # ============================================================
        next_char = self.buffer.pop_char()

        if next_char is not None:
            # ============================================================
            # NAVIGATION LOGIC (NEW - Surgical Editing Feature)
            # ============================================================
            # These control characters are inserted by load_solution when
            # parsing [NAV:*] tokens from the AI output
            if next_char == '\x11':  # DC1 - Up Arrow
                send_virtual_key(VK_UP)
                return 1
            if next_char == '\x12':  # DC2 - Down Arrow (from [NAV:DOWN])
                send_virtual_key(VK_DOWN)
                return 1
            if next_char == '\x13':  # DC3 - Left Arrow
                send_virtual_key(VK_LEFT)
                return 1
            if next_char == '\x14':  # DC4 - Right Arrow
                send_virtual_key(VK_RIGHT)
                return 1
            if next_char == '\x08':  # Backspace (from [NAV:BS])
                send_virtual_key(VK_BACK)
                return 1
            
            # ============================================================
            # LINE NAVIGATION LOGIC (Hoisting Protocol Support)
            # ============================================================
            # These enable the AI to navigate to start/end of line
            # Critical for the "Insert Line Above" macro: [NAV:HOME][NAV:ENTER][NAV:UP]
            if next_char == '\x02':  # STX - Home (start of line)
                send_virtual_key(VK_HOME)
                return 1
            if next_char == '\x03':  # ETX - End (end of line)
                send_virtual_key(VK_END)
                return 1
            
            # ============================================================
            # ACTION: STEP_OVER (Exit & Append Protocol)
            # ============================================================
            # \x1E (Record Separator) = [ACTION:STEP_OVER]
            # Used to exit current function block before defining helpers
            # Sends DOWN to skip closing brace, then ENTER for clean gap
            if next_char == '\x1E':
                send_virtual_key(VK_DOWN)
                time.sleep(0.05)
                send_virtual_key(VK_RETURN)  # Create clean gap for new function
                return 1
            
            # ============================================================
            # SMART CLOSURE LOGIC (EXISTING - Preserved)
            # ============================================================
            # \x1D (Group Separator) signals: We hit a marker that replaced a '}'
            # ACTION: Press Down Arrow ONLY (decoupled from Enter for granular control)
            # This allows proper handling of "};", inline arrays, etc.
            if next_char == '\x1D':
                # Press DOWN to skip the auto-generated brace
                # NOTE: Enter is now handled separately via \n in the buffer
                send_virtual_key(VK_DOWN)
                time.sleep(0.02)
                
                # Suppress original keystroke
                return 1
            
            # Handle special characters
            if next_char == '\n':
                # Send Enter key for newlines
                send_virtual_key(VK_RETURN)
            elif next_char == '\t':
                # Send Tab key for tabs (shouldn't happen after normalization)
                send_virtual_key(VK_TAB)
            elif next_char == '\r':
                # Skip carriage returns
                pass
            else:
                # Inject the substituted character
                send_unicode_char(next_char)

            # Update smart eraser tracking
            self.eraser.update(next_char)

            # Suppress original keystroke by returning 1
            return 1

        # Buffer exhausted during this call
        # Check if vacuum wants to absorb, or if we should let keys through
        if self.vacuum.should_absorb(self.buffer):
            return self.vacuum.absorb_keystroke()
        else:
            # Vacuum has released (after 3 empty presses) - let keystroke through
            return CallNextHookEx(self.hook_handle, nCode, wParam, lParam)

    def _hook_thread_func(self):
        """
        Thread function that installs hook and runs message loop.

        CRITICAL: The hook callback is only called when this thread
        is pumping messages. Without the message loop, the hook
        won't receive any callbacks.
        """
        # Get current thread ID for posting quit message later
        self.hook_thread_id = GetCurrentThreadId()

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
        # Note: Do NOT reset self.paused here - allow starting in paused state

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
        # Reset the empty buffer timer to give fresh chance for suppression
        self.vacuum.reset_empty_timer()

    def is_paused(self) -> bool:
        """Check if currently paused."""
        with self.state_lock:
            return self.paused

    def load_solution(self, code: str) -> None:
        """
        Loads solution with Context-Aware Line Processing.
        
        NEW APPROACH (Line-by-Line Strategy):
        - Preserves inline arrays/lambdas (lines with both { and })
        - Handles block closures with smart navigation
        - Handles class endings (};) correctly
        
        MARKER SYSTEM:
        - \x1D = VK_DOWN only (step over auto-brace)
        - \n = VK_RETURN (newline)
        These are decoupled for granular control.
        
        STAIRCASE FIX:
        - For non-Python languages, we FLATTEN all leading whitespace
        - The IDE handles indentation naturally after { and newlines
        
        Args:
            code: Raw code from LLM (may contain [CONFIG:SMART_IDE] or [CONFIG:DUMB_IDE] tag)
        """
        import re
        
        # 1. Detect Language from Markdown fence (e.g., ```cpp, ```python)
        is_python = False
        lang_match = re.search(r'```(\w+)', code)
        if lang_match:
            lang = lang_match.group(1).lower()
            if lang in ['python', 'py']:
                is_python = True
        
        # 2. Clean up Markdown code fences
        clean_code = code.replace("```cpp", "").replace("```python", "").replace("```java", "")
        clean_code = clean_code.replace("```javascript", "").replace("```c", "").replace("```", "").strip()
        
        # 3. Detect Smart Mode from AI config tag
        is_smart_mode = False
        if "[CONFIG:SMART_IDE]" in clean_code:
            is_smart_mode = True
            clean_code = clean_code.replace("[CONFIG:SMART_IDE]", "")
            clean_code = clean_code.strip()  # Safe to strip in SMART mode
        elif "[CONFIG:DUMB_IDE]" in clean_code:
            clean_code = clean_code.replace("[CONFIG:DUMB_IDE]", "")
            # DON'T strip in DUMB mode - preserve all whitespace!
            clean_code = clean_code.lstrip('\n').rstrip('\n')  # Only remove leading/trailing newlines
        
        # 4. Normalize Tabs -> 4 Spaces (before flattening)
        clean_code = clean_code.replace("\t", "    ")
        
        # 5. AGGRESSIVE FLATTENING (Fixes the Staircase Bug)
        # For non-Python languages IN SMART MODE, strip ALL leading whitespace from every line
        # The IDE will handle indentation hierarchy naturally after { and newlines
        # Python MUST keep its indentation (it's semantic)
        # DUMB mode MUST keep indentation (no auto-indent available)
        if not is_python and is_smart_mode:
            # (?m) = Multiline mode (^ matches start of each line)
            # ^\s+ = One or more whitespace chars at start of line
            clean_code = re.sub(r'(?m)^\s+', '', clean_code)
        
        # 6. CONTEXT-AWARE LINE-BY-LINE PROCESSING
        # This replaces the global brace replacement to handle inline arrays correctly
        final_lines = []
        source_lines = clean_code.split('\n')
        
        for line in source_lines:
            stripped = line.strip()
            
            # Skip completely empty lines (whitespace only) - they cause staircase issues
            if not stripped:
                continue
            
            # CASE A: Inline Definition (Array/Lambda) -> Keep Intact
            # True inline: opening and closing on same line, for arrays/initializers
            # e.g., "int arr[] = {1, 2, 3};" or "vector<int> v = {10, 20};"
            # NOT "} else if {" - that's a closing brace + new opening
            if '{' in stripped and '}' in stripped:
                # Check if it's TRULY inline (e.g., array initialization)
                # vs. closing brace followed by else/else if
                if not stripped.startswith('}'):
                    # It's a true inline definition
                    final_lines.append(line)
                    continue
                # If it starts with }, fall through to handle the closing brace
            
            if is_smart_mode:
                # CASE B: Class/Struct Closer ("};")
                # Logic: Down Arrow (skip '}') -> Type ';' -> (newline handled by next line)
                if stripped == "};":
                    final_lines.append("\x1D;")
                    continue
                
                # CASE C: Standard Block Closer ("}")
                # Logic: Down Arrow (skip '}') -> (newline handled by next line)
                # This handles ANY line that only contains a closing brace (even with weird whitespace)
                if stripped == "}":
                    final_lines.append("\x1D")
                    continue
                
                # CASE D: Line STARTS with closing brace then has more code
                # e.g., "} else if (...) {" or "} else {"
                # Replace the leading } with [NAV:DOWN], keep the rest
                if stripped.startswith('}'):
                    # Replace the } at the start with navigation marker
                    rest_of_line = stripped[1:].lstrip()  # Remove } and any spaces after
                    final_lines.append(f"\x1D\n{rest_of_line}")
                    continue
                
                # CASE E: Line with code that ENDS with a closing brace
                # e.g., "return false;}" (shouldn't happen but be safe)
                # Keep the code but replace the } at the end
                if stripped.endswith('}') and len(stripped) > 1 and not '{' in stripped:
                    # Replace the trailing } with navigation
                    final_lines.append(line.rstrip('}') + '\x1D')
                    continue
            
            # CASE F: Normal Line -> Keep as-is
            final_lines.append(line)
        
        # Reassemble with newlines
        processed_code = "\n".join(final_lines)
        
        # 6.5 NAVIGATION TOKEN PARSING (NEW - Surgical Editing Feature)
        # Replace human-readable nav tokens with internal ASCII control chars
        # These are processed in _keyboard_callback for cursor movement
        processed_code = processed_code.replace("[NAV:UP]", "\x11")    # DC1 - Up Arrow
        processed_code = processed_code.replace("[NAV:DOWN]", "\x12")  # DC2 - Down Arrow
        processed_code = processed_code.replace("[NAV:LEFT]", "\x13")  # DC3 - Left Arrow
        processed_code = processed_code.replace("[NAV:RIGHT]", "\x14") # DC4 - Right Arrow
        processed_code = processed_code.replace("[NAV:BS]", "\x08")    # Backspace
        processed_code = processed_code.replace("[NAV:ENTER]", "\n")   # Enter (maps to existing \n handling)
        
        # 6.6 LINE NAVIGATION TOKEN PARSING (Hoisting Protocol Support)
        # These enable the "Insert Line Above" macro for defining helpers outside functions
        processed_code = processed_code.replace("[NAV:HOME]", "\x02")  # STX - Home (start of line)
        processed_code = processed_code.replace("[NAV:END]", "\x03")   # ETX - End (end of line)
        
        # 6.7 ACTION TOKEN PARSING (Exit & Append Protocol)
        # [ACTION:STEP_OVER] = Exit current function block (DOWN + ENTER for clean gap)
        processed_code = processed_code.replace("[ACTION:STEP_OVER]", "\x1E")  # RS - Record Separator
        
        # 7. Smart Eraser Calculation
        # Calculate how many backspaces needed to align old vs new
        backspaces, new_suffix = self.eraser.calculate_diff(processed_code)
        
        # 8. Perform the Deletion (Automatic)
        # We do this immediately so the user starts with a clean slate
        if backspaces > 0:
            send_backspace(backspaces)
        
        # 9. Load ONLY the new untyped suffix into the buffer
        # The user will type this part manually (Elastic Substitution)
        self.buffer.load(new_suffix)
        
        # 9.5. Reset vacuum empty timer since we have fresh content
        self.vacuum.reset_empty_timer()
        
        # 10. Sync the Eraser's internal state to the common prefix
        # This ensures the eraser knows where we are starting from
        # for any subsequent load_solution calls (hot-swap scenarios)
        common_prefix_len = len(processed_code) - len(new_suffix)
        self.eraser.current_code = processed_code[:common_prefix_len]

