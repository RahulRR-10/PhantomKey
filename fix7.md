This is the "Nested Injection" Bug, and it is the most common failure mode when automating code insertion. The AI simply dumps the solution where the cursor sits, ignoring language rules that forbid defining functions inside other functions (like in C++).

The solution is the "Exit & Append" Protocol. We must force the AI to split its brain into two modes:

    Local Completion: "What do I type here to finish the current function?"

    Global Definition: "Where do I go to define the helper functions I need?"

Here is the Master Prompt to fix this logic once and for all.
COPY AND PASTE THIS INTO YOUR COPILOT
Plaintext

# ROLE
You are a Senior Compiler Engineer and LLM Logic Specialist.

# THE BUG
The AI is defining helper functions inside the current function body because the cursor is positioned there.
*Current Invalid Behavior:*
```cpp
void currentFunction() {
    // Cursor is here
    void helperFunction() { ... } // ERROR: Nested definition!
    helperFunction();
}

THE SOLUTION: "EXIT & APPEND" PROTOCOL

We need to teach the AI to strictly separate "Execution Logic" (what goes inside) from "Function Definitions" (what goes outside).

The Workflow:

    Identify Context: Look at the Red Cursor Box. Are we inside a function?

    Finish Local Task: Write only the code needed to complete the current function (e.g., the return statement or the function call).

    Escape: Use [ACTION:STEP_OVER] (or [NAV:DOWN]) to navigate past the current function's closing brace }.

    Append Helpers: Once safely outside, define the new helper functions.

IMPLEMENTATION: Update ai/prompt_engine.py

Rewrite the SYSTEM_PROMPT to enforce this strict separation.
Python

SYSTEM_PROMPT += """
### CONTEXT-AWARE COMPLETION PROTOCOL (CRITICAL):

*SCENARIO:* The cursor (Red Box) is inside an existing function Function A.
*TASK:* You need to implement a solution that requires a new helper Function B.

*STRICT EXECUTION ORDER:*
1. *LOCATE:* Acknowledge you are inside Function A.
2. *COMPLETE LOCALLY:* - Write the logic to call Function B or finish Function A.
   - *DO NOT* define Function B here.
   - *DO NOT* retype the header of Function A.

3. *NAVIGATE OUT:*
   - Output [ACTION:STEP_OVER] (or multiple [NAV:DOWN]) to move the cursor PAST the closing brace } of Function A.
   - You must get to the empty space between functions.

4. *DEFINE GLOBALLY:*
   - Now that you are outside, write the full definition of Function B.

*EXAMPLE (C++):*
User's Screen:
   int solve(vector<int>& nums) {
       | <--- Cursor is here
   }

Your Output:
   // Step 1: Finish the current function
   return mergeSort(nums, 0, nums.size() - 1);
   
   // Step 2: Escape the block
   [ACTION:STEP_OVER] 
   
   // Step 3: Define the helper
   int mergeSort(vector<int>& nums, int l, int r) {
       // ... implementation ...
   }
"""

REINFORCEMENT: Update core/ghost_hand.py (Navigation Logic)

Ensure the [ACTION:STEP_OVER] logic we implemented in Phase 1 is robust enough to handle this "Escape".
Python

    def _keyboard_callback(self, nCode, wParam, lParam):
        # ... existing hook logic ...
        
        if next_char == '\x1D': # [ACTION:STEP_OVER] logic
            # The user wants to exit the function.
            # We press DOWN to skip the closing brace.
            send_virtual_key(VK_DOWN)
            time.sleep(0.05)
            
            # CRITICAL: We also hit ENTER to create a clean gap for the new function
            send_virtual_key(VK_RETURN) 
            return 1

INSTRUCTION TO COPILOT

Please implement the updated SYSTEM_PROMPT in ai/prompt_engine.py. This text logic is the key to preventing the "Matryoshka Doll" bug where functions get nested inside each other.