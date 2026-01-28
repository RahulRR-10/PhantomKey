# PhantomKey Error Correction Pipeline

## Implementation Plan v1.0

---

## Overview

A new hotkey-triggered pipeline (`Ctrl+Alt+\`) that:
1. Extracts code from web editor with whitespace markers
2. Analyzes code for errors using GPT-4.1
3. Navigates to error location from (1,1)
4. Applies the fix (insert/delete/replace)

**Key Principle:** Completely isolated from existing code generation pipeline.

---

## Architecture

```
User presses Ctrl+Alt+\
         ↓
┌─────────────────────────────────────────────────┐
│  STAGE 1: Code Extraction                       │
│  - Auto-switch to coding platform tab           │
│  - Extract code via Monaco/CodeMirror/Ace       │
│  - Output: marked_code with [SPACE][TAB][NEWLINE]│
└─────────────┬───────────────────────────────────┘
              │
              ▼
┌─────────────────────────────────────────────────┐
│  STAGE 2: Position Mapping                      │
│  - Parse marked_code → clean_code               │
│  - Build (line, col) → keystroke_count map      │
│  - Preserves exact whitespace positions         │
└─────────────┬───────────────────────────────────┘
              │
              ▼
┌─────────────────────────────────────────────────┐
│  STAGE 3: GPT-4.1 Error Analysis                │
│  Input: clean_code (readable by GPT)            │
│  Output: error positions + fix instructions     │
└─────────────┬───────────────────────────────────┘
              │
              ▼
┌─────────────────────────────────────────────────┐
│  STAGE 4: Navigation Calculation                │
│  - Translate (line, col) → keystroke count      │
│  - Account for all [SPACE][TAB][NEWLINE]        │
└─────────────┬───────────────────────────────────┘
              │
              ▼
┌─────────────────────────────────────────────────┐
│  STAGE 5: Fix Execution                         │
│  - Ctrl+Home → go to (1,1)                      │
│  - [RIGHT] × N → navigate to error              │
│  - Apply fix (type/delete)                      │
└─────────────────────────────────────────────────┘
```

---

## Phase 1: Code Extractor Module

### File: `utils/code_extractor.py`

**Source:** Adapted from existing standalone script (Code Extractor v4)

```python
"""
PhantomKey - Code Extractor Module
Extracts code from web editors with whitespace markers.
"""

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
import time
from typing import Optional, Tuple
from dataclasses import dataclass


@dataclass
class ExtractionResult:
    """Result of code extraction."""
    success: bool
    marked_code: str           # Code with [SPACE][TAB][NEWLINE] markers
    original_code: str         # Raw code without markers
    method_used: str           # Monaco/CodeMirror/Ace/etc.
    platform: str              # leetcode/gfg/etc.
    error: Optional[str]       # Error message if failed


class CodeExtractor:
    """
    Extracts code from web-based IDEs using Selenium.
    
    Supported Platforms:
    - LeetCode (Monaco)
    - GeeksforGeeks (CodeMirror)
    - HackerRank (CodeMirror)
    - CodePen, JSFiddle, etc.
    """
    
    SUPPORTED_PLATFORMS = [
        'leetcode', 'geeksforgeeks', 'codepen', 
        'jsfiddle', 'repl.it', 'codesandbox', 'hackerrank'
    ]
    
    def __init__(self, port: int = 9222):
        self.port = port
        self.driver: Optional[webdriver.Chrome] = None
    
    def connect(self) -> bool:
        """Connect to Chrome via remote debugging."""
        ...
    
    def find_coding_tab(self) -> Optional[str]:
        """Find and switch to coding platform tab."""
        ...
    
    def extract(self, countdown: int = 3) -> ExtractionResult:
        """
        Main extraction method.
        
        Returns:
            ExtractionResult with marked_code and original_code
        """
        ...
    
    def _extract_monaco(self) -> Optional[str]:
        """Extract from Monaco Editor (LeetCode)."""
        ...
    
    def _extract_codemirror(self) -> Optional[str]:
        """Extract from CodeMirror (GFG, HackerRank)."""
        ...
    
    def _extract_ace(self) -> Optional[str]:
        """Extract from Ace Editor."""
        ...
    
    def _add_markers(self, code: str) -> str:
        """
        Add whitespace markers to code.
        
        ' '  → [SPACE]
        '\t' → [TAB]
        '\n' → [NEWLINE]
        """
        processed = ""
        for char in code:
            if char == '\t':
                processed += "[TAB]"
            elif char == ' ':
                processed += "[SPACE]"
            elif char == '\n':
                processed += "[NEWLINE]\n"
            else:
                processed += char
        return processed
```

### Testing Phase 1:
```bash
python -c "from utils.code_extractor import CodeExtractor; c = CodeExtractor(); print(c.extract())"
```

---

## Phase 2: Position Mapper Module

### File: `utils/position_mapper.py`

```python
"""
PhantomKey - Position Mapper Module
Maps between clean code positions and keystroke counts.
"""

from typing import Dict, Tuple, Optional
from dataclasses import dataclass


@dataclass
class Position:
    """Position in code."""
    line: int      # 1-indexed
    column: int    # 1-indexed


@dataclass 
class PositionMapping:
    """Complete mapping data."""
    clean_code: str
    marked_code: str
    position_map: Dict[Tuple[int, int], int]  # (line, col) → keystroke_count


class PositionMapper:
    """
    Maps clean code positions to keystroke counts in marked code.
    
    Critical for accurate navigation that preserves whitespace.
    
    Example:
        marked = "class[SPACE]Solution[SPACE]{[NEWLINE]..."
        mapper = PositionMapper(marked)
        
        # GPT says error at line 3, column 18
        keystrokes = mapper.get_keystroke_count(3, 18)
        # Returns: 57 (exact keystrokes from start)
    """
    
    def __init__(self, marked_code: str):
        self.marked_code = marked_code
        self.clean_code = self._convert_to_clean(marked_code)
        self.position_map = self._build_position_map()
    
    def _convert_to_clean(self, marked: str) -> str:
        """
        Convert marked code to clean code for GPT.
        
        [SPACE]   → ' '
        [TAB]     → '\t'
        [NEWLINE] → '\n'
        """
        clean = marked.replace('[SPACE]', ' ')
        clean = clean.replace('[TAB]', '\t')
        clean = clean.replace('[NEWLINE]\n', '\n')  # Remove visual newline
        clean = clean.replace('[NEWLINE]', '\n')    # Fallback
        return clean
    
    def _build_position_map(self) -> Dict[Tuple[int, int], int]:
        """
        Build mapping: (clean_line, clean_col) → keystroke_count
        
        Iterates through marked_code character by character,
        tracking both the clean position and keystroke count.
        """
        position_map = {}
        keystroke_count = 0
        clean_line = 1
        clean_col = 1
        
        i = 0
        while i < len(self.marked_code):
            # Record current position
            position_map[(clean_line, clean_col)] = keystroke_count
            
            # Check for markers (order matters - check longest first)
            if self.marked_code[i:].startswith('[NEWLINE]\n'):
                # [NEWLINE] followed by visual newline
                keystroke_count += 1  # One keystroke for newline
                clean_line += 1
                clean_col = 1
                i += 10  # len('[NEWLINE]\n')
            elif self.marked_code[i:].startswith('[NEWLINE]'):
                keystroke_count += 1
                clean_line += 1
                clean_col = 1
                i += 9  # len('[NEWLINE]')
            elif self.marked_code[i:].startswith('[SPACE]'):
                keystroke_count += 1
                clean_col += 1
                i += 7  # len('[SPACE]')
            elif self.marked_code[i:].startswith('[TAB]'):
                keystroke_count += 1
                clean_col += 1  # Tab counts as 1 column in editor
                i += 5  # len('[TAB]')
            elif self.marked_code[i] == '\n':
                # Visual newline (after [NEWLINE]) - skip
                i += 1
            else:
                # Regular character
                keystroke_count += 1
                clean_col += 1
                i += 1
        
        # Record final position
        position_map[(clean_line, clean_col)] = keystroke_count
        
        return position_map
    
    def get_keystroke_count(self, line: int, column: int) -> int:
        """
        Get keystroke count to reach (line, column) in clean code.
        
        Args:
            line: 1-indexed line number
            column: 1-indexed column number
            
        Returns:
            Number of keystrokes from (1,1) to reach position
        """
        # Exact match
        if (line, column) in self.position_map:
            return self.position_map[(line, column)]
        
        # Find closest position on same line
        for col in range(column, 0, -1):
            if (line, col) in self.position_map:
                return self.position_map[(line, col)] + (column - col)
        
        # Fallback: return end of previous line + offset
        if line > 1:
            prev_line_end = max(
                col for (l, col) in self.position_map if l == line - 1
            )
            return self.position_map[(line - 1, prev_line_end)] + column
        
        return 0
    
    def get_clean_code(self) -> str:
        """Get clean code for GPT analysis."""
        return self.clean_code
    
    def get_total_keystrokes(self) -> int:
        """Get total keystroke count for entire code."""
        return max(self.position_map.values()) if self.position_map else 0
```

### Testing Phase 2:
```python
# Test case
marked = "class[SPACE]Solution[SPACE]{[NEWLINE]\n[SPACE][SPACE]int[SPACE]x;[NEWLINE]\n}"
mapper = PositionMapper(marked)

print(mapper.get_clean_code())
# Output: "class Solution {\n  int x;\n}"

print(mapper.get_keystroke_count(2, 3))  
# Output: keystroke count to reach line 2, col 3
```

---

## Phase 3: Error Analyzer Module

### File: `ai/error_analyzer.py`

```python
"""
PhantomKey - Error Analyzer Module
Uses GPT-4.1 to analyze code and identify errors.
"""

import json
from typing import List, Optional
from dataclasses import dataclass
from ai.api_client import AIClient


@dataclass
class ErrorInfo:
    """Information about a detected error."""
    line: int                  # 1-indexed line number
    column: int                # 1-indexed column number
    error_type: str            # "syntax", "logic", "style"
    description: str           # Human-readable description
    fix_type: str              # "insert", "delete", "replace"
    fix_content: str           # Content to insert/replace
    delete_count: int          # Characters to delete (for delete/replace)
    priority: int              # 1 (critical) to 3 (minor)


ERROR_ANALYSIS_SYSTEM_PROMPT = '''You are a code error analyzer. Your task is to analyze code and identify ALL syntax errors.

RULES:
1. Report errors in order of priority (most critical first)
2. Be PRECISE about line and column numbers (1-indexed)
3. Column number should point to EXACT position where fix is needed
4. For "insert" - column is where to insert
5. For "delete" - column is start of deletion
6. For "replace" - column is start, delete_count is how many chars to remove

OUTPUT FORMAT (JSON only, no explanation):
{
  "errors": [
    {
      "line": <int>,
      "column": <int>,
      "error_type": "syntax|logic|style",
      "description": "<brief description>",
      "fix_type": "insert|delete|replace",
      "fix_content": "<content to insert/replace, empty for delete>",
      "delete_count": <int, 0 for insert>,
      "priority": <1-3>
    }
  ],
  "has_errors": <bool>
}

If no errors found, return: {"errors": [], "has_errors": false}
'''


class ErrorAnalyzer:
    """
    Analyzes code for errors using GPT-4.1.
    
    Usage:
        analyzer = ErrorAnalyzer(ai_client)
        errors = analyzer.analyze(code, language="cpp")
        
        for error in errors:
            print(f"Line {error.line}, Col {error.column}: {error.description}")
    """
    
    def __init__(self, ai_client: AIClient):
        self.client = ai_client
    
    def analyze(self, code: str, language: str = "cpp") -> List[ErrorInfo]:
        """
        Analyze code and return list of errors.
        
        Args:
            code: Clean code (not marked)
            language: Programming language (cpp, java, python, etc.)
            
        Returns:
            List of ErrorInfo objects sorted by priority
        """
        messages = self._build_messages(code, language)
        response = self.client.generate_sync(messages)
        return self._parse_response(response)
    
    def _build_messages(self, code: str, language: str) -> List[dict]:
        """Build messages for GPT API call."""
        return [
            {
                "role": "system",
                "content": ERROR_ANALYSIS_SYSTEM_PROMPT
            },
            {
                "role": "user", 
                "content": f"Analyze this {language} code for errors:\n\n```{language}\n{code}\n```"
            }
        ]
    
    def _parse_response(self, response: str) -> List[ErrorInfo]:
        """Parse GPT response into ErrorInfo list."""
        try:
            # Clean response (remove markdown code blocks if present)
            cleaned = response.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[1]
            if cleaned.endswith("```"):
                cleaned = cleaned.rsplit("```", 1)[0]
            
            data = json.loads(cleaned)
            
            if not data.get("has_errors", False):
                return []
            
            errors = []
            for err in data.get("errors", []):
                errors.append(ErrorInfo(
                    line=err["line"],
                    column=err["column"],
                    error_type=err.get("error_type", "syntax"),
                    description=err["description"],
                    fix_type=err["fix_type"],
                    fix_content=err.get("fix_content", ""),
                    delete_count=err.get("delete_count", 0),
                    priority=err.get("priority", 1)
                ))
            
            # Sort by priority
            errors.sort(key=lambda e: e.priority)
            return errors
            
        except (json.JSONDecodeError, KeyError) as e:
            print(f"[ErrorAnalyzer] Failed to parse response: {e}")
            return []
```

### Testing Phase 3:
```python
# Test with deliberate error
code = '''class Solution {
    int solve() {
        return 42
    }
};'''

analyzer = ErrorAnalyzer(ai_client)
errors = analyzer.analyze(code, "cpp")
# Expected: ErrorInfo(line=3, column=18, fix_type="insert", fix_content=";")
```

---

## Phase 4: Error Corrector Orchestrator

### File: `core/error_corrector.py`

```python
"""
PhantomKey - Error Corrector Module
Orchestrates the complete error correction pipeline.
"""

import time
from typing import Optional, List
from dataclasses import dataclass

from utils.code_extractor import CodeExtractor, ExtractionResult
from utils.position_mapper import PositionMapper
from ai.error_analyzer import ErrorAnalyzer, ErrorInfo
from ai.api_client import AIClient
from utils.input_injector import (
    send_virtual_key, send_unicode_char, 
    send_key_combo, send_backspace
)
from config import VK_HOME, VK_RIGHT, VK_DELETE, VK_CONTROL


@dataclass
class CorrectionResult:
    """Result of error correction attempt."""
    success: bool
    errors_found: int
    errors_fixed: int
    message: str


class ErrorCorrector:
    """
    Main orchestrator for error correction pipeline.
    
    Pipeline:
    1. Extract code from web editor (with markers)
    2. Map positions (marked → clean → keystroke counts)
    3. Analyze with GPT-4.1
    4. Navigate to error location
    5. Apply fix
    
    Usage:
        corrector = ErrorCorrector(ai_client, port=9222)
        result = corrector.run()
        print(f"Fixed {result.errors_fixed} errors")
    """
    
    def __init__(
        self, 
        ai_client: AIClient,
        port: int = 9222,
        countdown: int = 3
    ):
        self.ai_client = ai_client
        self.extractor = CodeExtractor(port=port)
        self.analyzer = ErrorAnalyzer(ai_client)
        self.countdown = countdown
    
    def run(self) -> CorrectionResult:
        """
        Execute the complete error correction pipeline.
        
        Returns:
            CorrectionResult with status and counts
        """
        print("\n" + "="*60)
        print("🔧 PhantomKey Error Corrector")
        print("="*60)
        
        # Stage 1: Extract code
        print("\n[1/5] Extracting code from editor...")
        extraction = self.extractor.extract(countdown=self.countdown)
        
        if not extraction.success:
            return CorrectionResult(
                success=False,
                errors_found=0,
                errors_fixed=0,
                message=f"Extraction failed: {extraction.error}"
            )
        
        print(f"  ✓ Extracted {len(extraction.original_code)} chars via {extraction.method_used}")
        
        # Stage 2: Build position map
        print("\n[2/5] Building position map...")
        mapper = PositionMapper(extraction.marked_code)
        clean_code = mapper.get_clean_code()
        print(f"  ✓ Mapped {mapper.get_total_keystrokes()} keystroke positions")
        
        # Stage 3: Analyze errors
        print("\n[3/5] Analyzing code with GPT-4.1...")
        language = self._detect_language(clean_code, extraction.platform)
        errors = self.analyzer.analyze(clean_code, language)
        
        if not errors:
            return CorrectionResult(
                success=True,
                errors_found=0,
                errors_fixed=0,
                message="No errors detected!"
            )
        
        print(f"  ✓ Found {len(errors)} error(s)")
        for i, err in enumerate(errors, 1):
            print(f"    {i}. Line {err.line}, Col {err.column}: {err.description}")
        
        # Stage 4 & 5: Fix errors (one at a time for now)
        print("\n[4/5] Navigating to error location...")
        error = errors[0]  # Fix highest priority error first
        
        keystroke_count = mapper.get_keystroke_count(error.line, error.column)
        print(f"  ✓ Target: Line {error.line}, Col {error.column}")
        print(f"  ✓ Keystrokes from (1,1): {keystroke_count}")
        
        # Execute navigation
        print("\n[5/5] Applying fix...")
        self._navigate_and_fix(keystroke_count, error)
        
        return CorrectionResult(
            success=True,
            errors_found=len(errors),
            errors_fixed=1,
            message=f"Fixed: {error.description}"
        )
    
    def _navigate_and_fix(self, keystroke_count: int, error: ErrorInfo):
        """
        Navigate to position and apply fix.
        
        1. Ctrl+Home → go to (1,1)
        2. Right arrow × N → reach error position
        3. Apply fix based on fix_type
        """
        # Go to start of document
        print("  → Pressing Ctrl+Home...")
        send_key_combo([VK_CONTROL], VK_HOME)
        time.sleep(0.1)
        
        # Navigate to error position
        print(f"  → Pressing Right Arrow × {keystroke_count}...")
        for _ in range(keystroke_count):
            send_virtual_key(VK_RIGHT)
            time.sleep(0.01)  # Small delay for stability
        
        time.sleep(0.1)
        
        # Apply fix
        if error.fix_type == "insert":
            print(f"  → Inserting: '{error.fix_content}'")
            for char in error.fix_content:
                send_unicode_char(char)
                time.sleep(0.02)
                
        elif error.fix_type == "delete":
            print(f"  → Deleting {error.delete_count} char(s)")
            for _ in range(error.delete_count):
                send_virtual_key(VK_DELETE)
                time.sleep(0.02)
                
        elif error.fix_type == "replace":
            print(f"  → Replacing {error.delete_count} char(s) with '{error.fix_content}'")
            for _ in range(error.delete_count):
                send_virtual_key(VK_DELETE)
                time.sleep(0.02)
            for char in error.fix_content:
                send_unicode_char(char)
                time.sleep(0.02)
        
        print("  ✓ Fix applied!")
    
    def _detect_language(self, code: str, platform: str) -> str:
        """Detect programming language from code or platform."""
        # Platform-based hints
        if 'leetcode' in platform.lower():
            if 'class Solution' in code:
                if 'public:' in code:
                    return 'cpp'
                elif 'public class' in code:
                    return 'java'
                else:
                    return 'python'
        
        # Code-based detection
        if '#include' in code or 'std::' in code:
            return 'cpp'
        if 'public static void main' in code:
            return 'java'
        if 'def ' in code and ':' in code:
            return 'python'
        if 'function ' in code or '=>' in code:
            return 'javascript'
        
        return 'cpp'  # Default
```

---

## Phase 5: Configuration Updates

### File: `config.py` (ADDITIONS ONLY)

```python
# ============================================================
# Error Correction Pipeline Constants (ADD AT END)
# ============================================================

# Backslash key for Ctrl+Alt+\ hotkey
VK_OEM_5 = 0xDC

# Additional keys for navigation
VK_DELETE = 0x2E

# Error correction settings
ERROR_CORRECTION_COUNTDOWN = 3     # Seconds before extraction
ERROR_CORRECTION_PORT = 9222       # Chrome debugging port
```

---

## Phase 6: Hotkey Integration

### File: `core/hotkey_manager.py` (ADD CONSTANT)

```python
# Hotkey IDs (ADD after existing IDs)
HOTKEY_ERROR_CORRECT = 4
```

### File: `core/control_protocol.py` (ADDITIONS)

```python
# ADD import at top
from config import VK_OEM_5

# ADD new handler setter (after existing setters)
def set_error_correct_handler(self, handler: Callable[[], None]) -> None:
    """Set handler for Ctrl+Alt+\ (error correction)."""
    self._on_error_correct = handler

# ADD in start() method, after existing hotkey registrations
self.hotkey_manager.register(
    HotkeyManager.HOTKEY_ERROR_CORRECT,
    MOD_CONTROL | MOD_ALT,
    VK_OEM_5,
    self._handle_error_correct
)

# ADD handler method
def _handle_error_correct(self) -> None:
    """Handle Ctrl+Alt+\ keypress."""
    if self._on_error_correct:
        self._on_error_correct()
```

---

## Phase 7: Main Integration

### File: `main.py` (ADDITIONS)

```python
# ADD import
from core.error_corrector import ErrorCorrector

# ADD in __init__, after existing component initialization
print("\n[6/6] Initializing Error Corrector...")
self.error_corrector = ErrorCorrector(
    ai_client=self.ai_client,
    port=9222,
    countdown=3
)
print("  ✓ Error Corrector ready")

# ADD handler method
def _handle_error_correct(self):
    """Handle Ctrl+Alt+\ - Run error correction pipeline."""
    print("\n🔧 Error correction triggered!")
    result = self.error_corrector.run()
    print(f"\n{'✓' if result.success else '✗'} {result.message}")

# ADD in start() method, after existing handler registrations
self.control_protocol.set_error_correct_handler(self._handle_error_correct)

# UPDATE controls documentation in docstring
# Controls:
#   Ctrl+Alt+[    - Capture screenshot (add to evidence)
#   Ctrl+Alt+]    - Deploy AI solution (send to AI → inject code)
#   Ctrl+Alt+\    - Error correction (extract → analyze → fix)  ← NEW
#   Mouse Click   - Pause for manual typing
#   Ctrl+Shift+K  - Kill switch (emergency stop)
```

---

## Phase 8: Testing

### File: `tests/test_error_corrector.py`

```python
"""
Tests for Error Correction Pipeline
"""

import unittest
from utils.position_mapper import PositionMapper
from ai.error_analyzer import ErrorAnalyzer, ErrorInfo


class TestPositionMapper(unittest.TestCase):
    """Test position mapping accuracy."""
    
    def test_simple_mapping(self):
        marked = "hello[SPACE]world[NEWLINE]\n"
        mapper = PositionMapper(marked)
        
        self.assertEqual(mapper.get_clean_code(), "hello world\n")
        self.assertEqual(mapper.get_keystroke_count(1, 1), 0)  # Start
        self.assertEqual(mapper.get_keystroke_count(1, 6), 5)  # After 'hello'
        self.assertEqual(mapper.get_keystroke_count(1, 7), 6)  # After space
    
    def test_multiline_mapping(self):
        marked = "line1[NEWLINE]\nline2[NEWLINE]\n"
        mapper = PositionMapper(marked)
        
        self.assertEqual(mapper.get_keystroke_count(2, 1), 6)  # Start of line 2
    
    def test_tabs_and_spaces(self):
        marked = "[TAB]x[SPACE]=[SPACE]1[NEWLINE]\n"
        mapper = PositionMapper(marked)
        
        self.assertEqual(mapper.get_keystroke_count(1, 1), 0)   # Tab position
        self.assertEqual(mapper.get_keystroke_count(1, 2), 1)   # 'x' position
        self.assertEqual(mapper.get_keystroke_count(1, 5), 4)   # '1' position


class TestErrorAnalyzerParsing(unittest.TestCase):
    """Test error response parsing."""
    
    def test_parse_valid_response(self):
        response = '''
        {
            "errors": [
                {
                    "line": 3,
                    "column": 18,
                    "error_type": "syntax",
                    "description": "missing semicolon",
                    "fix_type": "insert",
                    "fix_content": ";",
                    "delete_count": 0,
                    "priority": 1
                }
            ],
            "has_errors": true
        }
        '''
        
        analyzer = ErrorAnalyzer(None)  # Client not needed for parsing
        errors = analyzer._parse_response(response)
        
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0].line, 3)
        self.assertEqual(errors[0].column, 18)
        self.assertEqual(errors[0].fix_type, "insert")
        self.assertEqual(errors[0].fix_content, ";")


