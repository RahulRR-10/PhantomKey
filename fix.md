Plaintext

# ROLE
You are a Senior Python Engineer specializing in Win32 API and Human Interface Device (HID) emulation.

# PROJECT CONTEXT
We are building "PhantomKey," a keystroke injection tool. We need to implement a "Smart Closure" system where the bot automatically navigates past auto-generated brackets in IDEs using a special token from the AI.

Please implement ONLY Phase 1 (Smart Closure Protocol).

---

## PHASE 1: THE "SMART CLOSURE" PROTOCOL (Solving the Double Brace)

**The Problem:**
In Smart IDEs (VS Code, LeetCode), when the user types `{`, the IDE adds `}` automatically.
If the AI output includes `}`, and we type it, we get `}}` (Syntax Error).
If we just delete it, the cursor stays inside the block, trapping us.

**The Solution Logic:**
We will move the burden of decision to the AI.
1. **Notepad Mode:** If the editor looks "Dumb" (no line numbers), type `}` normally.
2. **Smart Mode:** If the editor looks "Smart" (line numbers present), DO NOT type `}`. Instead, press **Down Arrow** (to step over the existing brace) followed by **Enter** (to open a new line).

**Task 1A: Update `ai/prompt_engine.py` (The Brain)**
Instruct the LLM to output a special token instead of the closing brace when appropriate.

```python
SYSTEM_PROMPT += """
### SMART CLOSURE RULES (CRITICAL):
1. **Visual Analysis:** Look at the screenshot. Determine if the editor is "Smart" (has line numbers/auto-close) or "Dumb" (Notepad/Text box).

2. **IF SMART IDE:**
   - NEVER output the final closing brace `}` of a function/class.
   - Instead, output this token: `[ACTION:STEP_OVER]`
   - This tells the typer to physically press 'Down Arrow' to skip the auto-generated brace.

3. **IF DUMB EDITOR:**
   - Output the code normally, INCLUDING the closing brace `}`.

Example (Smart IDE):
   if (x > 0) {
       return true;
   [ACTION:STEP_OVER]
"""

Task 1B: Update core/ghost_hand.py (The Motor) Map the [ACTION:STEP_OVER] token to the physical key sequence.
Python

    def load_solution(self, code: str) -> None:
        """
        Parses code for the Step Over token.
        Replaces `[ACTION:STEP_OVER]` with internal marker `\x1D` (Group Separator).
        """
        # 1. Normalize Indentation first
        clean_code = code.replace("\t", "    ")

        # 2. Handle Smart Navigation Token
        # Split by the token and rejoin with our internal marker
        parts = clean_code.split("[ACTION:STEP_OVER]")
        
        # We use \x1D (ASCII Group Separator) as a silent signal
        final_sequence = parts[0]
        for part in parts[1:]:
            final_sequence += "\x1D" + part 
            
        self.buffer.load(final_sequence)

    def _keyboard_callback(self, nCode, wParam, lParam):
        # ... (standard hook checks: dwExtraInfo, paused, etc.) ...
        
        # ELASTIC SUBSTITUTION LOGIC
        # We pop the next character from the "future" buffer
        next_char = self.buffer.pop_char()
        
        if next_char:
            # === AUTOMATIC NAVIGATION TRIGGER ===
            if next_char == '\x1D':
                # The user pressed a random key, but the bot sees the Navigation Marker.
                # ACTION: Inject "Down Arrow" + "Enter"
                
                from utils.input_injector import send_virtual_key, VK_DOWN, VK_RETURN
                import time
                
                # 1. Press DOWN (Skips the auto-closed '}')
                send_virtual_key(VK_DOWN)
                time.sleep(0.05) # Tiny mechanical delay for realism
                
                # 2. Press ENTER (Starts fresh line)
                send_virtual_key(VK_RETURN)
                
                # Return 1 to SUPPRESS the user's random key press
                return 1 
            
            # === STANDARD TYPING ===
            from utils.input_injector import send_unicode_char
            send_unicode_char(next_char)
            return 1 # Suppress user key
            
        # ... (Vacuum mode logic if buffer empty) ...
    class Solution {
    public:
    vector<int> subarraySum(vector<int> &arr, int target) {
        int n = arr.size();
        int start = 0, sum = 0;
        
        for (int end = 0; end < n; end++) {
            sum += arr[end];
            
            while (sum > target && start <= end) {
                sum -= arr[start];
                start++;
            }
            
            if (sum == target) {
                return {start + 1, end + 1};
            }
        }
        
        return {-1};
    }
};
            }
            }
        }
    }
}

this is what it generated in a smart IDE i want to get rid of these extra closing curly braces which are automatically provided by the smart ide. it should not be deleted at the end of entire code which is unnatural it should be handled on the go by inputting a down arrow instead of inputting the end bracket.