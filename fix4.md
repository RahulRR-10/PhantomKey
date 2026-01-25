# ROLE
You are a Senior Python Engineer.

# THE BUG
Currently, the `Alt+D` hotkey (Deploy) is too aggressive.
Every time I press `Alt+D`, it takes a screenshot, sends it to the LLM, and overwrites the current solution buffer.
This is a problem when I simply want to **RESUME** typing after a manual pause (e.g., I clicked the mouse to pause, fixed a typo manually, and now want the bot to continue typing the *same* code).

# THE DESIRED LOGIC
We need to make `Alt+D` context-aware based on the state of the **Evidence Stack** (screenshots).

**New Logic Flow for `_on_deploy` in `core/control_protocol.py`:**
1. **Check Evidence:** Look at `self.perception.evidence`.
2. **CASE A (Resume Only):** If the evidence stack is EMPTY:
   - This means the user has NOT requested a new solution (didn't press Alt+S).
   - **Action:** Do NOT call the AI. Do NOT clear the buffer. Simply call `self.ghost_hand.resume()` to keep typing the existing solution.
3. **CASE B (Regenerate):** If the evidence stack HAS ITEMS:
   - This means the user manually added new context (pressed Alt+S) while paused.
   - **Action:** Pause the hand, grab the evidence, call the AI (`brain.process_evidence`), load the NEW solution, and then resume.

# INSTRUCTION
Please rewrite the `_on_deploy` method in `core/control_protocol.py` to implement this conditional logic.

**Current (Broken) Implementation:**
It blindly calls `deploy_evidence()` and `brain.process_evidence()` every time.

**Required Fix:**
Add the `if/else` check on `self.perception.evidence.is_empty()` before triggering the AI pipeline.