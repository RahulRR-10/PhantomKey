"""
PhantomKey Configuration
========================
Global constants and settings for the PhantomKey system.
"""

# =============================================================================
# TYPING TIMING CONFIGURATION
# =============================================================================
# These values control the human-like typing simulation
# Random delays between keystrokes create natural typing patterns

TYPING_DELAY_MIN = 0.05          # Minimum delay between keystrokes (seconds) - increased for reliability
TYPING_DELAY_MAX = 0.12          # Maximum delay between keystrokes (seconds) - increased for reliability

# Natural pause ranges (for punctuation, thinking, etc.)
PAUSE_DELAY_MIN = 0.2            # Minimum pause delay (seconds)
PAUSE_DELAY_MAX = 0.6            # Maximum pause delay (seconds)

# =============================================================================
# INPUT INJECTION SIGNATURE
# =============================================================================
# dwExtraInfo signature to identify our injected inputs
# This allows us to distinguish our synthetic inputs from real user inputs
EXTRA_INFO_FLAG = 0xDEADBEEF

# =============================================================================
# WINDOWS API CONSTANTS
# =============================================================================
# Input type constants
INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
INPUT_HARDWARE = 2

# Keyboard event flags
KEYEVENTF_EXTENDEDKEY = 0x0001   # Extended key (e.g., right Alt, Ctrl)
KEYEVENTF_KEYUP = 0x0002         # Key release event
KEYEVENTF_UNICODE = 0x0004       # Unicode character input
KEYEVENTF_SCANCODE = 0x0008      # Hardware scancode mode

# MapVirtualKey mapping types
MAPVK_VK_TO_VSC = 0              # Virtual key to scan code
MAPVK_VSC_TO_VK = 1              # Scan code to virtual key
MAPVK_VK_TO_CHAR = 2             # Virtual key to character
MAPVK_VSC_TO_VK_EX = 3           # Scan code to virtual key (extended)

# =============================================================================
# VIRTUAL KEY CODES
# =============================================================================
# Common virtual key codes for special keys
VK_BACK = 0x08                   # Backspace
VK_TAB = 0x09                    # Tab
VK_RETURN = 0x0D                 # Enter
VK_SHIFT = 0x10                  # Shift
VK_CONTROL = 0x11                # Ctrl
VK_MENU = 0x12                   # Alt
VK_ESCAPE = 0x1B                 # Escape
VK_SPACE = 0x20                  # Space
VK_LEFT = 0x25                   # Left Arrow
VK_UP = 0x26                     # Up Arrow
VK_RIGHT = 0x27                  # Right Arrow
VK_DOWN = 0x28                   # Down Arrow
VK_DELETE = 0x2E                 # Delete

# =============================================================================
# SCANCODE MAP
# =============================================================================
# Virtual key to hardware scancode mapping
# This is populated dynamically using MapVirtualKeyW, but we can define
# common scancodes here as fallback
SCANCODE_MAP = {
    VK_BACK: 0x0E,               # Backspace
    VK_TAB: 0x0F,                # Tab
    VK_RETURN: 0x1C,             # Enter
    VK_SHIFT: 0x2A,              # Left Shift
    VK_CONTROL: 0x1D,            # Left Ctrl
    VK_MENU: 0x38,               # Left Alt
    VK_ESCAPE: 0x01,             # Escape
    VK_SPACE: 0x39,              # Space
    VK_LEFT: 0x4B,               # Left Arrow (extended)
    VK_UP: 0x48,                 # Up Arrow (extended)
    VK_RIGHT: 0x4D,              # Right Arrow (extended)
    VK_DOWN: 0x50,               # Down Arrow (extended)
    VK_DELETE: 0x53,             # Delete (extended)
}

# Extended keys (require KEYEVENTF_EXTENDEDKEY flag)
EXTENDED_KEYS = {
    VK_LEFT, VK_UP, VK_RIGHT, VK_DOWN, VK_DELETE
}

# =============================================================================
# AUDIO CONFIGURATION
# =============================================================================
AUDIO_SAMPLE_RATE = 16000        # Sample rate for audio capture
AUDIO_CHUNK_DURATION = 3         # Duration of audio chunks in seconds

# =============================================================================
# AI CONFIGURATION
# =============================================================================
DEFAULT_AI_MODEL = "gpt-4o"      # Default OpenAI model
AI_REQUEST_TIMEOUT = 30          # API request timeout in seconds

# =============================================================================
# EVIDENCE STACK CONFIGURATION
# =============================================================================
MAX_EVIDENCE_STACK_SIZE = 10     # Maximum number of screenshots to store

# =============================================================================
# SESSION MEMORY CONFIGURATION
# =============================================================================
MAX_SESSION_TURNS = 20           # Maximum conversation turns to remember
