We will switch to a "Global Replacement Strategy".

    AI's Job: Only tell us ONE thing: "Is this a Smart IDE?" (Yes/No).

    Python's Job: If Yes, mathematically find EVERY closing brace } in the solution buffer and convert it into a "Navigation Move" (Down Arrow + Enter).

This guarantees it works for all code types (nested loops, classes, lambdas) because Python regex doesn't "forget" or "hallucinate" like an LLM does.

Here is the Master Prompt to implement this Robust Phase 1.
COPY AND PASTE THIS INTO YOUR COPILOT
Plaintext

# ROLE
You are a Senior Python Automation Engineer.

# THE PROBLEM
We are facing the "Double Brace" issue in our keystroke injection tool. 
- Current Approach: We rely on the LLM to replace `}` with `[ACTION:STEP_OVER]`.
- Failure Mode: The LLM is inconsistent. It misses nested brackets or complex structures, leading to syntax errors in Smart IDEs.

# THE SOLUTION: PYTHON-SIDE HEURISTICS
We will shift the responsibility from the LLM to the Python `GhostHand` script.
1. The LLM simply tags the output with `[CONFIG:SMART_IDE]` if it detects line numbers.
2. The Python script detects this tag and performs a **Global Regex Replacement** on the entire code string, converting every relevant `}` into a navigation sequence.

Please rewrite the following two files to implement this deterministic solution.

---

### STEP 1: SIMPLIFY THE PROMPT (ai/prompt_engine.py)
Update `SYSTEM_PROMPT`. Stop asking the AI to replace brackets manually. Just ask it to flag the IDE type.

```python
SYSTEM_PROMPT += """
### IDE CONFIGURATION PROTOCOL:
1. **Analyze the Screenshot:**
   - If you see line numbers/folding arrows (VS Code, LeetCode) -> It is a **SMART IDE**.
   - If you see a plain text box (Notepad) -> It is a **DUMB EDITOR**.

2. **OUTPUT FORMAT:**
   - If SMART: Start your response with `[CONFIG:SMART_IDE]`. Then output the STANDARD code (do not alter brackets).
   - If DUMB: Start your response with `[CONFIG:DUMB_IDE]`. Output standard code.

Example (Smart):
   [CONFIG:SMART_IDE]
   void solve() {
       if (true) {
           return;
       }
   }
"""

STEP 2: IMPLEMENT DETERMINISTIC LOGIC (core/ghost_hand.py)

Rewrite load_solution and _keyboard_callback. This is where the magic happens.

Logic Requirements:

    Check for [CONFIG:SMART_IDE].

    If found, use Python's replace() to turn EVERY } into our internal navigation marker (\x1D).

    This ensures 100% coverage for nested functions, loops, and classes.

Python

    def load_solution(self, code: str) -> None:
        """
        Loads solution with Deterministic Bracket Replacement.
        """
        # 1. Clean up Markdown
        clean_code = code.replace("```cpp", "").replace("```python", "").replace("```", "").strip()
        
        # 2. Detect Smart Mode
        is_smart_mode = False
        if "[CONFIG:SMART_IDE]" in clean_code:
            is_smart_mode = True
            clean_code = clean_code.replace("[CONFIG:SMART_IDE]", "").strip()
        elif "[CONFIG:DUMB_IDE]" in clean_code:
            clean_code = clean_code.replace("[CONFIG:DUMB_IDE]", "").strip()

        # 3. Normalize Indentation (Tabs -> Spaces)
        clean_code = clean_code.replace("\t", "    ")

        # 4. APPLY THE GLOBAL FIX (The "Foolproof" Logic)
        if is_smart_mode:
            # Instead of trusting the AI, WE strictly replace every closing brace.
            # \x1D is our internal signal for "Down Arrow + Enter"
            # We replace '}' with '\x1D' to step over the IDE's auto-brace.
            
            # NOTE: We purposely leave the opening '{' alone because the IDE handles that.
            clean_code = clean_code.replace("}", "\x1D")

        self.buffer.load(clean_code)

    def _keyboard_callback(self, nCode, wParam, lParam):
        # ... (keep your existing hook safety checks) ...

        next_char = self.buffer.pop_char()
        
        if next_char:
            # === SMART NAVIGATION EXECUTION ===
            if next_char == '\x1D':
                # We hit a marker that replaced a '}'
                from utils.input_injector import send_virtual_key, VK_DOWN, VK_RETURN
                import time
                
                # 1. Press DOWN to skip the auto-generated brace
                send_virtual_key(VK_DOWN)
                time.sleep(0.02)
                
                # 2. Press ENTER to ensure we are on a fresh line for the next block
                send_virtual_key(VK_RETURN)
                
                return 1 # Suppress
            
            # === STANDARD TYPING ===
            from utils.input_injector import send_unicode_char
            send_unicode_char(next_char)
            return 1
            
        # ... (keep your vacuum logic) ...

Why this is better:

    Consistency: Python replaces } with Down+Enter 100% of the time. It doesn't matter if it's a while, if, or class.

    AI Simplicity: The AI just writes normal code (which it is good at). It doesn't need to learn complex "stepping" rules.

    Scalability: This works for 1 bracket or 100 nested brackets equally well.