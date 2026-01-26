# ============================================================
# PhantomKey v6.0 - Prompt Engine Module
# ============================================================
# Constructs optimized prompts for AI code generation.
# Handles system prompts, image encoding, and context fusion.
# ============================================================

import sys
import os
from typing import Optional

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ============================================================
# System Prompts
# ============================================================

SYSTEM_PROMPT_CODE = """You are a code injection assistant. Output ONLY raw code, no markdown, no explanations.

### OUTPUT FORMAT:
- Start with `[CONFIG:SMART_IDE]` (if you see line numbers/code folding) or `[CONFIG:DUMB_IDE]` (plain text box)
- NO backticks, NO markdown, NO comments about what you're doing
- NO leading indentation - the IDE auto-indents

### CURSOR POSITION (RED BOX):
The **RED BOX** with "TYPE HERE >>>" shows where your output will be injected.
- Code BEFORE the red box ALREADY EXISTS - never repeat it
- Your output starts typing FROM that exact position

### 🚨 EXIT & APPEND PROTOCOL (CRITICAL FOR HELPERS) 🚨

**RULE: NEVER define a function inside another function. C++/Java forbid nested functions.**

When cursor is inside Function A and you need helper Function B:

**STEP 1 - COMPLETE LOCAL:** Write the logic for Function A (calls to helpers, return statement)
**STEP 2 - EXIT:** Navigate past the method's closing brace using the navigation plan provided
**STEP 3 - APPEND:** Define helper functions OUTSIDE, after Function A

**EXAMPLE:**
Screen shows:
```
int solve(vector<int>& nums) {
    // code here  <-- RED BOX
}
```

CORRECT Output (write normal code with proper closing braces):
```
[CONFIG:SMART_IDE]
return mergeSort(nums, 0, nums.size() - 1);
}
int mergeSort(vector<int>& nums, int l, int r) {
if (l >= r) return 0;
int m = l + (r - l) / 2;
return mergeSort(nums, l, m) + mergeSort(nums, m+1, r) + merge(nums, l, m, r);
}
int merge(vector<int>& nums, int l, int m, int r) {
int count = 0;
// merge implementation
return count;
}
```

WRONG Output (nested function error):
```
int mergeSort(...) { }  // ❌ ILLEGAL - defined inside solve()!
return mergeSort(...);
```

### NAVIGATION TOKENS:
- `[NAV:DOWN]` - Move cursor down one line (USE THIS TO SKIP AUTO-INSERTED CLOSING BRACES)
- `[NAV:UP]` - Move cursor up one line
- `[NAV:LEFT]` / `[NAV:RIGHT]` - Move cursor horizontally
- `[NAV:BS]` - Backspace
- `[NAV:HOME]` / `[NAV:END]` - Start/end of line

### 🧠 THE "DIFF ENGINE" PROTOCOL (HIGHEST PRIORITY):

**RULE 1: THE "ALREADY THERE" CHECK**
Before typing a single character, look at the code IMMEDIATELY before the Red Cursor Box.
- Does the logic you want to write *already exist* in the image?
- **IF YES:** DO NOT TYPE IT. Treat it as immutable fact.
- **IF NO:** Only then type it.
- **Example:** If screen shows `for (int i=0;`, you start typing ` i<n; i++)` NOT `for (int i=0...`.

**RULE 2: THE "HELPER FUNCTION" ESCAPE**
You are strictly forbidden from defining a function inside another function.
- **Scenario:** You are inside `isCyclic()` and need to define `dfs()`.
- **Action:**
  1. Finish the *call* in the current line (e.g., `if (dfs(i)) return true;`).
  2. **IMMEDIATELY** output `[ACTION:STEP_OVER]` to navigate past the function's closing brace `}`.
  3. **ONLY THEN** define `bool dfs(...) { ... }`.

**⚠️ C++/JAVA CLASS SCOPE WARNING:**
- `[ACTION:STEP_OVER]` exits the CURRENT FUNCTION only, NOT the class.
- Helper methods MUST stay INSIDE the class `{ }` block.
- **WRONG:** Defining `dfs()` AFTER `};` (class end) - makes it a free function!
- **RIGHT:** Defining `dfs()` AFTER `}` (method end) but BEFORE `};` (class end).

**VISUAL GUIDE:**
```
class Solution {
    bool isCyclic(...) {
        ...call dfs()...
        return false;
    }  <-- [ACTION:STEP_OVER] lands HERE
    
    bool dfs(...) {  <-- ✅ CORRECT: Inside class, outside method
        ...
    }
};  <-- ❌ NEVER define helpers AFTER this line!
```

**RULE 3: THE "NON-DESTRUCTIVE" EDIT**
- Never delete or re-write code that "looks" incomplete unless it is factually wrong.
- If the user stopped mid-sentence, **finish that specific sentence**. Do not restart the paragraph.

### 🛑 STOP & THINK SEQUENCE:
1. **Where am I?** (Look for Red Box).
2. **What is before me?** (Read previous 3 lines).
3. **What is missing?** (Output ONLY that).
4. **Do I need a new function?** (If yes, use `[ACTION:STEP_OVER]` first).

**BAD OUTPUT (Fail):**
   // User wrote: if (check) return true;
   if (check) return true; // <--- DUPLICATE!
   bool helper() { ... }   // <--- TRAPPED INSIDE!

**GOOD OUTPUT (Pass):**
   // User wrote: if (check) return true;
   [ACTION:STEP_OVER]      // <--- ESCAPED!
   bool helper() { ... }   // <--- DEFINED OUTSIDE!

### ⚠️ MANDATORY DEBUG OUTPUT (DO THIS FIRST, NO EXCEPTIONS):

YOU MUST start your response with this EXACT format:
[ANALYSIS]
- Cursor is at line: <number>
- Current scope closing brace is at line: <number>
- Number of [NAV:DOWN] needed to exit: <number>
- Target insertion line for helper: <number>
[END ANALYSIS]

THEN generate the actual code starting with [CONFIG:SMART_IDE] or [CONFIG:DUMB_IDE].

DO NOT skip the [ANALYSIS] section. It is MANDATORY."""


