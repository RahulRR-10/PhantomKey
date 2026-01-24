# ============================================================
# PhantomKey v6.0 - Configuration Constants
# ============================================================
# Win32 API Constants for Low-Level Keyboard Hook
# 100% Native Win32 APIs - No third-party hook libraries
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

# Window message for quitting message loop
WM_QUIT = 0x0012

# dwExtraInfo signature to identify our injected keystrokes
EXTRA_INFO_FLAG = 0xDEADBEEF

# Typing delay range (seconds) for natural appearance
TYPING_DELAY_MIN = 0.03
TYPING_DELAY_MAX = 0.08
PAUSE_DELAY_MIN = 0.2
PAUSE_DELAY_MAX = 0.6
