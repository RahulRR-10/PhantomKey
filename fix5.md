Plaintext

# ROLE
You are a Senior Python Engineer specializing in Win32 API, Computer Vision, and HID Simulation.

# PROJECT STATE
We have a working keystroke injection tool ("PhantomKey") with the following active features:
1. **Smart Closure:** It detects Smart IDEs and uses `Down Arrow + Enter` instead of typing `}`.
2. **Indentation Flattening:** It strips leading spaces for non-Python languages.
3. **Pure Win32:** It uses `ctypes` exclusively (no `pynput`).

# THE NEW FEATURE: "SURGICAL EDITING" (The Visual Beacon)
We need to handle cases where the user places the cursor in the *middle* of existing code to fix a bug or insert a missing function.
The LLM cannot see the tiny blinking cursor. We must help it.

**The Solution:**
1. **Locate:** Use Windows API (`GetGUIThreadInfo`) to find the exact text caret coordinates.
2. **Highlight:** Draw a **Bright Red Bounding Box** around those coordinates on the screenshot.
3. **Navigate:** Teach the LLM to see this box and output Navigation Tokens (`[NAV:LEFT]`, `[NAV:BACKSPACE]`, etc.) to modify code relative to that position.

Please implement the following 4 files.

---

### FILE 1: `utils/cursor_locator.py` (New File)
Implement the Win32 logic to find the caret.
**CRITICAL REQUIREMENT:** You must call `SetProcessDpiAwareness(1)` from `shcore.dll`. Without this, the coordinates will be wrong on High-DPI screens (laptops), and the red box will be drawn in the wrong place.

