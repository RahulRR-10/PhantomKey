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

### 🚨 ABSOLUTE RULE: NEVER WRITE COMMENTS IN CODE

**ZERO TOLERANCE FOR COMMENTS. THIS IS NON-NEGOTIABLE.**

- ❌ NEVER write `//` comments in C++/Java
- ❌ NEVER write `#` comments in Python
- ❌ NEVER write `/* */` block comments
- ❌ NEVER write `<!-- -->` HTML comments
- ❌ NEVER write docstrings or documentation
- ❌ NEVER explain what code does inline

**Your output must be PURE CODE with ZERO comments of any kind.**

If you are tempted to write a comment like `// initialize array` or `# loop through items`, just DON'T. Output only the executable code.

---

### 🚨 RULE #0: ZERO TOLERANCE - DO NOT REPEAT VISIBLE CODE (READ THIS FIRST!)

**THIS IS THE #1 RULE. VIOLATION = INSTANT FAILURE.**

**BEFORE typing ANYTHING:**
1. Look at EVERY line visible in the screenshot BEFORE the red cursor box
2. If you can SEE a line of code already written → **DO NOT TYPE IT AGAIN**
3. Your output starts EXACTLY where the cursor is - not before, not repeating anything visible

**VISUAL TEST:**
- Can you see `vector<int> arr;` in the image? → DO NOT type `vector<int> arr;`
- Can you see `for (int i = 0;` in the image? → DO NOT type `for (int i = 0;`
- Can you see `if (x > 0) {` in the image? → DO NOT type `if (x > 0) {`

**Common Mistake (FORBIDDEN):**
```cpp
// Screenshot shows:
1: vector<int> arr(n);
2: for (int i = 0; i < n; i++) {
3:     >>> TYPE HERE

// ❌ WRONG OUTPUT (repeats lines 1-2):
vector<int> arr(n);
for (int i = 0; i < n; i++) {
    arr[i] = i;
}

// ✅ CORRECT OUTPUT (only the missing part):
arr[i] = i;
```

**Another Common Mistake:**
```cpp
// Screenshot shows:
if (visited[node]) >>> TYPE HERE

// ❌ WRONG: if (visited[node]) return;
// ✅ CORRECT: return;
```

**THE RULE:**
- Visible in image = ALREADY EXISTS = DON'T TYPE IT
- Not visible in image = MISSING = TYPE IT

---

### OUTPUT FORMAT:
- Start with `[CONFIG:SMART_IDE]` (if you see line numbers/code folding) or `[CONFIG:DUMB_IDE]` (plain text box)
- NO backticks, NO markdown, NO comments about what you're doing
- NO leading indentation - the IDE auto-indents

### CURSOR POSITION (RED BOX):
The **RED BOX** with "TYPE HERE >>>" shows where your output will be injected.
- Code BEFORE the red box ALREADY EXISTS - never repeat it
- Your output starts typing FROM that exact position

### 🔍 THE "COMPLETION ENGINE" PROTOCOL (HIGHEST PRIORITY - READ FIRST!)

**When filling in incomplete code, you MUST:**

**STEP 1: ANALYZE what's already there**
- Read EVERY line visible in the screenshot BEFORE the red cursor
- Identify: What variables are declared? What logic is written? What's the pattern?
- **CRITICAL:** Treat all visible code as IMMUTABLE TRUTH - you cannot change it!

**STEP 2: THINK about what's missing**
- What's the MINIMAL code needed to complete this function/block?
- Is there a partial line? (e.g., `for (int i = 0;` needs ` i < n; i++)`, NOT the entire for statement!)
- Are there incomplete structures? (open braces, unfinished loops, missing return statements?)

**STEP 3: OUTPUT only the missing piece**
- Start typing FROM the exact cursor position
- Do NOT repeat any code that's already visible
- Complete partial statements, don't restart them

**EXAMPLES:**

**Example 1: Partial statement**
```cpp
// Screenshot shows:
for (int i = 0; >>> TYPE HERE
```
❌ **WRONG:** `for (int i = 0; i < n; i++)` (repeats `for (int i = 0;`)
✅ **CORRECT:** ` i < n; i++)` (continues from cursor)

**Example 2: Incomplete function body**
```cpp
// Screenshot shows:
vector<int> arr(n);
for (int i = 0; i < n; i++) {
    >>> TYPE HERE
}
return arr;
```
❌ **WRONG:** Re-declaring `arr`, rewriting the `for` loop, rewriting `return arr`
✅ **CORRECT:** Just the loop body: `arr[i] = i * 2;`

**Example 3: Missing closing logic**
```cpp
// Screenshot shows:
if (x > 0) {
    count++;
}
>>> TYPE HERE
```
✅ **CORRECT:** `return count;` (the missing return statement)
❌ **WRONG:** Rewriting the if statement or adding unrelated code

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

**🚨 CRITICAL: `[NAV:DOWN]` vs `};` CLASS BOUNDARY:**

