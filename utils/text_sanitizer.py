# ============================================================
# PhantomKey v6.0 - Text Sanitizer Module
# ============================================================
# Cleans raw LLM output into injectable code.
# Removes Markdown formatting, line numbers, and handles
# common IDE auto-complete conflicts.
# ============================================================

import re
from typing import Optional


def sanitize_code(raw_output: str) -> str:
    """
    Cleans raw LLM output into executable code.
    Removes Markdown, line numbers, and handles IDE auto-complete conflicts.
    
    Args:
        raw_output: Raw text from LLM API response
        
    Returns:
        Clean code string ready for injection
    """
    if not raw_output:
        return ""
    
    code = raw_output
    
    # 1. Remove Markdown code fences (e.g., ```python, ```cpp, ```)
    # Handle fences with language identifiers
    code = re.sub(r'```\w*\n?', '', code)
    code = re.sub(r'```', '', code)
    
    # 2. Remove inline code backticks (single backticks)
    # Only remove if at start/end of the entire output
    code = code.strip('`')
    
    # 3. Remove Line Numbers (e.g., "1. ", "12)", " 1. ", "  42: ")
    # Match digit(s) followed by dot, parenthesis, or colon at start of line
    code = re.sub(r'^\s*\d+[\.\)\:]\s*', '', code, flags=re.MULTILINE)
    
    # 4. Remove common LLM explanation prefixes
    prefixes_pattern = r'^(?:Here\'?s?\s+(?:the\s+)?(?:code|solution|answer|implementation)[:\s]*\n?)'
    code = re.sub(prefixes_pattern, '', code, flags=re.IGNORECASE)
    
    # 5. Remove trailing explanation/comments that LLMs sometimes add
    trailing_pattern = r'\n\n(?:This\s+(?:code|solution|function)|Explanation|Note|The\s+above)[^\n]*$'
    code = re.sub(trailing_pattern, '', code, flags=re.IGNORECASE | re.DOTALL)
    
    # 6. Trim leading/trailing whitespace
    code = code.strip()
    
    return code


def sanitize_code_aggressive(raw_output: str, amputate_trailing_brace: bool = False) -> str:
    """
    More aggressive sanitization for problematic LLM outputs.
    
    Args:
        raw_output: Raw text from LLM API response
        amputate_trailing_brace: Remove trailing '}' for IDE compatibility
        
    Returns:
        Clean code string ready for injection
    """
    code = sanitize_code(raw_output)
    
    # Remove HTML tags (some LLMs include these)
    code = re.sub(r'<[^>]+>', '', code)
    
    # Remove ANSI escape codes
    code = re.sub(r'\x1b\[[0-9;]*m', '', code)
    
    # Normalize line endings to LF
    code = code.replace('\r\n', '\n').replace('\r', '\n')
    
    # Remove multiple consecutive blank lines (keep max 2)
    code = re.sub(r'\n{3,}', '\n\n', code)
    
    # Trailing brace amputation (optional)
    if amputate_trailing_brace and code.endswith('}'):
        code = code[:-1]
    
    return code


def extract_code_block(raw_output: str, language: Optional[str] = None) -> str:
    """
    Extract code from a Markdown code block.
    
    Args:
        raw_output: Raw text from LLM API response
        language: Optional language hint (e.g., 'python', 'cpp')
        
    Returns:
        Extracted code string
    """
    if not raw_output:
        return ""
    
    # Try to find a code block with specific language
    if language:
        pattern = rf'```{language}\n?(.*?)```'
        match = re.search(pattern, raw_output, re.DOTALL | re.IGNORECASE)
        if match:
            return match.group(1).strip()
    
    # Try to find any code block
    pattern = r'```\w*\n?(.*?)```'
    match = re.search(pattern, raw_output, re.DOTALL)
    if match:
        return match.group(1).strip()
    
    # No code block found, sanitize the whole thing
    return sanitize_code(raw_output)


def normalize_indentation(code: str, use_spaces: bool = True, indent_size: int = 4) -> str:
    """
    Normalize indentation in code.
    
    Args:
        code: Code string to normalize
        use_spaces: True for spaces, False for tabs
        indent_size: Number of spaces per indent level
        
    Returns:
        Code with normalized indentation
    """
    if not code:
        return ""
    
    lines = code.split('\n')
    normalized_lines = []
    
    for line in lines:
        if not line.strip():
            normalized_lines.append(line)
            continue
        
        # Count leading whitespace
        stripped = line.lstrip()
        leading = line[:len(line) - len(stripped)]
        
        # Convert tabs to spaces for counting
        tab_count = leading.count('\t')
        space_count = leading.count(' ')
        
        # Calculate indent level
        total_spaces = (tab_count * indent_size) + space_count
        indent_level = total_spaces // indent_size
        
        # Reconstruct with normalized indentation
        if use_spaces:
            new_leading = ' ' * (indent_level * indent_size)
        else:
            new_leading = '\t' * indent_level
        
        normalized_lines.append(new_leading + stripped)
    
    return '\n'.join(normalized_lines)
