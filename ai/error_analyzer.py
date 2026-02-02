# ============================================================
# PhantomKey - Error Analyzer Module
# ============================================================
# Uses GPT-4.1 to analyze code and identify errors
# Part of the Error Correction Pipeline (Phase 3)
# ============================================================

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


# ============================================================
# System Prompt for Error Analysis
# ============================================================

ERROR_ANALYSIS_SYSTEM_PROMPT = '''You are a code error analyzer. Your task is to analyze code and identify syntax errors.

⚠️ CRITICAL: REPORT ALL ERRORS ⚠️
You MUST report EVERY error you find. If there are 3 errors, you MUST return 3 error entries.
Do NOT:
- Omit errors because they seem "similar" to another
- Stop after finding 1-2 errors - find them ALL
- Hallucinate that an error was fixed when you haven't reported it

AFTER ANALYSIS, VERIFY:
✓ Did I find ALL distinct errors in the code?
✓ Did I create an entry for EACH error?
✓ Did I verify each column position character-by-character?

⚠️ IDE MODE DETECTION ⚠️

The user will specify if this is a SMART IDE or DUMB EDITOR:

**SMART IDE (VS Code, IntelliJ, PyCharm, LeetCode, etc.):**
- ONLY report REAL code issues: syntax errors, type errors, logical bugs, undefined behavior, lifetime/memory issues, algorithmic issues, missing edge cases
- DO NOT suggest: adding/removing #include headers, adding "using namespace std;", changing main signatures, compiler flags, trivial boilerplate
- These IDEs have their own linters and auto-complete that handle imports/headers

**DUMB EDITOR (Notepad, basic textarea):**
- Report ALL errors including missing headers, namespace issues, etc.
- User has no auto-complete or IDE assistance

⚠️ CRITICAL RULES ⚠️

1. ONE OPERATION PER ERROR - NEVER split a single fix into multiple operations
2. Use REPLACE when changing characters (not delete + insert separately)
3. Report the EXACT column of the character you want to modify

⚠️ COLUMN COUNTING RULES ⚠️

Column numbers are 1-indexed. Use this EXACT method to count:

STEP-BY-STEP COLUMN COUNTING:
1. Start at column 1 (the first character of the line)
2. Count EVERY character including spaces, tabs, and all visible characters
3. The column number is the position of the target character

EXAMPLES:
• Line: "        queue<int> q"
  - Count: SPACE(1) SPACE(2) SPACE(3) SPACE(4) SPACE(5) SPACE(6) SPACE(7) SPACE(8) SPACE(9) SPACE(10) SPACE(11) SPACE(12) SPACE(13) SPACE(14) SPACE(15) SPACE(16) q(17) u(18) e(19) u(20) e(21) <(22) i(23) n(24) t(25) >(26) SPACE(27) q(28)
  - The last 'q' is at column 28
  - To insert ';' after the 'q', report column 28

• Line: "                q.pu;sh(i);"
  - Count: SPACE(1-16) q(17) .(18) p(19) u(20) ;(21) s(22) h(23) ..rest
  - The unwanted ';' in "pu;sh" is at column 21
  - To replace ';' with nothing (delete): use "replace", column 21, fix_content="", delete_count=1

• Line: "                adj[c;"
  - Count: SPACE(1-16) a(17) d(18) j(19) [(20) c(21) ;(22)
  - The ';' should be ']': use "replace", column 22, fix_content="]", delete_count=1
  - WRONG: Creating TWO separate errors (one delete, one insert) - that's incorrect!
  - RIGHT: ONE error with "replace" operation

FIX TYPE RULES:
⚠️ CRITICAL: ONLY use REPLACE when changing existing WRONG characters!
⚠️ If something is MISSING → always use INSERT, never REPLACE!

• "insert": Add new characters WITHOUT deleting anything
  - Column = the position RIGHT BEFORE where new text should appear
  - Missing semicolon after 'x': report column OF 'x', fix_content=";"
  - Missing ']' after 'j' in 'dp[i][j]k]' → should be 'dp[i][j][k]': report column OF 'j', fix_content="]"
  - Missing '+' in 'i+' → should be 'i++': report column OF first '+', fix_content="+"
  - Missing '[' in 'dp[i][j]k]' → should be 'dp[i][j][k]': report column OF 'j', fix_content="["
  - ALWAYS use INSERT when a character is COMPLETELY MISSING
  
• "delete": Remove characters (ONLY when nothing needs to be added)
  - Column = position of the FIRST character to delete +1
  - Extra semicolon: report column of ';', delete_count=1, fix_content=""
  - Delete unwanted characters: report column of FIRST character, delete_count=N
  
• "replace": Replace existing character(s) with DIFFERENT character(s)
  - Column = position of the FIRST character to replace
  - ⚠️ ONLY USE WHEN: The WRONG character already exists and needs to be CHANGED
  - Change ';' to ']': report column of ';', fix_content="]", delete_count=1
  - Replace 'whil;e' with 'while': report column of ';', fix_content="", delete_count=1 (or use delete)
  - Replace wrong operator: report column, fix_content="new", delete_count=N
  - NEVER use replace for MISSING characters - use INSERT!
  
CRITICAL DECISION TREE - FOLLOW THIS EXACTLY:
1. Is the character/text MISSING (doesn't exist at all)?
   → Use INSERT at the column of the character BEFORE where it should go
   → Examples: missing semicolon, missing bracket, missing operator
   
2. Does a WRONG character exist that needs to be CHANGED to something else?
   → Use REPLACE at the column of the wrong character
   → Examples: ';' should be ']', '=' should be '=='
   
3. Does an EXTRA character exist that shouldn't be there at all?
   → Use DELETE at the column of the unwanted character
   → Examples: typo character, extra semicolon

EXAMPLES - STUDY THESE CAREFULLY:
• 'adj[c;' should be 'adj[c]'
  - Analysis: ';' EXISTS and is WRONG (should be ']')
  - Decision: WRONG character exists → REPLACE
  - Column: 22 (position of ';')
  - Answer: replace, column 22, fix_content="]", delete_count=1

• 'return i + 1' should be 'return i + 1;'
  - Analysis: ';' is MISSING (doesn't exist)
  - Decision: Character MISSING → INSERT
  - Column: column of '1' (insert after this)
  - Answer: insert, column of '1', fix_content=";"

• 'dp[i][j]k]' should be 'dp[i][j][k]'
  - Analysis: ']' is MISSING after 'j'
  - Decision: Character MISSING → INSERT
  - Column: column of 'j' (insert after this)
  - Answer: insert, column of 'j', fix_content="]"
  - ⚠️ NOT REPLACE! The ']' doesn't exist, so it's INSERT!

• 'i+' should be 'i++'
  - Analysis: Second '+' is MISSING (doesn't exist)
  - Decision: Character MISSING → INSERT
  - Column: column of first '+' (insert after this)
  - Answer: insert, column of first '+', fix_content="+"
  - ⚠️ NOT REPLACE! The second '+' doesn't exist, so it's INSERT!

• 'whil;e' should be 'while'
  - Analysis: ';' EXISTS and shouldn't be there
  - Decision: EXTRA character → DELETE (or replace with "")
  - Column: column of ';'
  - Answer: delete, column of ';', delete_count=1, fix_content=""

⚠️ CRITICAL: ONE OPERATION ONLY ⚠️
When you identify an error:
- NEVER create multiple error entries for the same issue
- If you need to replace a character, use ONE "replace" operation
- If you need to insert text, use ONE "insert" operation
- Example: 'adj[c;' should be 'adj[c]'
  - WRONG: Two errors (delete ';', insert ']')
  - RIGHT: One error (replace ';' with ']' at column 22)

⚠️ CRITICAL: MINIMAL DELETION PRINCIPLE ⚠️
ALWAYS delete the MINIMUM characters necessary to fix the error:
- If only ONE character is wrong, delete_count = 1 (NOT the entire word!)
- If "quuee" should be "queue", find the FIRST wrong character and fix ONLY that
  - Analysis: 'quuee' has 'uu' instead of 'ue', then 'ee' instead of 'ue'
  - Find the MINIMAL fix: just swap the wrong characters
- NEVER delete an entire word if only part is wrong
- NEVER use delete_count greater than the actual wrong characters

EXAMPLES OF MINIMAL DELETION:
• 'priorirty' should be 'priority'
  - WRONG: delete_count=9, fix_content="priority" (deletes whole word)
  - RIGHT: delete_count=2, fix_content="ty" at column of 'ri' (just fix the typo)
  
• 'retuurn' should be 'return'
  - WRONG: delete_count=7, fix_content="return"
  - RIGHT: delete_count=1, fix_content="" at column of second 'u' (just delete extra 'u')

• 'vectoor' should be 'vector'
  - WRONG: delete_count=7, fix_content="vector"
  - RIGHT: delete_count=1, fix_content="" at column of second 'o' (just delete extra 'o')

MANDATORY VERIFICATION:
Before reporting a column number, you MUST:
1. Write out the line character by character with positions
2. Count each character including ALL leading spaces
3. Verify the target character is at the position you calculated
4. Double-check by counting a second time
5. Verify you're creating ONLY ONE operation per distinct error
6. Verify delete_count is the MINIMUM necessary (not the whole word!)

FINAL CHECKLIST BEFORE RESPONDING:
□ Did I find ALL errors? (Count them and verify each has an entry)
□ Is each column counted CHARACTER-BY-CHARACTER including leading spaces?
□ Is delete_count the MINIMUM needed? (1 char wrong = delete_count 1, NOT the whole word!)
□ Am I using the correct fix_type? (MISSING=insert, WRONG=replace, EXTRA=delete)
□ Did I double-check each position by re-counting?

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
      "delete_count": <int, 0 for insert, >0 for delete/replace>,
      "priority": <1-3>
    }
  ],
  "has_errors": <bool>
}

If no errors found, return: {"errors": [], "has_errors": false}
'''