if __name__ == "__main__":
    unittest.main()
```

### Manual Test Checklist

- [ ] Ctrl+Alt+[ still captures screenshots
- [ ] Ctrl+Alt+] still deploys code  
- [ ] Mouse click still pauses GhostHand
- [ ] Ctrl+Shift+K still kills everything
- [ ] Ctrl+Alt+\ runs error correction (NEW)
- [ ] Error correction extracts code correctly
- [ ] Error correction navigates to correct position
- [ ] Error correction applies fix correctly

---

## File Summary

### New Files (Create)
| File | Lines (est.) | Purpose |
|------|--------------|---------|
| `utils/code_extractor.py` | ~250 | Selenium code extraction |
| `utils/position_mapper.py` | ~150 | Position mapping |
| `ai/error_analyzer.py` | ~150 | GPT-4.1 error analysis |
| `core/error_corrector.py` | ~200 | Pipeline orchestrator |
| `tests/test_error_corrector.py` | ~100 | Unit tests |

### Modified Files (Minimal Changes)
| File | Changes | Impact |
|------|---------|--------|
| `config.py` | +5 lines | Add constants |
| `core/hotkey_manager.py` | +1 line | Add hotkey ID |
| `core/control_protocol.py` | +20 lines | Add handler |
| `main.py` | +15 lines | Wire integration |

### Unchanged Files
- `core/ghost_hand.py`
- `core/stealth_capture.py`
- `core/context_brain.py`
- `ai/api_client.py`
- `ai/prompt_engine.py`
- `utils/input_injector.py`
- All other existing files

---

## Implementation Order

| Phase | Description | Dependencies |
|-------|-------------|--------------|
| 1 | Create `code_extractor.py` | None |
| 2 | Create `position_mapper.py` | None |
| 3 | Create `error_analyzer.py` | `api_client.py` (existing) |
| 4 | Create `error_corrector.py` | Phases 1-3 |
| 5 | Update `config.py` | None |
| 6 | Update hotkey files | Phase 5 |
| 7 | Update `main.py` | Phases 4, 6 |
| 8 | Testing | All phases |

---

## Usage

After implementation:

```bash
# Start Chrome with debugging
chrome.exe --remote-debugging-port=9222

# Run PhantomKey
python main.py

# On coding platform:
# 1. Write code with errors
# 2. Press Ctrl+Alt+\
# 3. Wait for extraction countdown
# 4. Watch as error is automatically fixed!
```