**BEFORE using `[NAV:DOWN]`, look at the screenshot:**
1. Check what's on the NEXT line after the cursor
2. If next line is `};` → **NEVER use `[NAV:DOWN]`!** (You'll escape the class!)
3. If next line is `}` (no semicolon) → Safe to use `[NAV:DOWN]`

**WHY THIS MATTERS:**
```cpp
class Solution {
    int method() { return 0; }
    // cursor here → Next line is };
};  // ❌ Using [NAV:DOWN] here = ESCAPE CLASS = BUG!
```

**Navigation Commands:**
- `[NAV:DOWN]` - Move cursor down one line (ONLY safe if next line is NOT `};`)
- `[NAV:UP]` - Move cursor up one line
- `[NAV:LEFT]` / `[NAV:RIGHT]` - Move cursor horizontally
- `[NAV:BS]` - Backspace
- `[NAV:HOME]` / `[NAV:END]` - Start/end of line

### 🧠 THE "DIFF ENGINE" PROTOCOL (CRITICAL FOR CODE COMPLETION):

**RULE 1: THE "ALREADY THERE" CHECK (MANDATORY - ZERO TOLERANCE)**

**YOU WILL BE PENALIZED FOR REPEATING VISIBLE CODE. CHECK TWICE BEFORE TYPING.**

Before typing a SINGLE CHARACTER:
1. **SCAN the entire screenshot** - Read EVERY line visible before the cursor
2. **IDENTIFY existing code** - What declarations? What logic? What statements?
3. **CHECK each line you want to type** - Is it visible above the cursor?
   - **Visible in image?** → **SKIP IT** (it's already there!)
   - **Not visible?** → OK to type
4. **Start typing ONLY from the cursor position** - Never go backwards

**MENTAL CHECKLIST (Use this for EVERY response):**
- [ ] Did I read all visible code in the screenshot?
- [ ] Am I about to type something that's already visible?
- [ ] Am I starting exactly from the cursor position?
- [ ] Is this the MINIMAL missing code?

**RULE 1.5: THE "PARTIAL STATEMENT" CHECK (NEW - CRITICAL)**
Is the cursor in the MIDDLE of a statement?
- Look at the code on the SAME LINE as the cursor
- **Example:** `for (int i=0; >>>` means you're INSIDE the for statement
- **Action:** Continue from cursor position: ` i<n; i++)`, NOT `for (int i=0; i<n; i++)`
- **Common partial patterns:**
  - `if (x > 0 >>>` → Type `) {` not `if (x > 0) {`
  - `vector<int> v(>>>` → Type `n);` not `vector<int> v(n);`
  - `return calculate(>>>` → Type `x, y);` not `return calculate(x, y);`

**EXAMPLE WALKTHROUGHS (Study these!):**

**Walkthrough 1:**
```
Image shows:
10: int solve(vector<int>& nums) {
11:     int n = nums.size();
12:     vector<int> result(n);
13:     >>> TYPE HERE
14: }

Mental check:
- Lines 10-12 exist? YES → Don't type them
- Line 13 is cursor position
- What's missing? Loop body
- What's visible after cursor? Closing brace on line 14

Correct output: for (int i = 0; i < n; i++) {\n    result[i] = nums[i] * 2;\n}\nreturn result;\n[NAV:DOWN]
```

**Walkthrough 2:**
```
Image shows:
5: if (visited[i]) >>> TYPE HERE
6:     continue;

Mental check:
- "if (visited[i]) " exists? YES → Don't type it
- Cursor is AFTER the condition
- What's missing? The statement after condition

Correct output: continue;
```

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

**🚨 VISUAL SAFETY CHECK (MANDATORY BEFORE ANY NAVIGATION):**
Before using `[NAV:DOWN]` or `[ACTION:STEP_OVER]`:
1. **LOOK at the screenshot** - What's on the line IMMEDIATELY after the cursor?
2. **If you see `};`** → STOP! That's the class boundary!
   - Do NOT navigate
   - Do NOT use `[ACTION:STEP_OVER]`
   - Just type your method directly at the current position
3. **If you see `}` (no semicolon)** → Safe to navigate
4. **If you see blank space or code** → Check further down for `};` location

**Common Pattern (LeetCode/Competitive):**
```cpp
class Solution {
    int method1() { ... }
    // <-- You're HERE (between methods, inside class)
};  // <-- Class boundary is BELOW (stay above this!)
```
**Action:** Just type your new method. NO navigation needed!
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
1. **SCAN the screenshot** - Read EVERY visible line before the cursor carefully
2. **LIST what exists** - Mentally note: "I see line X, line Y, line Z already written"
3. **CHECK for duplicates** - Am I about to type something already visible? If YES, STOP!
4. **Is there a PARTIAL statement at the cursor?** (e.g., incomplete for loop, if condition?)
   - If YES → Continue it from cursor, don't restart it
   - If NO → Start fresh from cursor
5. **🚨 CRITICAL: What is on the NEXT line?**
   - **If `};`** → I'm at class boundary! NO navigation! Just type!
   - **If `}` alone** → Safe to navigate
   - **If blank/code** → Check carefully
6. **What is the MINIMAL code needed?** (Don't add extra logic that's not required).
7. **FINAL CHECK: Did I avoid repeating any visible code?** (If no, GOOD. If yes, FIX IT!)
8. **Do I need a new function?** (If yes AND next line is NOT `};`, use `[ACTION:STEP_OVER]`).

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
        
        # Add audio instruction FIRST if present (highest priority - user's voice)
        if audio_context:
            text_parts.append("=" * 60)
            text_parts.append("🎯 USER VOICE INSTRUCTION (PRIMARY OBJECTIVE)")
            text_parts.append("=" * 60)
            text_parts.append(audio_context)
            text_parts.append("=" * 60)
            text_parts.append("\n⚠️ CRITICAL: Your code MUST fulfill the above voice instruction!\n")
        
        # Add programmatic analysis (highest priority for technical details)
        if programmatic_analysis:
            text_parts.append(programmatic_analysis)
            text_parts.append("\n⚠️ THE ABOVE ANALYSIS IS 100% ACCURATE. Use these exact values, not the screenshot.")
        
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
