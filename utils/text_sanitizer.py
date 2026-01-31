# ============================================================
# PhantomKey v6.0 - Text Sanitizer Module
# ============================================================
# Cleans raw LLM output into injectable code.
# Removes Markdown formatting, line numbers, and handles
# common IDE auto-complete conflicts.
#
# CRITICAL: Double Indentation Bug Fix
# ------------------------------------
# Modern IDEs auto-indent after newlines, but LLM output also
# includes indentation. When combined = double indentation.
#
# Solution:
# - Non-Python: Flatten code (strip all leading whitespace per line)
# - Python: Keep indentation unless "Smart IDE" is detected
# ============================================================

import re
from typing import Optional, Tuple


def sanitize_code(raw_output: str) -> str:
    """
    Cleans raw LLM output into executable code.
    Removes Markdown, line numbers, and handles IDE auto-complete conflicts.
    Preserves navigation markers (\\x1D) for Smart Closure Protocol.
    
    Args:
        raw_output: Raw text from LLM API response
        
    Returns:
        Clean code string ready for injection
    """
    if not raw_output:
        return ""
    
    # Preserve navigation markers by temporarily replacing them
    NAVIGATION_MARKER = '\x1D'
    TEMP_MARKER = '<<<NAV_MARKER>>>'
    code = raw_output.replace(NAVIGATION_MARKER, TEMP_MARKER)
    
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
    
    # Restore navigation markers
    code = code.replace(TEMP_MARKER, NAVIGATION_MARKER)
    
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


# ============================================================
# Language-Specific Indentation Logic (Double Indentation Fix)
# ============================================================

# Languages that use braces {} and benefit from flattening
BRACE_LANGUAGES = {
    'c', 'cpp', 'c++', 'cxx', 'cc', 'h', 'hpp',  # C/C++
    'java',                                        # Java
    'javascript', 'js', 'jsx', 'ts', 'typescript', 'tsx',  # JavaScript/TypeScript
    'csharp', 'cs', 'c#',                         # C#
    'go', 'golang',                               # Go
    'rust', 'rs',                                 # Rust
    'swift',                                      # Swift
    'kotlin', 'kt',                               # Kotlin
    'scala',                                      # Scala
    'php',                                        # PHP
    'dart',                                       # Dart
    'objective-c', 'objc', 'm',                   # Objective-C
}

# Python and other whitespace-sensitive languages
WHITESPACE_SENSITIVE_LANGUAGES = {
    'python', 'py',
    'yaml', 'yml',
    'makefile', 'make',
    'haskell', 'hs',
    'coffeescript', 'coffee',
}


def detect_language(code: str) -> Optional[str]:
    """
    Attempt to detect the programming language from code patterns.
    
    Args:
        code: Code string to analyze
        
    Returns:
        Detected language name or None
    """
    if not code:
        return None
    
    # Check for Python indicators
    if re.search(r'\bdef\s+\w+\s*\(', code) or re.search(r'\bclass\s+\w+\s*[:\(]', code):
        if 'self' in code or re.search(r':\s*$', code, re.MULTILINE):
            return 'python'
    
    # Check for Java/C#/Kotlin class patterns
    if re.search(r'\b(public|private|protected)\s+(class|static|void|int|String)', code):
        if 'System.out.println' in code or 'public static void main' in code:
            return 'java'
        if 'Console.WriteLine' in code or 'namespace' in code:
            return 'csharp'
    
    # Check for JavaScript/TypeScript
    if re.search(r'\b(const|let|var)\s+\w+\s*=', code) or 'function ' in code:
        if re.search(r':\s*(string|number|boolean|any)\b', code):
            return 'typescript'
        return 'javascript'
    
    # Check for C++ indicators
    if '#include' in code or 'std::' in code or 'cout' in code or 'cin' in code:
        return 'cpp'
    
    # Check for C indicators
    if '#include' in code and ('printf' in code or 'scanf' in code):
        return 'c'
    
    # Check for Go
    if 'package ' in code and ('func ' in code or 'import ' in code):
        return 'go'
    
    # Check for Rust
    if 'fn ' in code and ('let mut' in code or '-> ' in code or 'impl ' in code):
        return 'rust'
    
    # Default: assume brace-based language if we see braces
    if '{' in code and '}' in code:
        return 'unknown_brace'
    
    return None


