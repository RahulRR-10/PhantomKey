# ============================================================
# PhantomKey - Position Mapper Module
# ============================================================
# Maps between clean code positions and keystroke counts
# Critical for accurate navigation in Error Correction Pipeline
# ============================================================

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
    This is the bridge between GPT's error positions (line, col) and
    the actual keystrokes needed to navigate from (1,1) in the editor.
    
    Example:
        marked = "class[SPACE]Solution[SPACE]{[NEWLINE]..."
        mapper = PositionMapper(marked)
        
        # GPT says error at line 3, column 18
        keystrokes = mapper.get_keystroke_count(3, 18)
        # Returns: 57 (exact keystrokes from start)
        
    Key Features:
    - Converts marked code back to clean code for GPT
    - Builds complete position map during initialization
    - Handles edge cases (missing positions, line boundaries)
    - Accounts for all whitespace types (spaces, tabs, newlines)
    """
    
    def __init__(self, marked_code: str):
        """
        Initialize mapper with marked code.
        
        Args:
            marked_code: Code with [SPACE][TAB][NEWLINE] markers
        """
        self.marked_code = marked_code
        self.clean_code = self._convert_to_clean(marked_code)
        self.position_map = self._build_position_map()
    
    def _convert_to_clean(self, marked: str) -> str:
        """
        Convert marked code to clean code for GPT.
        
        Replaces all whitespace markers with actual whitespace characters:
        [SPACE]   → ' '
        [TAB]     → '\t'
        [NEWLINE] → '\n'
        
        Args:
            marked: Code with whitespace markers
            
        Returns:
            Clean code suitable for GPT analysis
        """
        clean = marked.replace('[SPACE]', ' ')
        clean = clean.replace('[TAB]', '\t')
        clean = clean.replace('[NEWLINE]\n', '\n')  # Remove visual newline
        clean = clean.replace('[NEWLINE]', '\n')    # Fallback for [NEWLINE] without \n
        return clean
    
    def _build_position_map(self) -> Dict[Tuple[int, int], int]:
        """
        Build mapping: (clean_line, clean_col) → keystroke_count
        
        Iterates through marked_code character by character,
        tracking both the clean position and keystroke count.
        
        Algorithm:
        1. Start at (line=1, col=1, keystrokes=0)
        2. For each position, record mapping
        3. Check for markers (longest first to avoid partial matches)
        4. Increment keystroke count and position accordingly
        5. Visual newlines don't count as keystrokes
        
        Returns:
            Dictionary mapping (line, col) to keystroke count
        """
        position_map = {}
        keystroke_count = 0
        clean_line = 1
        clean_col = 1
        
        i = 0
        while i < len(self.marked_code):
            # Record current position BEFORE processing character
            position_map[(clean_line, clean_col)] = keystroke_count
            
            # Check for markers (order matters - check longest first)
            if self.marked_code[i:].startswith('[NEWLINE]\n'):
                # [NEWLINE] followed by visual newline
                keystroke_count += 1  # One keystroke for newline
                clean_line += 1
                clean_col = 1
                i += 10  # len('[NEWLINE]\n')
                
            elif self.marked_code[i:].startswith('[NEWLINE]'):
                # [NEWLINE] without visual newline (fallback)
                keystroke_count += 1
                clean_line += 1
                clean_col = 1
                i += 9  # len('[NEWLINE]')
                
            elif self.marked_code[i:].startswith('[SPACE]'):
                # Space marker
                keystroke_count += 1
                clean_col += 1
                i += 7  # len('[SPACE]')
                
            elif self.marked_code[i:].startswith('[TAB]'):
                # Tab marker
                keystroke_count += 1
                clean_col += 1  # Tab counts as 1 column in editor
                i += 5  # len('[TAB]')
                
            elif self.marked_code[i] == '\n':
                # Visual newline (after [NEWLINE]) - skip without counting
                i += 1
                
            else:
                # Regular character
                keystroke_count += 1
                clean_col += 1
                i += 1
        
        # Record final position (end of file)
        position_map[(clean_line, clean_col)] = keystroke_count
        
        return position_map
    
    def get_keystroke_count(self, line: int, column: int) -> int:
        """
        Get keystroke count to reach (line, column) in clean code.
        
        This is the main query method used by the error corrector.
        It handles exact matches and approximations for edge cases.
        
        Args:
            line: 1-indexed line number
            column: 1-indexed column number
            
        Returns:
            Number of keystrokes from (1,1) to reach position
            
        Strategy:
        1. Try exact match first (most common case)
        2. If not found, search backwards on same line
        3. If still not found, use end of previous line + offset
        4. Return 0 as final fallback
        """
        # Exact match - O(1) lookup
        if (line, column) in self.position_map:
            return self.position_map[(line, column)]
        
        # Find closest position on same line (search backwards)
        for col in range(column, 0, -1):
            if (line, col) in self.position_map:
                # Found earlier position on same line
                # Add remaining columns
                return self.position_map[(line, col)] + (column - col)
        
        # Fallback: return end of previous line + offset
        if line > 1:
            try:
                prev_line_end = max(
                    col for (l, col) in self.position_map if l == line - 1
                )
                return self.position_map[(line - 1, prev_line_end)] + column
            except ValueError:
                # No positions on previous line
                pass
        
        # Final fallback (shouldn't happen with valid input)
        return 0
    
    def get_clean_code(self) -> str:
        """
        Get clean code for GPT analysis.
        
        Returns:
            Code with all markers replaced by actual whitespace
        """
        return self.clean_code
    
    def get_total_keystrokes(self) -> int:
        """
        Get total keystroke count for entire code.
        
        Returns:
            Maximum keystroke count in position map
        """
        return max(self.position_map.values()) if self.position_map else 0
    
    def get_position_at_keystroke(self, keystroke: int) -> Optional[Tuple[int, int]]:
        """
        Reverse lookup: Get (line, col) at given keystroke count.
        
        This is less commonly used but can be helpful for debugging
        or implementing cursor tracking features.
        
        Args:
            keystroke: Keystroke count from start
            
        Returns:
            (line, col) tuple or None if not found
        """
        for (line, col), ks in self.position_map.items():
            if ks == keystroke:
                return (line, col)
        return None
    
    def get_mapping_stats(self) -> dict:
        """
        Get statistics about the position mapping.
        
        Useful for debugging and validation.
        
        Returns:
            Dictionary with mapping statistics
        """
        return {
            'marked_length': len(self.marked_code),
            'clean_length': len(self.clean_code),
            'total_positions': len(self.position_map),
            'total_keystrokes': self.get_total_keystrokes(),
            'total_lines': max((line for line, _ in self.position_map), default=0),
            'space_markers': self.marked_code.count('[SPACE]'),
            'tab_markers': self.marked_code.count('[TAB]'),
            'newline_markers': self.marked_code.count('[NEWLINE]'),
        }
    
    def get_navigation_plan(self, line: int, column: int) -> dict:
        """
        Get navigation plan to reach (line, column) from (1,1).
        
        Returns a plan that uses Home key to skip leading whitespace efficiently.
        
        Strategy:
        1. Navigate to target line using Down arrow
        2. Use Home key to jump to first non-whitespace character (skips all leading spaces/tabs)
        3. Use position map to calculate remaining Right arrows from first non-ws char to target column
        
        Args:
            line: 1-indexed line number
            column: 1-indexed column number
            
        Returns:
            Dictionary with navigation plan:
            {
                'down_presses': int,  # Number of Down arrows to reach line
                'use_home': bool,     # Whether to press Home key
                'first_non_ws_col': int,  # Column of first non-whitespace character
                'right_presses': int,  # Number of Right arrows after Home
                'total_keystrokes': int  # Total navigation keystrokes
            }
        """
        lines = self.clean_code.split('\n')
        
        if line > len(lines):
            line = len(lines)
        
        line_content = lines[line - 1]
        
        # Find first non-whitespace character on target line
        first_non_ws_col = len(line_content) - len(line_content.lstrip()) + 1
        
        # Determine if we need Home key
        use_home = (line > 1 and first_non_ws_col > 1)
        
        # Calculate navigation
        down_presses = line - 1
        
        if use_home:
            # After Down arrows, press Home to jump to first non-ws
            # Then calculate Right arrows from first_non_ws_col to target column
            if column >= first_non_ws_col:
                right_presses = column - first_non_ws_col
            else:
                # Target is within leading whitespace - need to navigate there manually
                # This is rare, but use position map directly
                right_presses = self.get_keystroke_count(line, column) - self.get_keystroke_count(line, 1)
        else:
            # Line 1 or no leading whitespace - use position map for Right arrows
            right_presses = column - 1
        
        total_keystrokes = down_presses + (1 if use_home else 0) + right_presses
        
        return {
            'down_presses': down_presses,
            'use_home': use_home,
            'first_non_ws_col': first_non_ws_col,
            'right_presses': right_presses,
            'total_keystrokes': total_keystrokes,
            'line_content': line_content
        }


# ============================================================
# Utility Functions
# ============================================================

def create_position_mapping(marked_code: str) -> PositionMapping:
    """
    Create a complete PositionMapping object.
    
    Convenience function for creating the full mapping object.
    
    Args:
        marked_code: Code with whitespace markers
        
    Returns:
        PositionMapping dataclass with all mapping data
    """
    mapper = PositionMapper(marked_code)
    return PositionMapping(
        clean_code=mapper.clean_code,
        marked_code=mapper.marked_code,
        position_map=mapper.position_map
    )


# ============================================================
# Testing & Demo
# ============================================================

def test_position_mapper():
    """
    Test the position mapper with the example from the spec.
    
    This is the exact test case from ERROR_CORRECTION_PIPELINE.md
    """
    print("\n" + "="*70)
    print("🧪 PhantomKey Position Mapper Test")
    print("="*70)
    
    # Test case from spec
    marked = "class[SPACE]Solution[SPACE]{[NEWLINE]\n[SPACE][SPACE]int[SPACE]x;[NEWLINE]\n}"
    
    print("\n📝 Input (Marked Code):")
    print("-"*70)
    print(marked)
    
    # Create mapper
    mapper = PositionMapper(marked)
    
    print("\n🧹 Output (Clean Code):")
    print("-"*70)
    print(repr(mapper.get_clean_code()))
    print()
    print(mapper.get_clean_code())
    
    # Expected clean code
    expected_clean = "class Solution {\n  int x;\n}"
    
    print("\n✓ Validation:")
    print("-"*70)
    if mapper.get_clean_code() == expected_clean:
        print("✅ Clean code matches expected output!")
    else:
        print("❌ Clean code mismatch!")
        print(f"Expected: {repr(expected_clean)}")
        print(f"Got:      {repr(mapper.get_clean_code())}")
    
    # Test keystroke counting
    print("\n📊 Position → Keystroke Mapping:")
    print("-"*70)
    
    test_positions = [
        (1, 1, "Start of file"),
        (1, 6, "After 'class'"),
        (1, 7, "After space"),
        (1, 16, "After '{'"),
        (2, 1, "Start of line 2"),
        (2, 3, "After two spaces"),
        (2, 7, "After 'int'"),
        (3, 1, "Start of line 3"),
    ]
    
    for line, col, description in test_positions:
        ks = mapper.get_keystroke_count(line, col)
        print(f"  ({line:2d}, {col:2d}) → {ks:3d} keystrokes  # {description}")
    
    # Statistics
    print("\n📈 Mapping Statistics:")
    print("-"*70)
    stats = mapper.get_mapping_stats()
    for key, value in stats.items():
        print(f"  {key:20s}: {value}")
    
    print("\n" + "="*70)


def test_edge_cases():
    """Test edge cases and special scenarios."""
    print("\n" + "="*70)
    print("🧪 Edge Case Tests")
    print("="*70)
    
    test_cases = [
        ("Empty string", "", ""),
        ("Only spaces", "[SPACE][SPACE]", "  "),
        ("Only tabs", "[TAB][TAB]", "\t\t"),
        ("Only newlines", "[NEWLINE]\n[NEWLINE]\n", "\n\n"),
        ("No markers", "hello", "hello"),
        ("Mixed markers", "a[SPACE]b[TAB]c[NEWLINE]\nd", "a b\tc\nd"),
    ]
    
    all_passed = True
    for i, (name, marked, expected) in enumerate(test_cases, 1):
        mapper = PositionMapper(marked)
        clean = mapper.get_clean_code()
        passed = clean == expected
        all_passed = all_passed and passed
        
        status = "✅" if passed else "❌"
        print(f"\n{i}. {name}: {status}")
        print(f"   Marked:   {repr(marked)}")
        print(f"   Expected: {repr(expected)}")
        print(f"   Got:      {repr(clean)}")
        if passed:
            print(f"   Keystrokes: {mapper.get_total_keystrokes()}")
    
    print("\n" + "-"*70)
    if all_passed:
        print("✅ All edge case tests PASSED!")
    else:
        print("❌ Some edge case tests FAILED!")
    print("="*70)
    
    return all_passed


if __name__ == "__main__":
    """Run tests when executed directly."""
    test_position_mapper()
    test_edge_cases()
    
    print("\n💡 Integration Example:")
    print("  from utils.position_mapper import PositionMapper")
    print("  mapper = PositionMapper(marked_code)")
    print("  keystrokes = mapper.get_keystroke_count(error_line, error_col)")