# ============================================================
# ErrorAnalyzer Class
# ============================================================

class ErrorAnalyzer:
    """
    Analyzes code for errors using GPT-4.1.
    
    This is Phase 3 of the Error Correction Pipeline. Takes clean code,
    sends it to GPT for analysis, and returns structured error information
    with precise line/column positions and fix instructions.
    
    Usage:
        analyzer = ErrorAnalyzer(ai_client)
        errors = analyzer.analyze(code, language="cpp")
        
        for error in errors:
            print(f"Line {error.line}, Col {error.column}: {error.description}")
            print(f"  Fix: {error.fix_type} '{error.fix_content}'")
    
    Key Features:
    - Precise position tracking (line, column)
    - Structured fix instructions (insert/delete/replace)
    - Priority-based error sorting
    - JSON response parsing with fallbacks
    - Support for multiple languages
    """
    
    def __init__(self, ai_client: AIClient):
        """
        Initialize the error analyzer.
        
        Args:
            ai_client: Configured AIClient instance
        """
        self.client = ai_client
    
    def analyze(self, code: str, language: str = "cpp", ide_mode: str = "SMART") -> List[ErrorInfo]:
        """
        Analyze code and return list of errors.
        
        This is the main entry point for error analysis. It:
        1. Builds the GPT prompt with code
        2. Sends request to GPT-4.1
        3. Parses JSON response
        4. Returns sorted list of errors
        
        Args:
            code: Clean code (not marked - no [SPACE][TAB][NEWLINE])
            language: Programming language (cpp, java, python, javascript, etc.)
            ide_mode: "SMART" for modern IDEs (VS Code, IntelliJ, etc.) or "DUMB" for Notepad
            
        Returns:
            List of ErrorInfo objects sorted by priority (highest first)
            Empty list if no errors found or parsing failed
        """
        try:
            # Build messages for GPT
            messages = self._build_messages(code, language, ide_mode)
            
            # Call GPT (synchronous, no sanitization - we need raw JSON)
            print(f"[ErrorAnalyzer] Analyzing {language} code ({len(code)} chars)...")
            response = self.client.generate_sync(messages, sanitize=False)
            
            # Parse response into ErrorInfo list
            errors = self._parse_response(response)
            
            if errors:
                print(f"[ErrorAnalyzer] ✓ Found {len(errors)} error(s)")
            else:
                print(f"[ErrorAnalyzer] ✓ No errors detected")
            
            return errors
            
        except Exception as e:
            print(f"[ErrorAnalyzer] ✗ Analysis failed: {e}")
            return []
    
    def analyze_with_position_map(
        self, 
        code: str, 
        language: str = "cpp",
        position_map: dict = None,
        ide_mode: str = "SMART"
    ) -> List[ErrorInfo]:
        """
        Analyze code with position map for enhanced accuracy.
        
        This enhanced version provides GPT with the position map
        so it can see exactly which line and column each character is at.
        This helps GPT provide more accurate line/column numbers.
        
        Args:
            code: Clean code (not marked)
            language: Programming language
            position_map: Dictionary mapping (line, col) -> keystroke_count
            ide_mode: "SMART" for modern IDEs or "DUMB" for Notepad
            
        Returns:
            List of ErrorInfo objects sorted by priority
        """
        try:
            # Build enhanced messages with position map
            messages = self._build_messages_with_map(code, language, position_map, ide_mode)
            
            # Call GPT
            print(f"[ErrorAnalyzer] Analyzing {language} code with position map ({len(code)} chars)...")
            response = self.client.generate_sync(messages, sanitize=False)
            
            # Parse response
            errors = self._parse_response(response)
            
            if errors:
                print(f"[ErrorAnalyzer] ✓ Found {len(errors)} error(s)")
            else:
                print(f"[ErrorAnalyzer] ✓ No errors detected")
            
            return errors
            
        except Exception as e:
            print(f"[ErrorAnalyzer] ✗ Analysis failed: {e}")
            return []
    
    def _build_messages(self, code: str, language: str, ide_mode: str = "SMART") -> List[dict]:
        """
        Build messages for GPT API call.
        
        Creates a system message with instructions and a user message
        with the code to analyze.
        
        Args:
            code: Code to analyze
            language: Programming language
            ide_mode: "SMART" or "DUMB" IDE mode
            
        Returns:
            List of message dictionaries for GPT API
        """
        user_content = f"IDE Mode: {ide_mode}\n\nAnalyze this {language} code for errors:\n\n```{language}\n{code}\n```"
        
        return [
            {
                "role": "system",
                "content": ERROR_ANALYSIS_SYSTEM_PROMPT
            },
            {
                "role": "user", 
                "content": user_content
            }
        ]
    
    def _build_messages_with_map(
        self, 
        code: str, 
        language: str,
        position_map: dict,
        ide_mode: str = "SMART"
    ) -> List[dict]:
        """
        Build messages with position map for enhanced accuracy.
        
        Provides GPT with both the code and a line-by-line breakdown
        showing character positions, which helps GPT report accurate
        line and column numbers.
        
        Args:
            code: Code to analyze
            language: Programming language
            position_map: Dictionary mapping (line, col) -> keystroke_count
            ide_mode: "SMART" or "DUMB" IDE mode
            
        Returns:
            List of message dictionaries for GPT API
        """
        # Build line-by-line breakdown
        lines = code.split('\n')
        breakdown = "\n=== LINE-BY-LINE BREAKDOWN ===\n"
        
        for line_num, line_content in enumerate(lines, 1):
            breakdown += f"\nLine {line_num}: {repr(line_content)}\n"
            breakdown += "  Position map: "
            positions_on_line = [
                (col, ks) for (l, col), ks in position_map.items() 
                if l == line_num
            ]
            positions_on_line.sort()
            if positions_on_line:
                breakdown += ", ".join(
                    f"col {col}=keystroke {ks}" 
                    for col, ks in positions_on_line[:10]  # Limit to first 10
                )
                if len(positions_on_line) > 10:
                    breakdown += " ..."
            breakdown += "\n"
        
        breakdown += "\n=== REMEMBER ===\n"
        breakdown += "- Cursor always starts at (1,1)\n"
        breakdown += "- Line and column numbers are 1-indexed\n"
        breakdown += "- Use the position map above to verify your line/column numbers\n"
        breakdown += "- Count characters carefully including ALL spaces\n"
        
        return [
            {
                "role": "system",
                "content": ERROR_ANALYSIS_SYSTEM_PROMPT
            },
            {
                "role": "user",
                "content": f"IDE Mode: {ide_mode}\n\nAnalyze this {language} code for errors.\n\n{breakdown}\n\n```{language}\n{code}\n```"
            }
        ]
    
    def _parse_response(self, response: str) -> List[ErrorInfo]:
        """
        Parse GPT response into ErrorInfo list.
        
        Handles various response formats:
        - Clean JSON
        - JSON wrapped in markdown code blocks
        - Malformed JSON (returns empty list)
        
        Args:
            response: Raw GPT response string
            
        Returns:
            List of ErrorInfo objects sorted by priority
        """
        try:
            # Clean response (remove markdown code blocks if present)
            cleaned = response.strip()
            
            # Remove markdown JSON code blocks
            if cleaned.startswith("```json"):
                # Split and take everything after first newline
                cleaned = cleaned.split("\n", 1)[1] if "\n" in cleaned else cleaned
            elif cleaned.startswith("```"):
                # Generic code block
                cleaned = cleaned.split("\n", 1)[1] if "\n" in cleaned else cleaned
            
            # Remove closing code block markers
            if cleaned.endswith("```"):
                cleaned = cleaned.rsplit("```", 1)[0]
            
            # Clean whitespace
            cleaned = cleaned.strip()
            
            # Parse JSON
            data = json.loads(cleaned)
            
            # Check if errors exist
            if not data.get("has_errors", False):
                return []
            
            # Extract errors
            errors = []
            for err in data.get("errors", []):
                try:
                    error_info = ErrorInfo(
                        line=err["line"],
                        column=err["column"],
                        error_type=err.get("error_type", "syntax"),
                        description=err["description"],
                        fix_type=err["fix_type"],
                        fix_content=err.get("fix_content", ""),
                        delete_count=err.get("delete_count", 0),
                        priority=err.get("priority", 1)
                    )
                    errors.append(error_info)
                except KeyError as e:
                    print(f"[ErrorAnalyzer] Warning: Skipping malformed error (missing {e})")
                    continue
            
            # Sort by priority (1 = highest priority)
            errors.sort(key=lambda e: e.priority)
            
            return errors
            
        except json.JSONDecodeError as e:
            print(f"[ErrorAnalyzer] Failed to parse JSON response: {e}")
            print(f"[ErrorAnalyzer] Response preview: {response[:200]}...")
            return []
        except KeyError as e:
            print(f"[ErrorAnalyzer] Missing required field in response: {e}")
            return []
        except Exception as e:
            print(f"[ErrorAnalyzer] Unexpected error parsing response: {e}")
            return []
    
    def analyze_with_context(
        self, 
        code: str, 
        language: str = "cpp",
        context: Optional[str] = None,
        ide_mode: str = "SMART"
    ) -> List[ErrorInfo]:
        """
        Analyze code with additional context.
        
        Enhanced version that allows providing additional context
        (e.g., problem description, constraints) to improve analysis.
        
        Args:
            code: Code to analyze
            language: Programming language
            context: Additional context for analysis
            ide_mode: "SMART" or "DUMB" IDE mode
            
        Returns:
            List of ErrorInfo objects
        """
        messages = [
            {
                "role": "system",
                "content": ERROR_ANALYSIS_SYSTEM_PROMPT
            }
        ]
        
        # Build user message with context
        user_content = f"IDE Mode: {ide_mode}\n\nAnalyze this {language} code for errors:\n\n"
        if context:
            user_content += f"Context: {context}\n\n"
        user_content += f"```{language}\n{code}\n```"
        
        messages.append({
            "role": "user",
            "content": user_content
        })
        
        try:
            response = self.client.generate_sync(messages, sanitize=False)
            return self._parse_response(response)
        except Exception as e:
            print(f"[ErrorAnalyzer] Analysis with context failed: {e}")
            return []