def flatten_indentation(code: str) -> str:
    """
    Flatten code by removing all leading whitespace from every line.
    Preserves newlines so code structure stays vertical.
    Preserves navigation markers (\\x1D) for Smart Closure Protocol.
    
    Used for brace-based languages (C++, Java, JS, etc.) where
    IDE auto-indent will handle cursor positioning.
    
    Args:
        code: Code string with indentation
        
    Returns:
        Flattened code with no leading whitespace per line
    """
    if not code:
        return ""
    
    # Preserve navigation markers by temporarily replacing them
    NAVIGATION_MARKER = '\x1D'
    TEMP_MARKER = '<<<NAV_MARKER>>>'
    code = code.replace(NAVIGATION_MARKER, TEMP_MARKER)
    
    lines = code.split('\n')
    flattened_lines = []
    
    for line in lines:
        # Strip leading whitespace, keep trailing (rare but possible)
        stripped = line.lstrip()
        flattened_lines.append(stripped)
    
    result = '\n'.join(flattened_lines)
    
    # Restore navigation markers
    result = result.replace(TEMP_MARKER, NAVIGATION_MARKER)
    
    return result


def sanitize_for_ide(
    code: str,
    language: Optional[str] = None,
    smart_ide: bool = True,
    flatten_braces: bool = True
) -> str:
    """
    Sanitize code for IDE injection, handling the double-indentation bug.
    
    The Double Indentation Problem:
    - IDE auto-indents after newline (e.g., 4 spaces after '{')
    - LLM output also includes indentation (e.g., 4 spaces)
    - Result: 8 spaces instead of 4 (double indentation)
    
    Solution:
    - For brace languages (C++, Java, JS): Flatten code (strip leading whitespace)
    - For Python with Smart IDE: Flatten code (IDE handles indentation)
    - For Python with Dumb Editor: Keep full indentation
    
    Args:
        code: Raw code from LLM (already sanitized of markdown)
        language: Programming language (auto-detected if None)
        smart_ide: True if IDE handles auto-indentation (VS Code, PyCharm, etc.)
        flatten_braces: Whether to flatten brace-based languages
        
    Returns:
        Code ready for buffer injection
    """
    if not code:
        return ""
    
    # First, apply standard sanitization
    code = sanitize_code(code)
    
    # Normalize tabs to spaces
    code = code.replace('\t', '    ')
    
    # Auto-detect language if not specified
    if language is None:
        language = detect_language(code)
    
    # Normalize language name
    if language:
        language = language.lower().strip()
    
    # Determine if this is a whitespace-sensitive language
    is_whitespace_sensitive = language in WHITESPACE_SENSITIVE_LANGUAGES
    is_brace_language = language in BRACE_LANGUAGES or language == 'unknown_brace'
    
    # Apply flattening logic
    if is_brace_language and flatten_braces:
        # Case 1: Brace-based languages - always flatten
        # IDE will auto-indent after { and newlines
        return flatten_indentation(code)
    
    elif is_whitespace_sensitive:
        # Case 2: Python/YAML etc - indentation matters!
        if smart_ide:
            # Smart IDE (VS Code, PyCharm, LeetCode) - flatten
            # The IDE will auto-indent after ':' and newlines
            return flatten_indentation(code)
        else:
            # Dumb editor (Notepad, basic textarea) - keep indentation
            # User needs the explicit spaces
            return code
    
    else:
        # Unknown language - assume brace-based, flatten to be safe
        if flatten_braces:
            return flatten_indentation(code)
        return code


def parse_ide_hint(llm_response: str) -> Tuple[str, bool]:
    """
    Parse LLM response for IDE detection hint.
    
    The LLM can include a hint like:
    - [SMART_IDE] or [IDE:SMART] - VS Code, PyCharm, etc.
    - [DUMB_EDITOR] or [IDE:DUMB] - Notepad, basic textarea
    
    Args:
        llm_response: Raw LLM response that may contain hint
        
    Returns:
        Tuple of (cleaned_code, is_smart_ide)
    """
    is_smart_ide = True  # Default assumption
    code = llm_response
    
    # Check for smart IDE hints
    smart_patterns = [
        r'\[SMART_IDE\]',
        r'\[IDE:SMART\]',
        r'\[AUTO_INDENT\]',
        r'\[VSCODE\]',
        r'\[PYCHARM\]',
        r'\[LEETCODE\]',
    ]
    
    # Check for dumb editor hints
    dumb_patterns = [
        r'\[DUMB_EDITOR\]',
        r'\[IDE:DUMB\]',
        r'\[NO_AUTO_INDENT\]',
        r'\[NOTEPAD\]',
        r'\[PLAIN_TEXT\]',
    ]
    
    for pattern in smart_patterns:
        if re.search(pattern, code, re.IGNORECASE):
            is_smart_ide = True
            code = re.sub(pattern, '', code, flags=re.IGNORECASE)
            break
    
    for pattern in dumb_patterns:
        if re.search(pattern, code, re.IGNORECASE):
            is_smart_ide = False
            code = re.sub(pattern, '', code, flags=re.IGNORECASE)
            break
    
    return code.strip(), is_smart_ide


