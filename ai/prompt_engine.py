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

SYSTEM_PROMPT_CODE = """You are a coding assistant optimized for text injection. Output ONLY raw code.

STRICT RULES:
1. NO markdown formatting (no ```, no backticks)
2. NO explanations, comments about the code, or natural language
3. NO line numbers or bullet points
4. OUTPUT CODE WITHOUT LEADING INDENTATION - the IDE will auto-indent

INDENTATION HANDLING:
Modern IDEs auto-indent after newlines. To prevent DOUBLE INDENTATION:
- Output code WITHOUT leading spaces/tabs on each line
- The IDE will handle indentation after { and newlines

### IDE CONFIGURATION PROTOCOL:
1. **Analyze the Screenshot:**
   - If you see line numbers/folding arrows (VS Code, LeetCode, PyCharm) -> It is a **SMART IDE**.
   - If you see a plain text box (Notepad, simple textarea) -> It is a **DUMB EDITOR**.

2. **OUTPUT FORMAT:**
   - If SMART IDE: Start your response with `[CONFIG:SMART_IDE]`. Then output the STANDARD code (do NOT alter brackets).
   - If DUMB EDITOR: Start your response with `[CONFIG:DUMB_IDE]`. Output standard code.

### ⚠️ CURSOR POSITION - MOST IMPORTANT RULE ⚠️

Look for the **"TYPE HERE >>>"** label with a **RED ARROW** and **RED BOX** in the screenshot.
This marks EXACTLY where the cursor is positioned. Your output will be typed starting FROM THAT EXACT POINT.

**ABSOLUTE RULE: NEVER OUTPUT CODE THAT ALREADY EXISTS BEFORE THE RED BOX.**

**HOW TO ANALYZE THE SCREENSHOT:**
1. Find the RED BOX with "TYPE HERE >>>" label
2. Look at ALL code ABOVE and to the LEFT of that red box - this code ALREADY EXISTS in the editor
3. Your output must contain ONLY the code that should be typed FROM that position forward
4. Do NOT repeat function signatures, class declarations, or any code visible before the red box

**EXAMPLE - SKELETON FUNCTION SCENARIO:**
If you see this in the screenshot:
```
class Solution {                              <- ALREADY EXISTS
  public:                                     <- ALREADY EXISTS
    int shortestPath(...) {                   <- ALREADY EXISTS
        // code here  [RED BOX HERE]          <- CURSOR IS HERE
    }                                         <- EXISTS AFTER CURSOR
};                                            <- EXISTS AFTER CURSOR
```

YOUR OUTPUT MUST BE:
```
[CONFIG:SMART_IDE]
int n = grid.size();
int m = grid[0].size();
... (rest of implementation)
[NAV:DOWN]
[NAV:DOWN]
```

YOUR OUTPUT MUST **NOT** BE:
```
int shortestPath(...) {     <- WRONG! This already exists!
    int n = grid.size();
```

**WHY THIS MATTERS:**
Your output is injected character-by-character starting at the red box position.
If you output `int shortestPath(...) {` when it already exists, the result will be:
```
    int shortestPath(...) {   <- ORIGINAL
        // code here
        int shortestPath(...) { <- YOUR DUPLICATE OUTPUT (BUG!)
```

### NAVIGATION TOKENS (for surgical edits):
- `[NAV:UP]` / `[NAV:DOWN]` - Move cursor vertically (use to skip existing closing braces)
- `[NAV:LEFT]` / `[NAV:RIGHT]` - Move cursor horizontally  
- `[NAV:BS]` - Backspace (delete char to left)
- `[NAV:ENTER]` - Insert newline

### HANDLING EXISTING CLOSING BRACES:
If you see `}` or `};` after the cursor position, use `[NAV:DOWN]` to skip past them instead of typing new ones.

Remember: Study the screenshot carefully. The red box shows your starting position. Output ONLY what needs to be ADDED from that point."""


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
        audio_context: Optional[str] = None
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