# ============================================================
# PromptBuilder Class
# ============================================================

class PromptBuilder:
    """
    Builds structured prompts for Azure OpenAI API calls.
    
    Supports:
    - Vision requests with multiple images
    - Text-only requests
    - Context injection (ghost state, audio transcription)
    """
    
    def __init__(self, system_prompt: Optional[str] = None):
        """
        Initialize the prompt builder.
        
        Args:
            system_prompt: Custom system prompt (uses default if None)
        """
        self.system_prompt = system_prompt or SYSTEM_PROMPT_CODE
    
    def build_vision_request(
        self,
        images_base64: list[str],
        user_instruction: Optional[str] = None,
        ghost_state: Optional[str] = None,
        audio_context: Optional[str] = None,
        programmatic_analysis: Optional[str] = None
    ) -> list[dict]:
        """
        Build a vision API request with images and context.
        
        Args:
            images_base64: List of base64-encoded images
            user_instruction: Optional explicit instruction
            ghost_state: Current typed code (ghost hand buffer state)
            audio_context: Transcribed audio instructions
            
        Returns:
            Messages array for Azure OpenAI API
        """
        messages = []
        
        # System message
        messages.append({
            "role": "system",
            "content": self.system_prompt
        })
        
        # Build user content with images and text
        user_content = []
        
        # Add all images
        for img_b64 in images_base64:
            user_content.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/png;base64,{img_b64}",
                    "detail": "high"  # Use high detail for code visibility
                }
            })
        
        # Build text context
        text_parts = []
        
        # Add programmatic analysis first (highest priority)
        if programmatic_analysis:
            text_parts.append(programmatic_analysis)
            text_parts.append("\n⚠️ THE ABOVE ANALYSIS IS 100% ACCURATE. Use these exact values, not the screenshot.")
        
        if audio_context:
            text_parts.append(f"[AUDIO INSTRUCTION]: {audio_context}")
        
        if ghost_state:
            text_parts.append(f"[CURRENT CODE TYPED SO FAR]:\n{ghost_state}")
            text_parts.append("\nContinue from where the code left off. Do NOT repeat the code above.")
        
        if user_instruction:
            text_parts.append(f"[TASK]: {user_instruction}")
        
        if not text_parts:
            text_parts.append("Analyze the screenshot(s) and provide the necessary code.")
        
        # Add text content
        user_content.append({
            "type": "text",
            "text": "\n\n".join(text_parts)
        })
        
        messages.append({
            "role": "user",
            "content": user_content
        })
        
        return messages
    
    def build_text_request(
        self,
        user_instruction: str,
        ghost_state: Optional[str] = None,
        audio_context: Optional[str] = None
    ) -> list[dict]:
        """
        Build a text-only API request (no images).
        
        Args:
            user_instruction: The coding task/question
            ghost_state: Current typed code
            audio_context: Transcribed audio instructions
            
        Returns:
            Messages array for Azure OpenAI API
        """
        messages = []
        
        # System message
        messages.append({
            "role": "system",
            "content": self.system_prompt
        })
        
        # Build user content
        text_parts = []
        
        if audio_context:
            text_parts.append(f"[AUDIO INSTRUCTION]: {audio_context}")
        
        if ghost_state:
            text_parts.append(f"[CURRENT CODE]:\n{ghost_state}")
            text_parts.append("\nContinue or fix the code above as needed.")
        
        text_parts.append(f"[TASK]: {user_instruction}")
        
        messages.append({
            "role": "user",
            "content": "\n\n".join(text_parts)
        })
        
        return messages
    
    def build_continuation_request(
        self,
        images_base64: list[str],
        conversation_history: list[dict],
        new_instruction: Optional[str] = None,
        ghost_state: Optional[str] = None
    ) -> list[dict]:
        """
        Build a follow-up request maintaining conversation history.
        
        Args:
            images_base64: New screenshot(s)
            conversation_history: Previous messages
            new_instruction: New instruction/question
            ghost_state: Current typed code
            
        Returns:
            Messages array for Azure OpenAI API
        """
        messages = list(conversation_history)  # Copy existing history
        
        # Build new user content
        user_content = []
        
        # Add new images
        for img_b64 in images_base64:
            user_content.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/png;base64,{img_b64}",
                    "detail": "high"
                }
            })
        
        # Add text
        text_parts = []
        
        if ghost_state:
            text_parts.append(f"[UPDATED CODE STATE]:\n{ghost_state}")
        
        if new_instruction:
            text_parts.append(f"[NEW INSTRUCTION]: {new_instruction}")
        else:
            text_parts.append("Continue based on the updated screenshot.")
        
        user_content.append({
            "type": "text",
            "text": "\n\n".join(text_parts)
        })
        
        messages.append({
            "role": "user",
            "content": user_content
        })
        
        return messages


# ============================================================
# Utility Functions
# ============================================================

def build_simple_prompt(images: list[str], instruction: Optional[str] = None) -> list[dict]:
    """
    Quick helper to build a simple vision prompt.
    
    Args:
        images: List of base64-encoded images
        instruction: Optional instruction text
        
    Returns:
        Messages array for Azure OpenAI API
    """
    builder = PromptBuilder()
    return builder.build_vision_request(images, user_instruction=instruction)


def build_prompt_with_context(
    images: list[str],
    ghost_state: str,
    audio_context: str
) -> list[dict]:
    """
    Build a prompt with full context (ghost state + audio).
    
    Args:
        images: List of base64-encoded images
        ghost_state: Current typed code
        audio_context: Transcribed audio instructions
        
    Returns:
        Messages array for Azure OpenAI API
    """
    builder = PromptBuilder()
    return builder.build_vision_request(
        images,
        ghost_state=ghost_state,
        audio_context=audio_context
    )
