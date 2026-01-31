# ============================================================
# PhantomKey - Error Corrector Module
# ============================================================
# Orchestrates the complete error correction pipeline
# Phase 4 of the Error Correction Pipeline
# ============================================================

import time
import winsound
from typing import Optional, List, TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from core.ghost_hand import GhostHand

from utils.code_extractor import CodeExtractor, ExtractionResult
from utils.position_mapper import PositionMapper
from utils.cursor_extractor import WebIDECursorExtractor
from ai.error_analyzer import ErrorAnalyzer, ErrorInfo
from ai.api_client import AIClient
from utils.input_injector import (
    send_virtual_key, send_unicode_char, send_backspace
)
from config import VK_HOME, VK_RIGHT, VK_DOWN, VK_CONTROL, VK_RETURN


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
        countdown: int = 3,
        ghost_hand: Optional["GhostHand"] = None,
        selenium_driver=None,
        debug: bool = False
    ):
        """
        Initialize the Error Corrector.
        
        Args:
            ai_client: Initialized AIClient for GPT-4.1 access
            port: Chrome remote debugging port (default: 9222)
            countdown: Seconds before code extraction (default: 3)
            ghost_hand: Optional GhostHand instance for ghost-hand style fix injection
            selenium_driver: Optional Selenium WebDriver for cursor teleportation
            debug: Enable debug mode with beeps
        """
        self.ai_client = ai_client
        self.extractor = CodeExtractor(port=port)
        self.analyzer = ErrorAnalyzer(ai_client)
        self.countdown = countdown
        self.ghost_hand = ghost_hand
        self.selenium_driver = selenium_driver
        self.cursor_teleporter = WebIDECursorExtractor(selenium_driver) if selenium_driver else None
        self.debug = debug
    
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
        # Update cursor teleporter to use extractor's driver
        # (The extractor's driver is connected to the correct tab)
        # ========================================
        if self.extractor.driver:
            self.cursor_teleporter = WebIDECursorExtractor(self.extractor.driver)
            print(f"  [OK] Cursor teleporter connected to {extraction.platform} tab")
        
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
        print("\n[3/5] Analyzing code with GPT-5.2...")
        language = self._detect_language(clean_code, extraction.platform)
        print(f"  [OK] Detected language: {language}")
        
        # Detect IDE mode - all coding platforms are SMART IDEs
        ide_mode = self._detect_ide_mode(extraction.platform)
        print(f"  [OK] IDE Mode: {ide_mode}")
        
        # Pass position map and IDE mode to analyzer for better error detection
        errors = self.analyzer.analyze_with_position_map(clean_code, language, mapper.position_map, ide_mode)
        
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
        # Stage 4 & 5: Loop through all errors
        # Re-extract code after each fix for accurate positioning
        # ========================================
        total_errors_found = len(errors)
        errors_fixed = 0
        remaining_errors = list(errors)  # Make a copy of the error list
        
        for error_idx in range(total_errors_found):
            error = remaining_errors[error_idx]
            is_last_error = (error_idx == total_errors_found - 1)
            
            print(f"\n{'='*60}")
            print(f"[4/5] Processing Error {error_idx + 1}/{total_errors_found}")
            print(f"{'='*60}")
            print(f"  Error: {error.description}")
            print(f"  Original Location: Line {error.line}, Col {error.column}")
            print(f"  Fix: {error.fix_type} '{error.fix_content}'")
            
            # ========================================
            # RE-EXTRACT CODE (for error 2+)
            # After fixing error 1, the code has changed!
            # We need fresh extraction and position map
            # ========================================
            if error_idx > 0:
                print(f"\n  🔄 Re-extracting code after previous fix...")
                print(f"  (Previous fix changed the code - need fresh position map)")
                
                # Re-extract with shorter countdown (no need to wait again)
                extraction = self.extractor.extract(countdown=1)
                
                if not extraction.success:
                    print(f"  [ERROR] Re-extraction failed: {extraction.error}")
                    print(f"  [SKIP] Skipping remaining errors...")
                    break
                
                print(f"  [OK] Re-extracted {len(extraction.original_code)} chars")
                
                # Rebuild position map
                mapper = PositionMapper(extraction.marked_code)
                clean_code = mapper.get_clean_code()
                print(f"  [OK] Rebuilt position map with {mapper.get_total_keystrokes()} keystrokes")
                
                # We already know the errors from GPT, but we need to find where
                # error N is NOW (after fixing errors 1 through N-1)
                # The error description is the same, but line/column might have shifted
                
                # Re-analyze to get updated positions for remaining errors
                print(f"  🔍 Re-analyzing to update error positions...")
                updated_errors = self.analyzer.analyze_with_position_map(
                    clean_code, language, mapper.position_map, ide_mode
                )
                
                if not updated_errors:
                    print(f"  ✓ No more errors found! Previous fix(es) resolved everything.")
                    break
                
                # Find the matching error in the updated list
                # Try to match by description first
                found_match = False
                for updated_error in updated_errors:
                    # Match by description (GPT should report same errors)
                    if updated_error.description.lower() == error.description.lower():
                        # Update the error with new position
                        old_line, old_col = error.line, error.column
                        error = updated_error
                        remaining_errors[error_idx] = error
                        print(f"  [OK] Found error at NEW position: Line {error.line}, Col {error.column}")
                        if old_line != error.line or old_col != error.column:
                            print(f"      (Position shifted from Line {old_line}, Col {old_col})")
                        found_match = True
                        break
                
                if not found_match:
                    # Error might have been auto-fixed or description changed
                    # Just use the first remaining error
                    if updated_errors:
                        print(f"  ℹ Could not match error by description")
                        print(f"  ℹ Using first detected error: {updated_errors[0].description}")
                        error = updated_errors[0]
                        remaining_errors[error_idx] = error
                    else:
                        print(f"  ✓ Error appears to be auto-fixed!")
                        errors_fixed += 1
                        continue
            
            # Get fresh clean_lines from current extraction
            clean_lines = clean_code.split('\n')
            
            # Validate error position
            if error.line > len(clean_lines):
                print(f"  [ERROR] GPT reported invalid line {error.line} (code has {len(clean_lines)} lines)")
                print(f"  [SKIP] Skipping this error...")
                continue
            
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
                
                # Get line content to check first non-ws position
                if lookup_line <= len(clean_lines):
                    line_content = clean_lines[lookup_line - 1]
                    first_non_ws_col = len(line_content) - len(line_content.lstrip()) + 1
                else:
                    first_non_ws_col = 1
                
                # Smart INSERT logic:
                if error.fix_content.endswith('\n'):
                    # If content ends with '\n' and column+1 would be at first_non_ws, stay at column
                    # This avoids extra right arrow when Home key already positions correctly
                    if error.column + 1 == first_non_ws_col:
                        lookup_col = error.column
                        print(f"    For INSERT (ends with newline at first non-ws): need cursor AT col {error.column}")
                    else:
                        lookup_col = error.column
                        print(f"    For INSERT (ends with newline): need cursor AT col {error.column}")
                else:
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
            
            # Adjust right_presses for INSERT operations based on content type
            if error.fix_type == "insert":
                if error.fix_content.startswith('\n'):
                    # For content starting with '\n': right = target - leading_spaces
                    leading_spaces = nav_plan['first_non_ws_col'] - 1
                    nav_plan['right_presses'] = lookup_col - leading_spaces
                    nav_plan['total_keystrokes'] = nav_plan['down_presses'] + (1 if nav_plan['use_home'] else 0) + nav_plan['right_presses']
                elif error.fix_content.endswith('\n'):
                    # For content ending with '\n', check if target is at first non-ws position
                    # If so, no right arrows needed (Home key already puts us there)
                    if lookup_col == nav_plan['first_non_ws_col']:
                        nav_plan['right_presses'] = 0
                        nav_plan['total_keystrokes'] = nav_plan['down_presses'] + (1 if nav_plan['use_home'] else 0)
                # For no '\n' (just characters), use default calculation (no adjustment needed)
            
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
            print(f"\n[5/5] Applying fix for error {error_idx + 1}/{total_errors_found}...")
            
            # Calculate actual keystroke count for delete/replace operations
            # This accounts for tabs (which are 1 keystroke but may represent multiple columns)
            actual_backspace_count = error.delete_count
            if error.fix_type in ["delete", "replace"]:
                # Calculate keystrokes between start and end positions
                start_pos = (error.line, error.column)
                end_pos = (error.line, error.column + error.delete_count)
                
                if start_pos in mapper.position_map and end_pos in mapper.position_map:
                    start_keystrokes = mapper.position_map[start_pos]
                    end_keystrokes = mapper.position_map[end_pos]
                    actual_backspace_count = end_keystrokes - start_keystrokes
                    print(f"  📊 Backspace calculation:")
                    print(f"    Start: ({error.line}, {error.column}) = keystroke {start_keystrokes}")
                    print(f"    End: ({error.line}, {error.column + error.delete_count}) = keystroke {end_keystrokes}")
                    print(f"    Backspaces needed: {actual_backspace_count}")
            
            # Strip leading/trailing spaces from fix_content for SMART IDEs
            # Auto-indent will handle spaces after newlines
            if ide_mode == "SMART" and error.fix_type in ["insert", "replace"]:
                original_content = error.fix_content
                error.fix_content = error.fix_content.strip(' \t')
                if original_content != error.fix_content:
                    print(f"  🧹 Stripped whitespace for SMART IDE:")
                    print(f"    Original: {repr(original_content)}")
                    print(f"    Cleaned: {repr(error.fix_content)}")
            
            self._navigate_and_fix_with_plan(nav_plan, error, actual_backspace_count, target_line=lookup_line, target_col=lookup_col, is_last_error=is_last_error)
            errors_fixed += 1
            print(f"  ✓ Successfully fixed error {error_idx + 1}/{total_errors_found}")
            
            # Add a small delay between fixing errors
            if error_idx < total_errors_found - 1:
                print(f"\n  ⏸️  Pausing before next error (0.5 seconds)...")
                print(f"  (Allowing editor to update before re-extraction)")
                time.sleep(0.5)
        
        # Final summary
        print(f"\n{'='*60}")
        print(f"CORRECTION COMPLETE")
        print(f"{'='*60}")
        print(f"  Total errors found: {total_errors_found}")
        print(f"  Total errors fixed: {errors_fixed}")
        
        return CorrectionResult(
            success=True,
            errors_found=total_errors_found,
            errors_fixed=errors_fixed,
            message=f"Fixed {errors_fixed}/{total_errors_found} error(s)"
        )
    
    def _navigate_with_keys(self, nav_plan: dict) -> None:
        """
        Navigate to position using keyboard keys (fallback method).
        
        This is the robotic but reliable navigation method using arrow keys.
        Used when Selenium/teleport is not available.
        
        Args:
            nav_plan: Navigation plan from PositionMapper.get_navigation_plan()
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

    def _navigate_and_fix_with_plan(self, nav_plan: dict, error: ErrorInfo, actual_backspace_count: int = None, target_line: int = None, target_col: int = None, is_last_error: bool = False) -> None:
        """
        Navigate to error position using navigation plan and apply fix.
        
        Navigation Strategy (with teleport - preferred):
        1. Use JavaScript injection to teleport cursor directly to position
        2. Apply fix based on fix_type (insert/delete/replace)
        
        Navigation Strategy (fallback - key-based):
        1. Ctrl+Home → go to (1,1) - start of document
        2. Down Arrow × N → reach target line
        3. Home key → jump to first non-whitespace character (skip leading spaces)
        4. Right Arrow × M → reach exact column
        5. Apply fix based on fix_type (insert/delete/replace)
        
        Args:
            nav_plan: Navigation plan from PositionMapper.get_navigation_plan()
            error: ErrorInfo object with fix instructions
            actual_backspace_count: Actual number of backspaces needed (accounts for tabs)
            target_line: Target line number for teleport (1-indexed)
            target_col: Target column number for teleport (1-indexed)
            is_last_error: Whether this is the last error being fixed
        """
        # ============================================================
        # TELEPORT MODE: Use JavaScript injection for instant cursor positioning
        # ============================================================
        # Debug info
        teleporter_exists = self.cursor_teleporter is not None
        teleporter_enabled = self.cursor_teleporter.enabled if self.cursor_teleporter else False
        print(f"  > [DEBUG] Teleporter exists: {teleporter_exists}, enabled: {teleporter_enabled}")
        print(f"  > [DEBUG] Target position: line={target_line}, col={target_col}")
        
        if self.cursor_teleporter and self.cursor_teleporter.enabled and target_line and target_col:
            print(f"  > 🚀 TELEPORT MODE: Jumping directly to ({target_line}, {target_col})...")
            
            teleport_success = self.cursor_teleporter.set_cursor_position(target_line, target_col)
            
            if teleport_success:
                print(f"  > ✓ Cursor teleported successfully!")
                time.sleep(0.1)  # Brief pause for editor to stabilize
            else:
                print(f"  > ⚠ Teleport failed, falling back to key-based navigation...")
                self._navigate_with_keys(nav_plan)
        else:
            # ============================================================
            # FALLBACK: Key-based navigation (robotic but reliable)
            # ============================================================
            if not self.cursor_teleporter or not self.cursor_teleporter.enabled:
                print("  > ℹ Teleport unavailable (no Selenium driver), using key navigation...")
            else:
                print("  > ℹ Using key-based navigation...")
            self._navigate_with_keys(nav_plan)
        
        time.sleep(0.1)
        
        # Ensure window focus with a small click or pause
        print("\\n  ⏸️  Pausing for window focus (0.3 seconds)...")
        time.sleep(0.3)
        
        # Step 5: Apply fix based on type
        print(f"\\n  🔧 Applying Fix:")
        
        # ============================================================
        # Ghost Hand Mode: Load content into buffer for user to type
        # ============================================================
        if self.ghost_hand and error.fix_type in ["insert", "replace", "delete"]:
            if error.fix_type == "replace":
                # For replace: include backspaces in ghost hand buffer
                backspace_count = actual_backspace_count if actual_backspace_count is not None else error.delete_count
                print(f"    Fix type: REPLACE (Ghost Hand Mode)")
                print(f"    Will delete: {backspace_count} char(s) via ghost hand")
                # Prepend backspace characters to fix content for ghost hand
                backspace_prefix = '\b' * backspace_count  # \b = backspace character
                fix_content = backspace_prefix + error.fix_content
            elif error.fix_type == "delete":
                # For delete: only backspaces, no content to add
                backspace_count = actual_backspace_count if actual_backspace_count is not None else error.delete_count
                print(f"    Fix type: DELETE (Ghost Hand Mode)")
                print(f"    Will delete: {backspace_count} char(s) via ghost hand")
                fix_content = '\b' * backspace_count  # Only backspaces
            else:
                print(f"    Fix type: INSERT (Ghost Hand Mode)")
                fix_content = error.fix_content
                
                # Trim leading spaces after initial \n (auto-indent will handle it)
                if fix_content.startswith('\n'):
                    # Find first non-space character after \n
                    rest = fix_content[1:]  # Skip the \n
                    trimmed_rest = rest.lstrip(' \t')
                    if trimmed_rest != rest:
                        spaces_trimmed = len(rest) - len(trimmed_rest)
                        print(f"    Trimming {spaces_trimmed} leading spaces after \\n (auto-indent)")
                        fix_content = '\n' + trimmed_rest
            
            # Load fix content into ghost hand buffer (includes backspaces if replace)
            print(f"    Content to type: {repr(fix_content)}")
            print(f"    Loading {len(fix_content)} chars into ghost hand buffer...")
            
            # Resume ghost hand if paused, load content
            was_paused = self.ghost_hand.is_paused()
            self.ghost_hand.buffer.load(fix_content)
            if was_paused:
                self.ghost_hand.resume()
            
            # Beep when LAST error's ghost hand is loaded (in debug mode)
            if is_last_error and hasattr(self, 'debug') and self.debug:
                try:
                    winsound.Beep(1000, 300)  # High success beep when ready
                except:
                    pass
            
            print(f"    👻 Ghost Hand active - start typing to inject fix!")
            print(f"    (Press any keys to substitute with fix content)")
            
            # Wait for user to exhaust the buffer
            wait_start = time.time()
            max_wait = 60.0  # Maximum wait time of 60 seconds
            poll_interval = 0.1
            
            while not self.ghost_hand.buffer.is_empty():
                time.sleep(poll_interval)
                elapsed = time.time() - wait_start
                
                # Show progress periodically
                remaining = len(self.ghost_hand.buffer.get_remaining())
                if int(elapsed) % 5 == 0 and int(elapsed) > 0:
                    print(f"    ⏳ Waiting for typing... {remaining} chars remaining ({elapsed:.0f}s)")
                
                if elapsed > max_wait:
                    print(f"    ⚠️  Timeout waiting for typing ({max_wait}s)")
                    print(f"    {remaining} chars still in buffer")
                    break
            
            if self.ghost_hand.buffer.is_empty():
                print(f"    ✓ Fix content typed via ghost hand!")
            
            # ============================================================
            # Safety Buffer: Keep vacuum mode active to absorb accidental keys
            # ============================================================
            # Ghost hand is still active with empty buffer = vacuum mode absorbs all keys
            # Wait briefly to absorb any accidental keypresses
            print(f"    🛡️  Absorbing any extra keystrokes (1 sec safety buffer)...")
            time.sleep(1.0)  # 1 second in vacuum mode to absorb accidental keys
            print(f"    ✓ Safety buffer complete!")
            
            # Only pause ghost hand after the LAST error is done
            # Keep it in vacuum mode between errors to absorb accidental keystrokes
            if is_last_error:
                self.ghost_hand.pause()
        
        # ============================================================
        # Direct Injection Mode: Automatic keystroke injection (no ghost hand)
        # ============================================================
        elif error.fix_type == "insert":
            # For insert: cursor should be AFTER the position specified
            print(f"    Fix type: INSERT (Direct Mode)")
            print(f"    Content to insert: '{error.fix_content}'")
            print(f"    Character by character:")
            i = 0
            content_len = len(error.fix_content)
            while i < content_len:
                char = error.fix_content[i]
                print(f"      [{i+1}] Sending: {repr(char)}")
                
                if char == '\n':
                    # Send Enter key instead of newline character
                    print(f"        → Sending Enter key")
                    send_virtual_key(VK_RETURN)
                    time.sleep(0.05)
                    
                    # Skip following spaces/tabs (auto-indent handles them)
                    j = i + 1
                    skipped_count = 0
                    while j < content_len and error.fix_content[j] in ' \t':
                        skipped_count += 1
                        j += 1
                    if skipped_count > 0:
                        print(f"        → Skipping {skipped_count} space/tab chars (auto-indent)")
                        i = j - 1  # Will be incremented at end of loop
                else:
                    result = send_unicode_char(char)
                    if not result:
                        print(f"        ⚠️  WARNING: send_unicode_char returned False")
                    time.sleep(0.03)
                
                i += 1
            print(f"    ✓ Inserted content")
                
        elif error.fix_type == "delete":
            # Delete specified number of characters
            backspace_count = actual_backspace_count if actual_backspace_count is not None else error.delete_count
            print(f"    Fix type: DELETE")
            print(f"    Characters to delete: {backspace_count}")
            send_backspace(backspace_count)
            print(f"    ✓ Deleted {backspace_count} character(s)")
                
        elif error.fix_type == "replace":
            # Delete old content and insert new content
            backspace_count = actual_backspace_count if actual_backspace_count is not None else error.delete_count
            print(f"    Fix type: REPLACE (Direct Mode)")
            print(f"    Deleting: {backspace_count} char(s)")
            send_backspace(backspace_count)
            time.sleep(0.05)
            print(f"    Inserting: '{error.fix_content}'")
            
            i = 0
            content_len = len(error.fix_content)
            while i < content_len:
                char = error.fix_content[i]
                
                if char == '\n':
                    # Send Enter key instead of newline character
                    send_virtual_key(VK_RETURN)
                    time.sleep(0.05)
                    
                    # Skip following spaces/tabs (auto-indent handles them)
                    j = i + 1
                    while j < content_len and error.fix_content[j] in ' \t':
                        j += 1
                    i = j - 1  # Will be incremented at end of loop
                else:
                    send_unicode_char(char)
                    time.sleep(0.03)
                
                i += 1
            print(f"    ✓ Replaced content")
        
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
    
    def _detect_ide_mode(self, platform: str) -> str:
        """
        Detect IDE mode based on platform.
        
        Smart IDEs have syntax highlighting, auto-complete, and linters.
        They don't need suggestions about headers, using namespace, etc.
        
        Dumb editors (like Notepad) need all suggestions including imports.
        
        Args:
            platform: Platform name (leetcode, geeksforgeeks, notepad, etc.)
            
        Returns:
            "SMART" for modern IDEs, "DUMB" for plain text editors
        """
        # List of known smart IDE platforms
        smart_platforms = [
            'leetcode', 'geeksforgeeks', 'codepen', 'jsfiddle',
            'repl.it', 'codesandbox', 'hackerrank', 'codechef',
            'codeforces', 'atcoder', 'topcoder', 'vscode',
            'intellij', 'pycharm', 'eclipse', 'netbeans'
        ]
        
        # List of known dumb editors
        dumb_editors = [
            'notepad', 'notepad++', 'textarea', 'plaintext'
        ]
        
        platform_lower = platform.lower()
        
        # Check if it's a smart IDE
        for smart in smart_platforms:
            if smart in platform_lower:
                return 'SMART'
        
        # Check if it's a dumb editor
        for dumb in dumb_editors:
            if dumb in platform_lower:
                return 'DUMB'
        
        # Default to SMART (most coding platforms are smart IDEs)
        return 'SMART'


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
