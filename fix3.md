This is the "Staircase Effect."

It happens because both the IDE and your Bot are adding spaces.

    IDE: "New line inside a curly brace? I'll add 4 spaces."

    Bot: "I see a new line, I'll send 4 spaces."

    Result: 4 + 4 = 8 spaces. The next line becomes 16, then 32.

To fix this, we need to force-flatten the code in Python before it gets typed. We shouldn't ask the AI to do this (it often forgets). We will make the Python script aggressively strip all leading spaces for C++/Java/JS.

Here is the Master Prompt to fix this immediately.
COPY AND PASTE THIS INTO YOUR COPILOT
Plaintext

# ROLE
You are a Senior Python Automation Engineer.

# THE BUG
We are seeing a "Staircase Indentation" bug in C++ code.
The code is being typed with extreme indentation because the IDE's auto-indent matches the AI's provided spaces, compounding the effect.

*Example of failure:*
    for (...) {
            int x = 1; (Too far right)
                    if (x) { (Way too far right)

# THE FIX: AGGRESSIVE FLATTENING
We need to update utils/text_sanitizer.py.
We must strictly enforce that *for any language other than Python*, we strip ALL leading whitespace from every single line.

Please rewrite utils/text_sanitizer.py with this exact logic:

python
import re

def sanitize_code(raw_output: str) -> str:
    """
    Sanitizes AI output for keystroke injection.
    
    CRITICAL LOGIC:
    1. Detect Language.
    2. If Python: Preserve indentation (it is semantic).
    3. If Non-Python (C++, Java, JS): FLATTEN everything. 
       - Remove all spaces at the start of lines.
       - Let the IDE handle the indentation hierarchy naturally.
    """
    
    # 1. Detect Language from Markdown (e.g., cpp)
    is_python = False
    match = re.match(r'(\w+)', raw_output)
    if match:
        lang = match.group(1).lower()
        if lang in ['python', 'py']:
            is_python = True

    # 2. Strip Markdown tags
    code = re.sub(r'\w*\n?', '', raw_output)
    code = re.sub(r'```', '', code)
    code = code.strip()

    # 3. THE FLATTENER (Fixes the Staircase Bug)
    if not is_python:
        # Regex Explanation:
        # (?m) -> Multiline mode (makes ^ match start of lines)
        # ^\s+ -> Matches one or more whitespace characters at start of line
        # Replacement -> Empty string (Delete them)
        code = re.sub(r'(?m)^\s+', '', code)

    # 4. Trailing Brace Safety (Phase 1 Logic)
    # If not Python, we often need to strip the final brace to avoid duplication
    if not is_python and code.endswith('}'):
        code = code[:-1]

    return code

INSTRUCTION

Please implement this updated sanitize_code function. This regex r'(?m)^\s+' is the key—it ensures that int n = arr.size(); is sent to the keyboard as just int n... without any spaces before it, letting the IDE place it correctly.