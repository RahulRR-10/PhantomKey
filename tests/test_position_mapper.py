# ============================================================
# PhantomKey - Position Mapper Tests
# ============================================================
# Unit tests for Phase 2: Position Mapper Module
# ============================================================

import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.position_mapper import PositionMapper, create_position_mapping
import unittest


class TestPositionMapper(unittest.TestCase):
    """Test position mapping accuracy."""
    
    def test_simple_mapping(self):
        """Test from the specification."""
        marked = "hello[SPACE]world[NEWLINE]\n"
        mapper = PositionMapper(marked)
        
        self.assertEqual(mapper.get_clean_code(), "hello world\n")
        self.assertEqual(mapper.get_keystroke_count(1, 1), 0)   # Start
        self.assertEqual(mapper.get_keystroke_count(1, 6), 5)   # After 'hello'
        self.assertEqual(mapper.get_keystroke_count(1, 7), 6)   # After space
    
    def test_multiline_mapping(self):
        """Test from the specification."""
        marked = "line1[NEWLINE]\nline2[NEWLINE]\n"
        mapper = PositionMapper(marked)
        
        self.assertEqual(mapper.get_keystroke_count(2, 1), 6)  # Start of line 2
    
    def test_tabs_and_spaces(self):
        """Test from the specification."""
        marked = "[TAB]x[SPACE]=[SPACE]1[NEWLINE]\n"
        mapper = PositionMapper(marked)
        
        self.assertEqual(mapper.get_keystroke_count(1, 1), 0)   # Tab position
        self.assertEqual(mapper.get_keystroke_count(1, 2), 1)   # 'x' position
        self.assertEqual(mapper.get_keystroke_count(1, 5), 4)   # '1' position
    
    def test_spec_example(self):
        """Test the exact example from ERROR_CORRECTION_PIPELINE.md."""
        marked = "class[SPACE]Solution[SPACE]{[NEWLINE]\n[SPACE][SPACE]int[SPACE]x;[NEWLINE]\n}"
        mapper = PositionMapper(marked)
        
        expected_clean = "class Solution {\n  int x;\n}"
        self.assertEqual(mapper.get_clean_code(), expected_clean)
        
        # Test specific positions
        self.assertEqual(mapper.get_keystroke_count(1, 1), 0)    # Start
        self.assertEqual(mapper.get_keystroke_count(1, 6), 5)    # After 'class'
        self.assertEqual(mapper.get_keystroke_count(2, 1), 17)   # Start of line 2
        self.assertEqual(mapper.get_keystroke_count(2, 3), 19)   # After '  '
        self.assertEqual(mapper.get_keystroke_count(3, 1), 26)   # Start of line 3


class TestCleanCodeConversion(unittest.TestCase):
    """Test marked → clean code conversion."""
    
    def test_space_replacement(self):
        """Test [SPACE] → ' ' conversion."""
        mapper = PositionMapper("a[SPACE]b")
        self.assertEqual(mapper.get_clean_code(), "a b")
    
    def test_tab_replacement(self):
        """Test [TAB] → '\t' conversion."""
        mapper = PositionMapper("a[TAB]b")
        self.assertEqual(mapper.get_clean_code(), "a\tb")
    
    def test_newline_replacement(self):
        """Test [NEWLINE] → '\n' conversion."""
        mapper = PositionMapper("a[NEWLINE]\nb")
        self.assertEqual(mapper.get_clean_code(), "a\nb")
        
        # Also test without visual newline
        mapper2 = PositionMapper("a[NEWLINE]b")
        self.assertEqual(mapper2.get_clean_code(), "a\nb")
    
    def test_mixed_whitespace(self):
        """Test all whitespace types together."""
        marked = "[TAB]a[SPACE]b[NEWLINE]\nc"
        mapper = PositionMapper(marked)
        self.assertEqual(mapper.get_clean_code(), "\ta b\nc")
    
    def test_empty_string(self):
        """Test empty input."""
        mapper = PositionMapper("")
        self.assertEqual(mapper.get_clean_code(), "")
        self.assertEqual(mapper.get_total_keystrokes(), 0)
    
    def test_no_markers(self):
        """Test code without any markers."""
        mapper = PositionMapper("hello world")
        self.assertEqual(mapper.get_clean_code(), "hello world")


