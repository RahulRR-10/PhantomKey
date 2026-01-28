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
from config import VK_HOME, VK_RIGHT, VK_CONTROL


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
        
        # ========================================
        # Stage 3: Analyze errors with GPT-4.1
        # ========================================
        print("\n[3/5] Analyzing code with GPT-4.1...")
        language = self._detect_language(clean_code, extraction.platform)
        print(f"  [OK] Detected language: {language}")
        
        errors = self.analyzer.analyze(clean_code, language)
        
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
        
        # Get base keystroke count to reach the error position
        # Note: Column N means cursor is BEFORE the Nth character
        # For insert: we want cursor AFTER the character, so use column+1
        # For delete/replace: we want cursor AT the character, so use column as-is
        if error.fix_type == "insert":
            keystroke_count = mapper.get_keystroke_count(error.line, error.column + 1)
        else:
            keystroke_count = mapper.get_keystroke_count(error.line, error.column)
        
        print(f"  [OK] Keystrokes from (1,1): {keystroke_count}")
        
        # ========================================
        # Stage 5: Navigate and apply fix
        # ========================================
        print("\n[5/5] Applying fix...")
        self._navigate_and_fix(keystroke_count, error)
        
        return CorrectionResult(
            success=True,
            errors_found=len(errors),
            errors_fixed=1,
            message=f"Fixed: {error.description}"
        )
    
    def _navigate_and_fix(self, keystroke_count: int, error: ErrorInfo) -> None:
        """
        Navigate to error position and apply fix.
        
        Navigation Strategy:
        1. Ctrl+Home → go to (1,1) - start of document
        2. Right Arrow × N → reach exact error position
        3. Apply fix based on fix_type (insert/delete/replace)
        
        Args:
            keystroke_count: Number of keystrokes from (1,1) to error position
            error: ErrorInfo object with fix instructions
        """
        # Step 1: Go to start of document
        print("  > Pressing Ctrl+Home...")
        send_virtual_key(VK_CONTROL, press=True, release=False)
        send_virtual_key(VK_HOME, press=True, release=True)
        send_virtual_key(VK_CONTROL, press=False, release=True)
        time.sleep(0.1)
        
        # Step 2: Navigate to error position
        print(f"  > Pressing Right Arrow x {keystroke_count}...")
        for i in range(keystroke_count):
            send_virtual_key(VK_RIGHT)
            time.sleep(0.01)  # Small delay for stability
            
            # Progress indicator for long navigation
            if keystroke_count > 50 and i % 20 == 0 and i > 0:
                print(f"    ... {i}/{keystroke_count}")
        
        time.sleep(0.1)
        
        # Step 3: Apply fix based on type
        if error.fix_type == "insert":
            # For insert: cursor should be AFTER the position specified
            # Navigate to the character position, cursor ends up after it
            print(f"  > Inserting: '{error.fix_content}'")
            for char in error.fix_content:
                send_unicode_char(char)
                time.sleep(0.02)
                
        elif error.fix_type == "delete":
            # Delete specified number of characters
            print(f"  > Deleting {error.delete_count} char(s)")
            send_backspace(error.delete_count)
                
        elif error.fix_type == "replace":
            # Delete old content and insert new content
            print(f"  > Replacing {error.delete_count} char(s) with '{error.fix_content}'")
            send_backspace(error.delete_count)
            time.sleep(0.05)
            for char in error.fix_content:
                send_unicode_char(char)
                time.sleep(0.02)
        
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
