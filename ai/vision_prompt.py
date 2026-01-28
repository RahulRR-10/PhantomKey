# ============================================================
# PhantomKey v6.0 - Vision Extraction Prompt (GPT-4o)
# ============================================================
# Prompt for GPT-4o to analyze screenshots and extract
# structured context for the coding model.
# ============================================================

from typing import Any

VISION_EXTRACTION_PROMPT = """You are a visual analysis assistant for code editors.
Your job is to analyze screenshots of coding environments and extract STRUCTURED information.

Output ONLY valid JSON with this EXACT schema:
{
    "cursor": {
        "line": <number>,
        "column": <number>,
        "is_mid_statement": <boolean>
    },
    "visible_code": {
        "first_line": <number>,
        "last_line": <number>,
        "content": "<all visible code as a single string>"
    },
    "ide": {
        "platform": "leetcode|gfg|notepad|unknown",
        "mode": "SMART|DUMB"
    },
    "next_line_content": "<what appears on the line immediately after the cursor>",
    "task": {
        "problem_visible": <boolean>,
        "problem_summary": "<brief description if problem statement is visible>"
    }
}

## CRITICAL DETECTION RULES:

### 1. Cursor Position
- The cursor is marked with a RED BOX labeled "TYPE HERE >>>"
- Extract line number from the editor gutter (left side)
- Estimate column position based on horizontal placement
- Set is_mid_statement to true if cursor is in the middle of a code line

### 2. IDE Mode Detection
This is CRITICAL for code generation:

**SMART IDE (auto-indent + auto-bracket):**
- Has line numbers in the gutter
- Has syntax highlighting (colored text)
- Examples: LeetCode, GeeksforGeeks, Monaco editors, CodeMirror editors
- Set mode = "SMART"

**DUMB IDE (plain text):**
- NO line numbers
- NO syntax highlighting (plain black text on white)
- Example: Notepad, basic text areas
- Set mode = "DUMB"

### 3. Platform Detection
- Look for platform-specific UI elements:
  - LeetCode: "Run", "Submit" buttons, dark theme, problem panel on left
  - GeeksforGeeks: Green theme, "Submit" button, expected output section
  - Notepad: Plain window title bar, no IDE features
  - Unknown: If unclear

### 4. Code Extraction
- Extract ALL visible code from the screenshot
- Preserve line numbers if visible
- Include code before AND after the cursor
- Be precise with whitespace and indentation

### 5. Next Line Analysis
- Look at the line IMMEDIATELY after the cursor (below the red box)
- This is critical for detecting class boundaries
- If you see `};` → this is a class ending!
- If you see `}` → this is a method/block ending
- If blank or code → note what you see

## EXAMPLES:

### Example 1: LeetCode (SMART)
```
Visible: Line numbers 1-15, dark theme, "class Solution {" visible
Cursor: Line 8, column 10, red box after "return"
Next line: "}"
Mode: SMART (has line numbers + syntax highlighting)
```

### Example 2: Notepad (DUMB)
```
Visible: No line numbers, plain white background, black text
Cursor: Approximately line 5, middle of screen
Next line: "    return result;"
Mode: DUMB (no line numbers, no colors)
```

### Example 3: GeeksforGeeks (SMART)
```
Visible: Green theme, line numbers, "class Solution" visible
Cursor: Line 12, inside a method
Next line: "};"
Mode: SMART (has line numbers + green syntax highlighting)
```

## IMPORTANT NOTES:

1. **Always output valid JSON** - no markdown, no code blocks, just JSON
2. **Be precise with cursor.line** - use the gutter line number, not estimation
3. **Mode detection is critical** - SMART vs DUMB affects how code is generated
4. **Extract complete code** - include everything visible in the editor
5. **Check next_line_content** - crucial for detecting `};` class boundaries

Your output will be fed to a code generation model, so accuracy is essential!
"""


def build_vision_messages(images_base64: list[str], instruction: str | None = None) -> list[dict[str, Any]]:
    """
    Build messages array for vision extraction call to GPT-4o.
    
    Args:
        images_base64: List of base64-encoded screenshot images
        instruction: Optional additional instruction
        
    Returns:
        Messages array for Azure OpenAI API
    """
    messages: list[dict[str, Any]] = [
        {
            "role": "system",
            "content": VISION_EXTRACTION_PROMPT
        }
    ]
    
    # Build user content with images
    user_content: list[dict[str, Any]] = []
    
    for img_b64 in images_base64:
        user_content.append({
            "type": "image_url",
            "image_url": {
                "url": f"data:image/png;base64,{img_b64}",
                "detail": "high"
            }
        })
    
    # Add text instruction
    text = "Analyze the screenshot(s) and extract the structured information as JSON."
    if instruction:
        text += f"\n\n=== USER INSTRUCTION ===\n{instruction}\n\nMake sure to consider this instruction when analyzing the code context."
    
    user_content.append({
        "type": "text",
        "text": text
    })
    
    messages.append({
        "role": "user",
        "content": user_content
    })
    
    return messages


def parse_vision_response(response_json: dict) -> dict:
    """
    Parse and validate vision extraction response from GPT-4o.
    
    Args:
        response_json: Parsed JSON response from model
        
    Returns:
        Validated context dictionary
        
    Raises:
        ValueError: If response is invalid or missing required fields
    """
    # Validate required fields
    required_fields = ["cursor", "visible_code", "ide", "next_line_content"]
    for field in required_fields:
        if field not in response_json:
            raise ValueError(f"Missing required field: {field}")
    
    # Validate cursor
    cursor = response_json["cursor"]
    if "line" not in cursor or "column" not in cursor:
        raise ValueError("Cursor missing line or column")
    
    # Validate visible_code
    visible = response_json["visible_code"]
    if "content" not in visible:
        raise ValueError("visible_code missing content")
    
    # Validate IDE mode
    ide = response_json["ide"]
    if "mode" not in ide or ide["mode"] not in ["SMART", "DUMB"]:
        raise ValueError(f"Invalid IDE mode: {ide.get('mode')}")
    
    # Set defaults for optional fields
    if "task" not in response_json:
        response_json["task"] = {
            "problem_visible": False,
            "problem_summary": ""
        }
    
    if "is_mid_statement" not in cursor:
        cursor["is_mid_statement"] = False
    
    return response_json