class TestKeystrokeCounting(unittest.TestCase):
    """Test keystroke count calculations."""
    
    def test_start_position(self):
        """Test (1,1) always returns 0."""
        test_cases = [
            "hello",
            "[SPACE]hello",
            "[TAB]hello",
            "[NEWLINE]\nhello"
        ]
        
        for marked in test_cases:
            mapper = PositionMapper(marked)
            self.assertEqual(mapper.get_keystroke_count(1, 1), 0)
    
    def test_sequential_characters(self):
        """Test simple sequential character counting."""
        mapper = PositionMapper("abcde")
        
        for i in range(1, 6):
            self.assertEqual(mapper.get_keystroke_count(1, i), i - 1)
    
    def test_space_counting(self):
        """Test that spaces count as 1 keystroke."""
        mapper = PositionMapper("a[SPACE]b[SPACE]c")
        
        self.assertEqual(mapper.get_keystroke_count(1, 1), 0)  # 'a'
        self.assertEqual(mapper.get_keystroke_count(1, 2), 1)  # after 'a'
        self.assertEqual(mapper.get_keystroke_count(1, 3), 2)  # 'b'
        self.assertEqual(mapper.get_keystroke_count(1, 4), 3)  # after 'b'
        self.assertEqual(mapper.get_keystroke_count(1, 5), 4)  # 'c'
    
    def test_newline_counting(self):
        """Test that newlines count as 1 keystroke and advance line."""
        mapper = PositionMapper("a[NEWLINE]\nb")
        
        self.assertEqual(mapper.get_keystroke_count(1, 1), 0)  # 'a'
        self.assertEqual(mapper.get_keystroke_count(1, 2), 1)  # after 'a'
        self.assertEqual(mapper.get_keystroke_count(2, 1), 2)  # 'b' (newline was 1 keystroke)
    
    def test_total_keystrokes(self):
        """Test get_total_keystrokes method."""
        mapper = PositionMapper("abc")
        self.assertEqual(mapper.get_total_keystrokes(), 3)
        
        mapper2 = PositionMapper("a[SPACE]b[NEWLINE]\nc")
        self.assertEqual(mapper2.get_total_keystrokes(), 5)  # a, space, b, newline, c


class TestEdgeCases(unittest.TestCase):
    """Test edge cases and error handling."""
    
    def test_position_not_in_map(self):
        """Test requesting position that doesn't exist - should approximate."""
        mapper = PositionMapper("abc")
        
        # Line 2 doesn't exist, should return 0 or approximate
        result = mapper.get_keystroke_count(2, 1)
        self.assertIsInstance(result, int)
        self.assertGreaterEqual(result, 0)
    
    def test_column_beyond_line_end(self):
        """Test requesting column beyond line length - should approximate."""
        mapper = PositionMapper("abc[NEWLINE]\nde")
        
        # Request column 10 on line 1 (only has 3 chars)
        result = mapper.get_keystroke_count(1, 10)
        self.assertIsInstance(result, int)
        # Should be base position + extra columns
        self.assertGreater(result, 3)
    
    def test_only_whitespace(self):
        """Test code with only whitespace."""
        mapper = PositionMapper("[SPACE][SPACE][TAB]")
        self.assertEqual(mapper.get_clean_code(), "  \t")
        self.assertEqual(mapper.get_total_keystrokes(), 3)
    
    def test_visual_newlines_dont_count(self):
        """Test that visual newlines after [NEWLINE] don't add keystrokes."""
        # With visual newline
        mapper1 = PositionMapper("a[NEWLINE]\nb")
        # Without visual newline  
        mapper2 = PositionMapper("a[NEWLINE]b")
        
        # Both should have same keystroke count
        self.assertEqual(mapper1.get_total_keystrokes(), mapper2.get_total_keystrokes())


class TestStatistics(unittest.TestCase):
    """Test statistics and helper methods."""
    
    def test_get_mapping_stats(self):
        """Test get_mapping_stats method."""
        marked = "a[SPACE]b[TAB]c[NEWLINE]\nd"
        mapper = PositionMapper(marked)
        
        stats = mapper.get_mapping_stats()
        
        self.assertEqual(stats['space_markers'], 1)
        self.assertEqual(stats['tab_markers'], 1)
        self.assertEqual(stats['newline_markers'], 1)
        self.assertEqual(stats['total_lines'], 2)
        self.assertGreater(stats['marked_length'], stats['clean_length'])
    
    def test_reverse_lookup(self):
        """Test get_position_at_keystroke method."""
        mapper = PositionMapper("abc")
        
        self.assertEqual(mapper.get_position_at_keystroke(0), (1, 1))
        self.assertEqual(mapper.get_position_at_keystroke(1), (1, 2))
        self.assertEqual(mapper.get_position_at_keystroke(2), (1, 3))