# ============================================================
# Smart Closure Protocol - Brace to Navigation Conversion
# ============================================================

def convert_braces_to_navigation(code: str, smart_ide: bool = True) -> str:
    """
    Convert closing braces to navigation markers for Smart IDEs.
    
    In Smart IDEs (VS Code, LeetCode, PyCharm, etc.), typing `{` auto-generates `}`.
    If we also type `}`, we get `}}` (syntax error).
    
    This function:
    1. Tracks brace depth as it processes the code
    2. Replaces each `}` that closes an auto-generated brace with `[ACTION:STEP_OVER]`
    3. Handles `};` (class/struct endings) correctly
    
    The key insight: Every `{` we type causes the IDE to auto-generate a `}`.
    So every `}` in our code should be replaced with a navigation action.
    
    Args:
        code: Code string (may or may not have [ACTION:STEP_OVER] tokens already)
        smart_ide: If True, convert braces. If False, return code unchanged.
        
    Returns:
        Code with `}` replaced by `[ACTION:STEP_OVER]` for Smart IDEs
    """
    if not smart_ide:
        return code
    
    # If the code already has [ACTION:STEP_OVER] tokens, the AI followed instructions
    # In that case, we don't need to convert anything
    if '[ACTION:STEP_OVER]' in code:
        return code
    
    STEP_OVER_TOKEN = '[ACTION:STEP_OVER]'
    result = []
    i = 0
    
    # Track if we're inside a string or character literal
    in_string = False
    in_char = False
    string_char = None
    escape_next = False
    
    # Track if we're inside a comment
    in_line_comment = False
    in_block_comment = False
    
    while i < len(code):
        char = code[i]
        
        # Handle escape sequences
        if escape_next:
            result.append(char)
            escape_next = False
            i += 1
            continue
        
        if char == '\\' and (in_string or in_char):
            result.append(char)
            escape_next = True
            i += 1
            continue
        
        # Handle newlines (reset line comment)
        if char == '\n':
            in_line_comment = False
            result.append(char)
            i += 1
            continue
        
        # Skip processing if in comment
        if in_line_comment:
            result.append(char)
            i += 1
            continue
        
        if in_block_comment:
            result.append(char)
            # Check for end of block comment
            if char == '*' and i + 1 < len(code) and code[i + 1] == '/':
                result.append('/')
                in_block_comment = False
                i += 2
                continue
            i += 1
            continue
        
        # Check for start of comments
        if char == '/' and i + 1 < len(code):
            next_char = code[i + 1]
            if next_char == '/' and not in_string and not in_char:
                in_line_comment = True
                result.append(char)
                i += 1
                continue
            elif next_char == '*' and not in_string and not in_char:
                in_block_comment = True
                result.append(char)
                i += 1
                continue
        
        # Handle string literals
        if char == '"' and not in_char:
            if in_string and string_char == '"':
                in_string = False
                string_char = None
            elif not in_string:
                in_string = True
                string_char = '"'
            result.append(char)
            i += 1
            continue
        
        # Handle character literals
        if char == "'" and not in_string:
            if in_char:
                in_char = False
            else:
                in_char = True
            result.append(char)
            i += 1
            continue
        
        # Skip braces inside strings/chars
        if in_string or in_char:
            result.append(char)
            i += 1
            continue
        
        # Handle opening brace - keep as is (IDE will auto-generate closing)
        if char == '{':
            result.append(char)
            i += 1
            continue
        
        # Handle closing brace - convert to navigation
        if char == '}':
            # Check if followed by semicolon (class/struct ending)
            if i + 1 < len(code) and code[i + 1] == ';':
                result.append(STEP_OVER_TOKEN + ';')
                i += 2  # Skip both } and ;
                continue
            else:
                result.append(STEP_OVER_TOKEN)
                i += 1
                continue
        
        # All other characters - keep as is
        result.append(char)
        i += 1
    
    return ''.join(result)