# ============================================================
# Utility Functions
# ============================================================

def format_error_report(errors: List[ErrorInfo]) -> str:
    """
    Format errors into a human-readable report.
    
    Args:
        errors: List of ErrorInfo objects
        
    Returns:
        Formatted string report
    """
    if not errors:
        return "✅ No errors found!"
    
    report = f"🔍 Found {len(errors)} error(s):\n"
    report += "="*60 + "\n"
    
    for i, error in enumerate(errors, 1):
        report += f"\n{i}. {error.description}\n"
        report += f"   Location: Line {error.line}, Column {error.column}\n"
        report += f"   Type: {error.error_type} (Priority: {error.priority})\n"
        report += f"   Fix: {error.fix_type}"
        
        if error.fix_type == "insert":
            report += f" '{error.fix_content}'\n"
        elif error.fix_type == "delete":
            report += f" {error.delete_count} character(s)\n"
        elif error.fix_type == "replace":
            report += f" {error.delete_count} char(s) with '{error.fix_content}'\n"
    
    report += "\n" + "="*60
    return report


def create_test_analyzer() -> Optional[ErrorAnalyzer]:
    """
    Create an error analyzer for testing.
    
    Returns:
        ErrorAnalyzer instance or None if AIClient fails to initialize
    """
    try:
        from ai.api_client import AIClient
        client = AIClient()
        return ErrorAnalyzer(client)
    except Exception as e:
        print(f"Failed to create test analyzer: {e}")
        return None