class TestCreatePositionMapping(unittest.TestCase):
    """Test utility function."""
    
    def test_create_position_mapping(self):
        """Test create_position_mapping convenience function."""
        marked = "a[SPACE]b"
        mapping = create_position_mapping(marked)
        
        self.assertEqual(mapping.clean_code, "a b")
        self.assertEqual(mapping.marked_code, marked)
        self.assertIsInstance(mapping.position_map, dict)
        self.assertGreater(len(mapping.position_map), 0)


class TestComplexCode(unittest.TestCase):
    """Test with realistic code samples."""
    
    def test_cpp_function(self):
        """Test with a C++ function."""
        marked = (
            "int[SPACE]main()[SPACE]{[NEWLINE]\n"
            "[SPACE][SPACE][SPACE][SPACE]return[SPACE]0;[NEWLINE]\n"
            "}"
        )
        mapper = PositionMapper(marked)
        
        expected = "int main() {\n    return 0;\n}"
        self.assertEqual(mapper.get_clean_code(), expected)
        
        # Test some positions
        self.assertEqual(mapper.get_keystroke_count(1, 1), 0)    # 'i' of int
        self.assertEqual(mapper.get_keystroke_count(2, 1), 13)   # Start of line 2
        self.assertEqual(mapper.get_keystroke_count(3, 1), 27)   # Start of line 3
    
    def test_python_code(self):
        """Test with Python code (spaces for indentation)."""
        marked = (
            "def[SPACE]hello():[NEWLINE]\n"
            "[SPACE][SPACE][SPACE][SPACE]print('hi')[NEWLINE]\n"
        )
        mapper = PositionMapper(marked)
        
        expected = "def hello():\n    print('hi')\n"
        self.assertEqual(mapper.get_clean_code(), expected)
    
    def test_java_code_with_tabs(self):
        """Test with Java code using tabs."""
        marked = (
            "public[SPACE]class[SPACE]Main[SPACE]{[NEWLINE]\n"
            "[TAB]public[SPACE]static[SPACE]void[SPACE]main()[SPACE]{[NEWLINE]\n"
            "[TAB]}[NEWLINE]\n"
            "}"
        )
        mapper = PositionMapper(marked)
        
        expected = "public class Main {\n\tpublic static void main() {\n\t}\n}"
        self.assertEqual(mapper.get_clean_code(), expected)


def run_all_tests():
    """Run all unit tests."""
    print("\n" + "="*70)
    print("🚀 PhantomKey Position Mapper - Unit Tests")
    print("="*70)
    print("\nPhase 2 Testing: Position Mapper Module")
    print("Tests cover conversion, mapping, counting, and edge cases")
    
    # Create test suite
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Add all test classes
    suite.addTests(loader.loadTestsFromTestCase(TestPositionMapper))
    suite.addTests(loader.loadTestsFromTestCase(TestCleanCodeConversion))
    suite.addTests(loader.loadTestsFromTestCase(TestKeystrokeCounting))
    suite.addTests(loader.loadTestsFromTestCase(TestEdgeCases))
    suite.addTests(loader.loadTestsFromTestCase(TestStatistics))
    suite.addTests(loader.loadTestsFromTestCase(TestCreatePositionMapping))
    suite.addTests(loader.loadTestsFromTestCase(TestComplexCode))
    
    # Run tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    # Summary
    print("\n" + "="*70)
    print("📊 TEST SUMMARY")
    print("="*70)
    print(f"  Tests run: {result.testsRun}")
    print(f"  Successes: {result.testsRun - len(result.failures) - len(result.errors)}")
    print(f"  Failures:  {len(result.failures)}")
    print(f"  Errors:    {len(result.errors)}")
    
    if result.wasSuccessful():
        print("\n🎉 ALL TESTS PASSED!")
    else:
        print(f"\n⚠️  {len(result.failures) + len(result.errors)} test(s) failed")
    
    print("="*70)
    
    return result.wasSuccessful()


if __name__ == "__main__":
    """Run all tests."""
    success = run_all_tests()
    
    print("\n💡 Integration with Phase 1:")
    print("  from utils.code_extractor import CodeExtractor")
    print("  from utils.position_mapper import PositionMapper")
    print("  ")
    print("  extractor = CodeExtractor()")
    print("  result = extractor.extract()")
    print("  mapper = PositionMapper(result.marked_code)")
    print("  keystrokes = mapper.get_keystroke_count(line, col)")
    
    sys.exit(0 if success else 1)
