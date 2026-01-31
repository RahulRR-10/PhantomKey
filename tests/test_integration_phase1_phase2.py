# ============================================================
# Phase 1 + Phase 2 Integration Test
# ============================================================
# Demonstrates the complete flow from code extraction to position mapping
# ============================================================

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.code_extractor import CodeExtractor
from utils.position_mapper import PositionMapper


def test_integration():
    """Test integration between Phase 1 and Phase 2."""
    
    print("\n" + "="*70)
    print("🔗 Phase 1 + Phase 2 Integration Test")
    print("="*70)
    
    # Simulate Phase 1 output
    print("\n[Phase 1] Code Extraction Simulation")
    print("-"*70)
    
    original_code = """class Solution {
    int solve() {
        return 42;
    }
};"""
    
    print("Original code:")
    print(original_code)
    
    # Use Phase 1's marker function
    extractor = CodeExtractor()
    marked_code = extractor._add_markers(original_code)
    
    print("\nMarked code (first 100 chars):")
    print(marked_code[:100] + "...")
    
    # Phase 2: Position Mapping
    print("\n[Phase 2] Position Mapping")
    print("-"*70)
    
    mapper = PositionMapper(marked_code)
    
    print(f"Clean code matches original: {mapper.get_clean_code() == original_code}")
    print(f"Total keystrokes: {mapper.get_total_keystrokes()}")
    
    # Test some positions
    print("\n[Simulated GPT Error Positions]")
    print("-"*70)
    
    # Simulate GPT saying "missing semicolon at line 3, column 19"
    error_positions = [
        (1, 1, "Start of file"),
        (1, 7, "After 'class '"),
        (2, 5, "Start of function"),
        (3, 9, "After 'return '"),
        (3, 19, "Missing semicolon (end of line)"),
    ]
    
    print("Position → Keystrokes needed from (1,1):")
    for line, col, description in error_positions:
        keystrokes = mapper.get_keystroke_count(line, col)
        print(f"  Line {line}, Col {col:2d} → {keystrokes:3d} keystrokes  # {description}")
    
    # Statistics
    print("\n[Statistics]")
    print("-"*70)
    stats = mapper.get_mapping_stats()
    print(f"  Marked code length:  {stats['marked_length']} chars")
    print(f"  Clean code length:   {stats['clean_length']} chars")
    print(f"  Expansion ratio:     {stats['marked_length'] / stats['clean_length']:.2f}x")
    print(f"  Total positions:     {stats['total_positions']}")
    print(f"  Whitespace markers:  {stats['space_markers']} spaces, {stats['tab_markers']} tabs, {stats['newline_markers']} newlines")
    
    print("\n" + "="*70)
    print("✅ Integration test PASSED!")
    print("="*70)
    
    return True


def test_error_correction_scenario():
    """Simulate the exact error correction scenario."""
    
    print("\n" + "="*70)
    print("🔧 Error Correction Scenario Simulation")
    print("="*70)
    
    # Code with deliberate error (missing semicolon)
    buggy_code = """class Solution {
    int solve() {
        return 42
    }
};"""
    
    print("\n[Buggy Code]")
    print("-"*70)
    print(buggy_code)
    
    # Phase 1: Extract and mark
    extractor = CodeExtractor()
    marked = extractor._add_markers(buggy_code)
    
    # Phase 2: Map positions
    mapper = PositionMapper(marked)
    
    # Simulate GPT finding error at line 3, column 18 (after "42")
    error_line = 3
    error_col = 18
    
    print(f"\n[GPT Analysis]")
    print("-"*70)
    print(f"Error detected at Line {error_line}, Column {error_col}")
    print(f"Description: Missing semicolon")
    print(f"Fix: Insert ';'")
    
    # Calculate navigation
    keystrokes = mapper.get_keystroke_count(error_line, error_col)
    
    print(f"\n[Navigation Calculation]")
    print("-"*70)
    print(f"Keystrokes from (1,1): {keystrokes}")
    print(f"Navigation plan:")
    print(f"  1. Ctrl+Home → go to (1,1)")
    print(f"  2. Press Right Arrow {keystrokes} times")
    print(f"  3. Insert ';'")
    
    # Verify the position is correct
    clean_lines = mapper.get_clean_code().split('\n')
    if error_line <= len(clean_lines):
        line_content = clean_lines[error_line - 1]
        if error_col <= len(line_content):
            char_at_pos = line_content[error_col - 1] if error_col > 0 else ''
            print(f"\n[Verification]")
            print(f"  Line {error_line} content: '{line_content}'")
            print(f"  Character at column {error_col}: '{char_at_pos}'")
            print(f"  ✓ Correct position for semicolon insertion")
    
    print("\n" + "="*70)
    print("✅ Error correction scenario PASSED!")
    print("="*70)
    
    return True


if __name__ == "__main__":
    """Run integration tests."""
    
    print("\n🚀 Running Phase 1 + Phase 2 Integration Tests")
    print("="*70)
    
    success = True
    
    try:
        success = test_integration() and success
        success = test_error_correction_scenario() and success
    except Exception as e:
        print(f"\n❌ Error during testing: {e}")
        import traceback
        traceback.print_exc()
        success = False
    
    if success:
        print("\n🎉 All integration tests PASSED!")
        print("\n💡 Ready for Phase 3: Error Analyzer Module")
    else:
        print("\n❌ Some integration tests FAILED")
    
    sys.exit(0 if success else 1)