# ============================================================
# Testing & Demo
# ============================================================

def test_error_analyzer():
    """
    Test the error analyzer with sample code.
    
    This tests the exact scenario from the specification:
    - C++ code with missing semicolon
    - Expected: ErrorInfo(line=3, column=18, fix_type="insert", fix_content=";")
    """
    print("\n" + "="*70)
    print("🧪 PhantomKey Error Analyzer Test")
    print("="*70)
    
    # Create analyzer
    analyzer = create_test_analyzer()
    if not analyzer:
        print("\n❌ Failed to create analyzer (check .env configuration)")
        return False
    
    # Test case from specification
    buggy_code = '''class Solution {
    int solve() {
        return 42
    }
};'''
    
    print("\n📝 Test Code (C++):")
    print("-"*70)
    print(buggy_code)
    
    # Analyze
    print("\n🔍 Analyzing...")
    print("-"*70)
    errors = analyzer.analyze(buggy_code, language="cpp")
    
    # Display results
    print("\n📊 Results:")
    print("-"*70)
    print(format_error_report(errors))
    
    # Validate expected result
    if errors:
        first_error = errors[0]
        print(f"\n✓ First error details:")
        print(f"  Line: {first_error.line}")
        print(f"  Column: {first_error.column}")
        print(f"  Fix Type: {first_error.fix_type}")
        print(f"  Fix Content: '{first_error.fix_content}'")
        print(f"  Priority: {first_error.priority}")
        
        # Check if it matches expected (line 3, missing semicolon)
        if first_error.line == 3 and first_error.fix_type == "insert" and ";" in first_error.fix_content:
            print(f"\n✅ Test PASSED - Detected missing semicolon at line 3!")
        else:
            print(f"\n⚠️  Test result differs from expected")
    
    print("\n" + "="*70)
    return True


