# ============================================================
# PhantomKey - Error Corrector Module
# ============================================================
# Orchestrates the complete error correction pipeline
# Phase 4 of the Error Correction Pipeline
# ============================================================

import time
from typing import Optional, List
from dataclasses import dataclass

from utils.code_extractor import CodeExtractor, ExtractionResult
from utils.position_mapper import PositionMapper
from ai.error_analyzer import ErrorAnalyzer, ErrorInfo
from ai.api_client import AIClient
from utils.input_injector import (
    send_virtual_key, send_unicode_char, send_backspace
)
from config import VK_HOME, VK_RIGHT, VK_DOWN, VK_CONTROL


@dataclass
class CorrectionResult:
    """Result of error correction attempt."""
    success: bool
    errors_found: int
    errors_fixed: int
    message: str


class ErrorCorrector:
    r"""
    Main orchestrator for error correction pipeline.
    
    Pipeline Stages:
    1. Extract code from web editor (with whitespace markers)
    2. Map positions (marked → clean → keystroke counts)
    3. Analyze with GPT-4.1 (find errors and fix instructions)
    4. Navigate to error location from (1,1)
    5. Apply fix (insert/delete/replace)
    
    This module combines Phases 1-3 into a complete workflow triggered
    by the Ctrl+Alt+\ hotkey.
    
    Usage:
        corrector = ErrorCorrector(ai_client, port=9222)
        result = corrector.run()
        print(f"Fixed {result.errors_fixed} errors")
    
    Key Features:
    - Fully automatic error detection and correction
    - Preserves exact whitespace through marker system
    - Handles syntax, logic, and style errors
    - Priority-based error fixing (most critical first)
    - Precise navigation using keystroke counting
    """
    
    def __init__(
        self, 
        ai_client: AIClient,
        port: int = 9222,
        countdown: int = 3
    ):
        """
        Initialize the Error Corrector.
        
        Args:
            ai_client: Initialized AIClient for GPT-4.1 access
            port: Chrome remote debugging port (default: 9222)
            countdown: Seconds before code extraction (default: 3)
        """
        self.ai_client = ai_client
        self.extractor = CodeExtractor(port=port)
        self.analyzer = ErrorAnalyzer(ai_client)
        self.countdown = countdown
    
    def run(self) -> CorrectionResult:
        r"""
        Execute the complete error correction pipeline.
        
        This is the main entry point called when Ctrl+Alt+\ is pressed.
        Performs all 5 stages of the pipeline in sequence.
        
        Returns:
            CorrectionResult with success status, error counts, and message
        """
        print("\n" + "="*60)
        print("PhantomKey Error Corrector")
        print("="*60)
        
        # ========================================
        # Stage 1: Extract code from web editor
        # ========================================
        print("\n[1/5] Extracting code from editor...")
        extraction = self.extractor.extract(countdown=self.countdown)
        
        if not extraction.success:
            return CorrectionResult(
                success=False,
                errors_found=0,
                errors_fixed=0,
                message=f"Extraction failed: {extraction.error}"
            )
        
        print(f"  [OK] Extracted {len(extraction.original_code)} chars via {extraction.method_used}")
        print(f"  [OK] Platform: {extraction.platform}")
        
        # ========================================
        # Stage 2: Build position map
        # ========================================
        print("\n[2/5] Building position map...")
        mapper = PositionMapper(extraction.marked_code)
        clean_code = mapper.get_clean_code()
        total_keystrokes = mapper.get_total_keystrokes()
        print(f"  [OK] Mapped {total_keystrokes} keystroke positions")
        print(f"  [OK] Clean code: {len(clean_code)} chars")
        
        # Print position map for debugging
        print("\n  📊 Position Map (first 50 entries):")
        print("  " + "="*58)
        print(f"  {'(Line, Col)':<15} {'Keystrokes':<12} {'Character':<20}")
        print("  " + "-"*58)
        clean_lines = clean_code.split('\n')
        count = 0
        for (line, col), keystrokes in sorted(mapper.position_map.items()):
            if count >= 50:
                print(f"  ... (showing first 50 of {len(mapper.position_map)} entries)")
                break
            # Get the character at this position
            if line <= len(clean_lines):
                line_content = clean_lines[line - 1]
                if col <= len(line_content):
                    char = line_content[col - 1] if col > 0 else ''
                    char_repr = repr(char) if char else '<start>'
                elif col == len(line_content) + 1:
                    char_repr = '<eol>'
                else:
                    char_repr = '<invalid>'
            else:
                char_repr = '<eof>'
            print(f"  ({line:3d}, {col:3d})     {keystrokes:4d}         {char_repr}")
            count += 1
        print("  " + "="*58)
        
        # ========================================
        # Stage 3: Analyze errors with GPT-4.1
        # ========================================
        print("\n[3/5] Analyzing code with GPT-4.1...")
        language = self._detect_language(clean_code, extraction.platform)
        print(f"  [OK] Detected language: {language}")
        
        # Pass position map to analyzer for better error detection
        errors = self.analyzer.analyze_with_position_map(clean_code, language, mapper.position_map)
        
        if not errors:
            return CorrectionResult(
                success=True,
                errors_found=0,
                errors_fixed=0,
                message="No errors detected! Code looks good."
            )
        
        print(f"  [OK] Found {len(errors)} error(s)")
        for i, err in enumerate(errors, 1):
            print(f"    {i}. Line {err.line}, Col {err.column}: {err.description}")
            print(f"       Fix: {err.fix_type} '{err.fix_content}'")
        
        # ========================================
        # Stage 4: Calculate navigation path
        # ========================================
        print("\n[4/5] Navigating to error location...")
        error = errors[0]  # Fix highest priority error first
        
        # Validate error position
        clean_lines = clean_code.split('\n')
        if error.line > len(clean_lines):
            return CorrectionResult(
                success=False,
                errors_found=len(errors),
                errors_fixed=0,
                message=f"[ERROR] GPT reported invalid line {error.line} (code has {len(clean_lines)} lines)"
            )
        
        target_line = clean_lines[error.line - 1]
        target_line_length = len(target_line)
        
        # For insert: column can be at most line_length + 1 (append at end)
        # For delete/replace: column must be <= line_length
        max_valid_column = target_line_length + 1 if error.fix_type == "insert" else target_line_length
        
        if error.column > max_valid_column:
            print(f"  [WARNING] GPT reported column {error.column}")
            print(f"  [WARNING] Line {error.line} has only {target_line_length} characters")
            print(f"  [WARNING] Line content: '{target_line}'")
            print(f"  [WARNING] This suggests GPT miscounted - capping to valid range")
            error.column = min(error.column, max_valid_column)
        
        # Show context for verification
        print(f"  [OK] Target: Line {error.line}, Col {error.column}")
        print(f"    Line content: '{target_line}'")
        if len(target_line) < 80:
            # Show column indicator
            indicator = ' ' * (error.column - 1) + '^'
            print(f"    Position:      {indicator}")
        
        # Show position map entries for the target line
        print(f"\n  🔍 Position Map for Line {error.line}:")
        print("  " + "="*60)
        line_positions = [
            (col, ks) for (l, col), ks in mapper.position_map.items()
            if l == error.line
        ]
        line_positions.sort()
        
        # Show positions around the target column
        print(f"  {'Column':<10} {'Keystroke':<12} {'Character':<20}")
        print("  " + "-"*60)
        for col, ks in line_positions:
            if col >= max(1, error.column - 5) and col <= error.column + 5:
                char = target_line[col - 1] if col <= len(target_line) else '<eol>'
                char_repr = repr(char) if char != '<eol>' else '<eol>'
                marker = "  <-- TARGET" if col == error.column else ""
                print(f"  {col:<10} {ks:<12} {char_repr:<20}{marker}")
        print("  " + "="*60)
        
        # Get navigation plan to reach the error position
        # Note: Column N means cursor is BEFORE the Nth character
        # For insert: we want cursor AFTER the character, so use column+1
        # For delete/replace: we want cursor AT the character, so use column as-is
        print(f"\n  📍 Navigation Calculation:")
        print(f"    Error type: {error.fix_type}")
        print(f"    Reported position: Line {error.line}, Col {error.column}")
        
        if error.fix_type == "insert":
            lookup_line = error.line
            lookup_col = error.column + 1
            print(f"    For INSERT: need cursor AFTER col {error.column}")
            print(f"    Target position: ({lookup_line}, {lookup_col})")
        elif error.fix_type == "replace":
            lookup_line = error.line
            lookup_col = error.column + error.delete_count
            print(f"    For REPLACE: need cursor AFTER last character (col {error.column} + {error.delete_count} chars)")
            print(f"    Target position: ({lookup_line}, {lookup_col})")
        elif error.fix_type == "delete":
            lookup_line = error.line
            lookup_col = error.column + error.delete_count
            print(f"    For DELETE: need cursor AFTER last character (col {error.column} + {error.delete_count} chars)")
            print(f"    Target position: ({lookup_line}, {lookup_col})")
        else:
            lookup_line = error.line
            lookup_col = error.column
            print(f"    For {error.fix_type.upper()}: need cursor AT col {error.column}")
            print(f"    Target position: ({lookup_line}, {lookup_col})")
        
        # Get navigation plan
        nav_plan = mapper.get_navigation_plan(lookup_line, lookup_col)
        
        print(f"\n  🗺️  Navigation Plan:")
        print(f"    Step 1: Ctrl+Home (go to 1,1)")
        print(f"    Step 2: Down Arrow x {nav_plan['down_presses']} (reach line {lookup_line})")
        if nav_plan['use_home']:
            print(f"    Step 3: Home key (jump to col {nav_plan['first_non_ws_col']} - first non-space)")
            print(f"            Line has {nav_plan['first_non_ws_col'] - 1} leading spaces - skipped by Home")
        else:
            print(f"    Step 3: (no Home needed - line has no leading whitespace)")
        print(f"    Step 4: Right Arrow x {nav_plan['right_presses']} (reach col {lookup_col})")
        print(f"\n    Total keystrokes: {nav_plan['total_keystrokes']}")
        print(f"  [OK] Navigation plan ready")
        
        # ========================================
        # Stage 5: Navigate and apply fix
        # ========================================
        print("\n[5/5] Applying fix...")
        self._navigate_and_fix_with_plan(nav_plan, error)
        
        return CorrectionResult(
            success=True,
            errors_found=len(errors),
            errors_fixed=1,
            message=f"Fixed: {error.description}"
        )
    
    def _navigate_and_fix_with_plan(self, nav_plan: dict, error: ErrorInfo) -> None:
        """
        Navigate to error position using navigation plan and apply fix.
        
        Navigation Strategy:
        1. Ctrl+Home → go to (1,1) - start of document
        2. Down Arrow × N → reach target line
        3. Home key → jump to first non-whitespace character (skip leading spaces)
        4. Right Arrow × M → reach exact column
        5. Apply fix based on fix_type (insert/delete/replace)
        
        Args:
            nav_plan: Navigation plan from PositionMapper.get_navigation_plan()
            error: ErrorInfo object with fix instructions
        """
        # Step 1: Go to start of document
        print("  > Step 1: Pressing Ctrl+Home...")
        send_virtual_key(VK_CONTROL, press=True, release=False)
        send_virtual_key(VK_HOME, press=True, release=True)
        send_virtual_key(VK_CONTROL, press=False, release=True)
        time.sleep(0.1)
        
        # Step 2: Navigate to target line with Down arrows
        if nav_plan['down_presses'] > 0:
            print(f"  > Step 2: Pressing Down Arrow x {nav_plan['down_presses']}...")
            for i in range(nav_plan['down_presses']):
                send_virtual_key(VK_DOWN)
                time.sleep(0.01)
            time.sleep(0.1)
        else:
            print("  > Step 2: (already on line 1)")
        
        # Step 3: Use Home key to skip leading whitespace
        if nav_plan['use_home']:
            print(f"  > Step 3: Pressing Home (jump to first non-space)...")
            send_virtual_key(VK_HOME)
            time.sleep(0.1)
        else:
            print("  > Step 3: (no Home needed)")
        
        # Step 4: Navigate to exact column with Right arrows
        if nav_plan['right_presses'] > 0:
            print(f"  > Step 4: Pressing Right Arrow x {nav_plan['right_presses']}...")
            for i in range(nav_plan['right_presses']):
                send_virtual_key(VK_RIGHT)
                time.sleep(0.01)
                
                # Progress indicator for long navigation
                if nav_plan['right_presses'] > 50 and i % 20 == 0 and i > 0:
                    print(f"    ... {i}/{nav_plan['right_presses']}")
            time.sleep(0.1)
        else:
            print("  > Step 4: (already at target column)")
        
        time.sleep(0.1)
        
        # Ensure window focus with a small click or pause
        print("\\n  ⏸️  Pausing for window focus (1 second)...")
        time.sleep(1.0)
        
        # Step 5: Apply fix based on type
        print(f"\\n  🔧 Applying Fix:")
        if error.fix_type == "insert":
            # For insert: cursor should be AFTER the position specified
            print(f"    Fix type: INSERT")
            print(f"    Content to insert: '{error.fix_content}'")
            print(f"    Character by character:")
            for i, char in enumerate(error.fix_content):
                print(f"      [{i+1}] Sending: {repr(char)}")
                result = send_unicode_char(char)
                if not result:
                    print(f"        ⚠️  WARNING: send_unicode_char returned False")
                time.sleep(0.03)
            print(f"    ✓ Inserted {len(error.fix_content)} character(s)")
                
        elif error.fix_type == "delete":
            # Delete specified number of characters
            print(f"    Fix type: DELETE")
            print(f"    Characters to delete: {error.delete_count}")
            send_backspace(error.delete_count)
            print(f"    ✓ Deleted {error.delete_count} character(s)")
                
        elif error.fix_type == "replace":
            # Delete old content and insert new content
            print(f"    Fix type: REPLACE")
            print(f"    Deleting: {error.delete_count} char(s)")
            send_backspace(error.delete_count)
            time.sleep(0.05)
            print(f"    Inserting: '{error.fix_content}'")
            for char in error.fix_content:
                send_unicode_char(char)
                time.sleep(0.03)
            print(f"    ✓ Replaced {error.delete_count} with {len(error.fix_content)} character(s)")
        
        print("  [OK] Fix applied!")
    
    def _detect_language(self, code: str, platform: str) -> str:
        """
        Detect programming language from code or platform.
        
        Uses heuristics based on:
        1. Platform-specific patterns (e.g., LeetCode uses "class Solution")
        2. Language-specific syntax (#include, public class, def, etc.)
        
        Args:
            code: Clean code to analyze
            platform: Platform name (leetcode, geeksforgeeks, etc.)
            
        Returns:
            Language identifier (cpp, java, python, javascript, etc.)
        """
        # Platform-based hints
        if 'leetcode' in platform.lower():
            if 'class Solution' in code:
                if 'public:' in code or 'private:' in code:
                    return 'cpp'
                elif 'public class' in code:
                    return 'java'
                else:
                    return 'python'
        
        # Code-based detection
        if '#include' in code or 'std::' in code or 'cout' in code:
            return 'cpp'
        if 'public static void main' in code or 'System.out' in code:
            return 'java'
        if 'def ' in code and ':' in code and ('self' in code or 'return' in code):
            return 'python'
        if 'function ' in code or '=>' in code or 'const ' in code:
            return 'javascript'
        if 'console.log' in code or 'var ' in code:
            return 'javascript'
        
        # Default fallback
        return 'cpp'


# ============================================================
# Module Testing
# ============================================================

if __name__ == "__main__":
    """
    Quick test to verify imports and class structure.
    Full integration testing requires running Chrome and PhantomKey.
    """
    print("ErrorCorrector Module Test")
    print("=" * 60)
    
    # Test imports
    print("\n[OK] All imports successful")
    
    # Test dataclass
    result = CorrectionResult(
        success=True,
        errors_found=1,
        errors_fixed=1,
        message="Test"
    )
    print(f"[OK] CorrectionResult dataclass works: {result.success}")
    
    # Test class instantiation (without AI client)
    print("\nNote: Full ErrorCorrector requires AIClient initialization")
    print("Use with main.py for complete testing")
    
    print("\n" + "=" * 60)
    print("Phase 4 Implementation Complete!")
    print("=" * 60)
