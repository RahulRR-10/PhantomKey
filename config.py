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
VK_END = 0x23                     # End key
VK_HOME = 0x24                    # Home key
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

# ============================================================
# Win32 Hotkey Constants (RegisterHotKey API)
# ============================================================
WM_HOTKEY = 0x0312
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_NOREPEAT = 0x4000              # Prevents repeat when held

# Virtual Key Codes for Hotkeys
VK_C = 0x43                        # 'C' key (legacy)
VK_D = 0x44                        # 'D' key (legacy)
VK_K = 0x4B                        # 'K' key
VK_OEM_4 = 0xDB                    # '[' key (for Ctrl+Alt+[ capture)
VK_OEM_6 = 0xDD                    # ']' key (for Ctrl+Alt+] deploy)

# ============================================================
# Win32 Mouse Hook Constants
# ============================================================
WH_MOUSE_LL = 14
WM_LBUTTONDOWN = 0x0201            # Left mouse button down
WM_RBUTTONDOWN = 0x0204            # Right mouse button down
WM_MBUTTONDOWN = 0x0207            # Middle mouse button down

# ============================================================
# Error Correction Pipeline Constants
# ============================================================

# Backslash key for Ctrl+Alt+\ hotkey
VK_OEM_5 = 0xDC                    # '\' key (for error correction)

# Additional keys for navigation
VK_DELETE = 0x2E                   # Delete key

# Error correction settings
ERROR_CORRECTION_COUNTDOWN = 3     # Seconds before extraction
ERROR_CORRECTION_PORT = 9222       # Chrome debugging port

# ============================================================
# Audio Processing Constants
# ============================================================

# Audio capture settings
AUDIO_SAMPLE_RATE = 16000          # Hz (Whisper optimized)
AUDIO_CHUNK_DURATION = 0.3         # Seconds per chunk (reduced for faster response)

# Audio processing settings
AUDIO_TRANSCRIPTION_INTERVAL = 0.2  # Seconds between transcriptions (0.2s for low latency)
AUDIO_GRACE_TIMER = 0.4            # Seconds after last word before cut-off execution
AUDIO_PAUSE_THRESHOLD = 1.0        # Seconds of silence before buffer reset
AUDIO_ENERGY_THRESHOLD = 0.01      # Minimum audio energy to consider

# Whisper model settings
AUDIO_WHISPER_MODEL = "medium.en"    # tiny.en = fastest, base.en = more accurate
AUDIO_WHISPER_BUFFER = 2.0         # Buffer duration in seconds (reduced for faster response)

# ============================================================
# GPU Acceleration Settings
# ============================================================
# These are loaded from environment variables with fallback defaults
# See .env.example for configuration options

import os

# Try to load .env file if python-dotenv is available
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass  # python-dotenv not installed, use system env vars only

def _get_device_setting(env_var: str, default: str = "auto") -> str:
    """Get device setting from environment variable."""
    return os.getenv(env_var, default).strip().lower() or default

# Global device setting (auto, cpu, cuda, cuda:0, cuda:1, etc.)
PHANTOMKEY_DEVICE = _get_device_setting("PHANTOMKEY_DEVICE", "auto")

# Component-specific overrides (empty = use global setting)
PHANTOMKEY_WHISPER_DEVICE = _get_device_setting("PHANTOMKEY_WHISPER_DEVICE", "")
PHANTOMKEY_CLASSIFIER_DEVICE = _get_device_setting("PHANTOMKEY_CLASSIFIER_DEVICE", "")

# Legacy settings (for backward compatibility) - will be overridden by gpu_utils
AUDIO_WHISPER_DEVICE = "cpu"       # Default, actual device resolved at runtime
AUDIO_WHISPER_COMPUTE = "int8"     # Default, actual compute type resolved at runtime