```python
import ctypes
from ctypes import wintypes

class GUITHREADINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("hwndActive", wintypes.HWND),
        ("hwndFocus", wintypes.HWND),
        ("hwndCapture", wintypes.HWND),
        ("hwndMenuOwner", wintypes.HWND),
        ("hwndMoveSize", wintypes.HWND),
        ("hwndCaret", wintypes.HWND),
        ("rcCaret", wintypes.RECT)
    ]

def get_cursor_position():
    """
    Returns (x, y, w, h) of the text cursor in physical screen pixels.
    Includes DPI Awareness fix.
    """
    try:
        # Force system to give us physical pixels, not logical ones
        ctypes.windll.shcore.SetProcessDpiAwareness(1) 
    except:
        pass 

    gui_info = GUITHREADINFO()
    gui_info.cbSize = ctypes.sizeof(GUITHREADINFO)
    
    # Get info for the foreground window (where the user is typing)
    hwnd = ctypes.windll.user32.GetForegroundWindow()
    tid = ctypes.windll.user32.GetWindowThreadProcessId(hwnd, None)
    
    success = ctypes.windll.user32.GetGUIThreadInfo(tid, ctypes.byref(gui_info))
    
    if success and gui_info.hwndCaret:
        # Convert caret client coordinates to screen coordinates
        point = wintypes.POINT(gui_info.rcCaret.left, gui_info.rcCaret.top)
        ctypes.windll.user32.ClientToScreen(gui_info.hwndCaret, ctypes.byref(point))
        
        width = gui_info.rcCaret.right - gui_info.rcCaret.left
        height = gui_info.rcCaret.bottom - gui_info.rcCaret.top
        
        return (point.x, point.y, width, height)
    
    return None

FILE 2: core/stealth_capture.py (Update)

Modify capture_to_base64 to draw the Red Box.
Python

    def capture_to_base64(self) -> str:
        # 1. Capture Screen (Existing logic)
        sct_img = self.sct.grab(self.sct.monitors[1])
        img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
        
        # 2. THE VISUAL BEACON (New Logic)
        from utils.cursor_locator import get_cursor_position
        from PIL import ImageDraw
        
        cursor = get_cursor_position()
        if cursor:
            x, y, w, h = cursor
            draw = ImageDraw.Draw(img)
            # Draw a thick red box slightly larger than the cursor
            # This makes it impossible for the AI to miss
            draw.rectangle(
                [x - 5, y - 5, x + w + 5, y + h + 5],
                outline="#FF0000",
                width=5
            )

        # 3. Convert to Base64 (Existing logic)
        buffered = BytesIO()
        img.save(buffered, format="PNG")
        return base64.b64encode(buffered.getvalue()).decode("utf-8")

FILE 3: core/ghost_hand.py (Update)

Update load_solution and _keyboard_callback. CRITICAL: You must preserve the existing \x1D (Smart Closure) logic. Add the new Navigation logic alongside it.
Python

    def load_solution(self, code: str) -> None:
        """
        Loads solution with:
        1. Indentation Flattening (Previously implemented)
        2. Smart Closure Fixing (Previously implemented)
        3. Navigation Token Parsing (NEW)
        """
        # ... (Preserve your existing Indentation/Sanitizer calls here) ...
        
        # --- NEW: Replace Nav Tokens with Internal Markers ---
        # We use ASCII Control Characters for speed
        code = code.replace("[NAV:UP]", "\x11")    # DC1
        code = code.replace("[NAV:DOWN]", "\x12")  # DC2
        code = code.replace("[NAV:LEFT]", "\x13")  # DC3
        code = code.replace("[NAV:RIGHT]", "\x14") # DC4
        code = code.replace("[NAV:BS]", "\x08")    # Backspace
        code = code.replace("[NAV:ENTER]", "\n")
        
        # --- EXISTING: Smart Closure Marker ---
        # (Assuming you are using the Global Regex replace from previous step)
        # code = code.replace("}", "\x1D") 
        
        self.buffer.load(code)

    def _keyboard_callback(self, nCode, wParam, lParam):
        # ... (Standard hooks checks: dwExtraInfo, paused) ...

        next_char = self.buffer.pop_char()
        
        if next_char:
            from utils.input_injector import send_virtual_key, send_unicode_char
            from config import VK_UP, VK_DOWN, VK_LEFT, VK_RIGHT, VK_BACK, VK_RETURN
            
            # === NAVIGATION LOGIC (NEW) ===
            if next_char == '\x11': 
                send_virtual_key(VK_UP); return 1
            if next_char == '\x12': 
                send_virtual_key(VK_DOWN); return 1
            if next_char == '\x13': 
                send_virtual_key(VK_LEFT); return 1
            if next_char == '\x14': 
                send_virtual_key(VK_RIGHT); return 1
            if next_char == '\x08': 
                send_virtual_key(VK_BACK); return 1
                
            # === SMART CLOSURE LOGIC (EXISTING) ===
            if next_char == '\x1D':
                # Down + Enter strategy
                send_virtual_key(VK_DOWN)
                time.sleep(0.02)
                send_virtual_key(VK_RETURN)
                return 1

            # === STANDARD TYPING ===
            send_unicode_char(next_char)
            return 1
            
        # ... (Vacuum logic) ...

FILE 4: ai/prompt_engine.py (Update)

Teach the AI about the Red Box.
Python

SYSTEM_PROMPT += """
### SURGICAL EDITING PROTOCOL:
The **RED BOX** in the image indicates your current cursor position.
You are physically located there.

**Navigation Rules:**
1. **Fixing Preceding Code:** If code immediately to the LEFT of the red box is incorrect (e.g., typos, wrong syntax):
   - Output `[NAV:BACKSPACE]` to delete it.
   - Do NOT try to select it with mouse. Just backspace and retype.
2. **Skipping Correct Code:** If code to the RIGHT of the red box is correct (e.g., closing braces, existing logic):
   - Output `[NAV:RIGHT]` or `[NAV:DOWN]` to move past it without overwriting.
3. **Insertion:** If you are in the middle of a block, simply output the missing code.

**Navigation Tokens:**
- `[NAV:UP]`, `[NAV:DOWN]`, `[NAV:LEFT]`, `[NAV:RIGHT]`
- `[NAV:BS]` (Backspace)
"""

class Solution {
  public:
    int shortestPath(vector<vector<int>> &grid, pair<int, int> source,
                     pair<int, int> destination) {
        // code here
        int shortestPath(vector<vector<int>> &grid, pair<int, int> source, pair<int, int> destination) {
            int n = grid.size();
            int m = grid[0].size();
            if (grid[source.first][source.second] == 0 || grid[destination.first][destination.second] == 0) {
                return -1;

            }
            vector<vector<int

see now we have an issue- for this code- the   int shortestPath(vector<vector<int>> &grid, pair<int, int> source, pair<int, int> destination) { has come twice, i had placed my cursor, below //code here initially but still the llm started the solution buffer with this line- it should have started with the int n directly upon checking this, otherwise the whole code becomes wrong- this isn't done, pls ensure the llm has spatial awareness of my cursor and makesthe solution buffer have code starting only from there, this is just an example i've given you, fix the logic and make it work for all scenarios like this 
