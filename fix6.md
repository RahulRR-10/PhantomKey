# ROLE
You are a Senior Python Automation Engineer.

# THE BUG (REGRESSION)
The previous "Global Replacement" of `}` with `Down+Enter` was too aggressive.
It breaks inline array definitions.
**Bad Output:**
int dx[] = {-1, 0, 1
; // The '}' was replaced by a newline navigation!

# THE FIX: CONTEXT-AWARE LINE PROCESSING
We need to update `core/ghost_hand.py` to process the code **Line-by-Line** instead of globally.

**New Logic Rules:**
1. **Inline Protection:** If a line contains **both** `{` and `}` (e.g., `int arr[] = {1, 2};`), treat it as SAFE. Type it literally. Do not replace braces. (This fixes the array bug).
2. **Block Closer:** If a line contains **only** `}` (ignoring whitespace), it is a block closer. Replace `}` with the Navigation Marker.
3. **Semicolon Handling:** If a line is `};` (Class ending), we need to Step Over the brace (`Down`), type the semicolon `;`, and *then* hit Enter.

**Technical Change:**
We will decouple the "Down" action from the "Enter" action in our internal markers to give us granular control.
- Let `\x1D` = **VK_DOWN only**.
- We will manually append `\n` (VK_RETURN) where needed.

Please rewrite `core/ghost_hand.py` to implement this logic.

---

### IMPLEMENTATION: `core/ghost_hand.py`

```python
    def load_solution(self, code: str) -> None:
        """
        Loads solution with Context-Aware Logic.
        - Preserves inline arrays.
        - Handles block closures with smart navigation.
        - Handles class endings (};) correctly.
        """
        # 1. Cleanup
        clean_code = code.replace("```cpp", "").replace("```python", "").replace("```", "").strip()
        
        # 2. Detect Smart Mode
        is_smart_mode = "[CONFIG:SMART_IDE]" in clean_code
        if is_smart_mode:
            clean_code = clean_code.replace("[CONFIG:SMART_IDE]", "")
        elif "[CONFIG:DUMB_IDE]" in clean_code:
            clean_code = clean_code.replace("[CONFIG:DUMB_IDE]", "")

        # 3. Indentation Normalization
        clean_code = clean_code.replace("\t", "    ")

        # 4. LINE-BY-LINE PROCESSING
        final_lines = []
        source_lines = clean_code.split('\n')

        for line in source_lines:
            stripped = line.strip()
            
            # CASE A: Inline Definition (Array/Lambda) -> Keep Intact
            # If it opens and closes on the same line, assume it's safe to type through.
            if '{' in line and '}' in line:
                final_lines.append(line)
                continue

            if is_smart_mode:
                # CASE B: Class/Struct Closer ("};")
                if stripped == "};":
                    # Logic: Down Arrow (Skip '}') -> Type ';' -> Newline
                    # We use \x1D for VK_DOWN
                    final_lines.append("\x1D;") 
                    continue

                # CASE C: Standard Block Closer ("}")
                if stripped == "}":
                    # Logic: Down Arrow (Skip '}') -> Newline
                    final_lines.append("\x1D")
                    continue

            # CASE D: Normal Line
            final_lines.append(line)

        # Reassemble
        self.buffer.load("\n".join(final_lines))

    def _keyboard_callback(self, nCode, wParam, lParam):
        # ... (standard hook checks) ...

        next_char = self.buffer.pop_char()
        
        if next_char:
            from utils.input_injector import send_virtual_key, send_unicode_char, VK_DOWN, VK_RETURN
            import time

            # === SMART NAVIGATION ===
            if next_char == '\x1D':
                # Just press DOWN (Step Over)
                # We decoupled Enter so we can handle "};" logic correctly
                send_virtual_key(VK_DOWN)
                time.sleep(0.02)
                return 1 # Suppress original key

            # === STANDARD TYPING ===
            if next_char == '\n':
                send_virtual_key(VK_RETURN)
            else:
                send_unicode_char(next_char)
            
            return 1
            
        # ... (vacuum logic) ...


        # FINAL NOTE ON LOGIC
The critical improvement here is the separation of "Data" vs "Blocks".
- Data (Arrays): `int x[] = {1, 2};` -> The braces are content. Type them.
- Blocks (Functions): `}` -> The brace is structure. Navigate past it.
This script is the decision engine that distinguishes between the two.