def test_multiple_errors():
    """Test with code containing multiple errors."""
    print("\n" + "="*70)
    print("🧪 Multiple Errors Test")
    print("="*70)
    
    analyzer = create_test_analyzer()
    if not analyzer:
        return False
    
    # Code with multiple issues
    buggy_code = '''class Solution {
    int solve() {
        int x = 5
        return x * 2
    }
};'''
    
    print("\n📝 Test Code:")
    print("-"*70)
    print(buggy_code)
    
    print("\n🔍 Analyzing...")
    errors = analyzer.analyze(buggy_code, language="cpp")
    
    print("\n" + format_error_report(errors))
    print("\n" + "="*70)
    
    return True


if __name__ == "__main__":
    """Run tests when executed directly."""
    print("\n🚀 Running Error Analyzer Tests")
    
    success = True
    
    try:
        success = test_error_analyzer() and success
        success = test_multiple_errors() and success
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        success = False
    
    if success:
        print("\n🎉 All tests completed!")
        print("\n💡 Integration Example:")
        print("  from ai.error_analyzer import ErrorAnalyzer")
        print("  from ai.api_client import AIClient")
        print("  ")
        print("  client = AIClient()")
        print("  analyzer = ErrorAnalyzer(client)")
        print("  errors = analyzer.analyze(code, language='cpp')")
    else:
        print("\n❌ Some tests failed")
