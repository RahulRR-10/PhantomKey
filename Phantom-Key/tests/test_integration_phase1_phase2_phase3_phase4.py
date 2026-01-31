# ============================================================
# PhantomKey - Complete Pipeline Integration Test
# ============================================================
# Tests the complete Error Correction Pipeline (Phases 1-4)
# ============================================================

import unittest
from unittest.mock import Mock, patch
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.code_extractor import CodeExtractor, ExtractionResult
from utils.position_mapper import PositionMapper
from ai.error_analyzer import ErrorAnalyzer, ErrorInfo
from core.error_corrector import ErrorCorrector, CorrectionResult


# ============================================================
# Integration Test: Complete Pipeline
# ============================================================

class TestCompletePipeline(unittest.TestCase):
    """Test the complete error correction pipeline integration."""
    
    def test_phase1_to_phase2_integration(self):
        """Test Phase 1 (Extraction) → Phase 2 (Position Mapping)."""
        # Simulate Phase 1 output
        marked_code = "class[SPACE]Solution[SPACE]{[NEWLINE]\n[SPACE][SPACE]int[SPACE]solve()[SPACE]{[NEWLINE]\n[SPACE][SPACE][SPACE][SPACE]return[SPACE]42[NEWLINE]\n[SPACE][SPACE]}[NEWLINE]\n};"
        
        # Phase 2: Position Mapping
        mapper = PositionMapper(marked_code)
        clean_code = mapper.get_clean_code()
        
        # Verify clean code is correct
        expected = "class Solution {\n  int solve() {\n    return 42\n  }\n};"
        self.assertEqual(clean_code, expected)
        
        # Verify position mapping works
        # Line 3, col 15 should be after "42" (missing semicolon position)
        keystroke_count = mapper.get_keystroke_count(3, 15)
        self.assertIsInstance(keystroke_count, int)
        self.assertGreater(keystroke_count, 0)
        
        print(f"✓ Phase 1→2 Integration: {len(marked_code)} marked → {len(clean_code)} clean")
        print(f"  Position (3,15) = {keystroke_count} keystrokes")
    
    def test_phase2_to_phase3_integration(self):
        """Test Phase 2 (Position Mapping) → Phase 3 (Error Analysis)."""
        # Phase 2 output
        marked_code = "int[SPACE]x[SPACE]=[SPACE]5"
        mapper = PositionMapper(marked_code)
        clean_code = mapper.get_clean_code()
        
        self.assertEqual(clean_code, "int x = 5")
        
        # Phase 3 would analyze this clean code
        # (Mocked for unit test, but demonstrates data flow)
        mock_client = Mock()
        analyzer = ErrorAnalyzer(mock_client)
        
        # Mock GPT response
        mock_response = '''{
            "errors": [{
                "line": 1,
                "column": 10,
                "error_type": "syntax",
                "description": "missing semicolon",
                "fix_type": "insert",
                "fix_content": ";",
                "delete_count": 0,
                "priority": 1
            }],
            "has_errors": true
        }'''
        mock_client.generate_sync.return_value = mock_response
        
        errors = analyzer.analyze(clean_code, "cpp")
        
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0].line, 1)
        self.assertEqual(errors[0].column, 10)
        self.assertEqual(errors[0].fix_content, ";")
        
        # Now use position mapper to get keystroke count
        keystroke_count = mapper.get_keystroke_count(errors[0].line, errors[0].column)
        
        print(f"✓ Phase 2→3 Integration: Found error at ({errors[0].line},{errors[0].column})")
        print(f"  Keystroke count: {keystroke_count}")
    
    @patch('core.error_corrector.send_unicode_char')
    @patch('core.error_corrector.send_backspace')
    @patch('core.error_corrector.send_virtual_key')
    def test_phase3_to_phase4_integration(self, mock_send_vk, mock_send_backspace, mock_send_unicode):
        """Test Phase 3 (Error Analysis) → Phase 4 (Error Correction)."""
        # Phase 3 output (ErrorInfo)
        error = ErrorInfo(
            line=2,
            column=15,
            error_type="syntax",
            description="missing semicolon",
            fix_type="insert",
            fix_content=";",
            delete_count=0,
            priority=1
        )
        
        # Position mapper to convert position to keystrokes
        marked_code = "int[SPACE]main()[SPACE]{[NEWLINE]\n[SPACE][SPACE]return[SPACE]0[NEWLINE]\n}"
        mapper = PositionMapper(marked_code)
        keystroke_count = mapper.get_keystroke_count(error.line, error.column)
        
        # Phase 4: Navigation and Fix
        mock_client = Mock()
        corrector = ErrorCorrector(mock_client)
        corrector._navigate_and_fix(keystroke_count, error)
        
        # Verify navigation and fix occurred
        self.assertGreater(mock_send_vk.call_count, 0)
        mock_send_unicode.assert_called_with(';')
        
        print(f"✓ Phase 3→4 Integration: Navigated {keystroke_count} keystrokes")
        print(f"  Applied fix: {error.fix_type} '{error.fix_content}'")
    
    @patch('core.error_corrector.CodeExtractor')
    @patch('core.error_corrector.ErrorAnalyzer')
    @patch('core.error_corrector.send_unicode_char')
    @patch('core.error_corrector.send_virtual_key')
    def test_complete_pipeline_simulation(self, mock_send_vk, mock_send_unicode, 
                                          mock_analyzer_class, mock_extractor_class):
        """Test complete pipeline: Extract → Map → Analyze → Navigate → Fix."""
        # Simulate Phase 1: Extraction
        marked_code = "int[SPACE]main()[SPACE]{[NEWLINE]\n[SPACE][SPACE]return[SPACE]0[NEWLINE]\n}"
        original_code = "int main() {\n  return 0\n}"
        
        mock_extractor = Mock()
        mock_extractor.extract.return_value = ExtractionResult(
            success=True,
            marked_code=marked_code,
            original_code=original_code,
            method_used="Monaco",
            platform="leetcode",
            error=None
        )
        mock_extractor_class.return_value = mock_extractor
        
        # Simulate Phase 3: Error Analysis
        mock_analyzer = Mock()
        error = ErrorInfo(
            line=2,
            column=15,  # After "return 0"
            error_type="syntax",
            description="missing semicolon",
            fix_type="insert",
            fix_content=";",
            delete_count=0,
            priority=1
        )
        mock_analyzer.analyze.return_value = [error]
        mock_analyzer_class.return_value = mock_analyzer
        
        # Run complete pipeline
        mock_client = Mock()
        corrector = ErrorCorrector(mock_client)
        result = corrector.run()
        
        # Verify results
        self.assertTrue(result.success)
        self.assertEqual(result.errors_found, 1)
        self.assertEqual(result.errors_fixed, 1)
        self.assertIn("semicolon", result.message)
        
        # Verify all phases executed
        mock_extractor.extract.assert_called_once()
        mock_analyzer.analyze.assert_called_once()
        mock_send_vk.assert_called()  # Navigation
        mock_send_unicode.assert_called_with(';')  # Fix
        
        print("✓ Complete Pipeline Integration: All 5 stages executed successfully")
        print(f"  Result: {result.message}")


# ============================================================
# Stress Tests
# ============================================================

class TestStressScenarios(unittest.TestCase):
    """Test edge cases and stress scenarios."""
    
    def test_large_file_position_mapping(self):
        """Test position mapping with a large file."""
        # Generate large marked code
        lines = []
        for i in range(100):
            lines.append(f"int[SPACE]x{i}[SPACE]=[SPACE]{i};[NEWLINE]\n")
        marked_code = "".join(lines)
        
        mapper = PositionMapper(marked_code)
        
        # Verify last line mapping
        keystroke_count = mapper.get_keystroke_count(100, 1)
        self.assertIsInstance(keystroke_count, int)
        self.assertGreater(keystroke_count, 0)
        
        print(f"✓ Stress Test: Mapped 100-line file")
        print(f"  Total keystrokes: {mapper.get_total_keystrokes()}")
    
    def test_multiple_errors_priority_sorting(self):
        """Test that multiple errors are sorted by priority."""
        mock_client = Mock()
        analyzer = ErrorAnalyzer(mock_client)
        
        # Mock response with multiple errors
        mock_response = '''{
            "errors": [
                {
                    "line": 1, "column": 5,
                    "error_type": "style", "description": "style issue",
                    "fix_type": "replace", "fix_content": "x", "delete_count": 1,
                    "priority": 3
                },
                {
                    "line": 2, "column": 10,
                    "error_type": "syntax", "description": "missing semicolon",
                    "fix_type": "insert", "fix_content": ";", "delete_count": 0,
                    "priority": 1
                },
                {
                    "line": 3, "column": 15,
                    "error_type": "logic", "description": "logic error",
                    "fix_type": "replace", "fix_content": "==", "delete_count": 1,
                    "priority": 2
                }
            ],
            "has_errors": true
        }'''
        mock_client.generate_sync.return_value = mock_response
        
        errors = analyzer.analyze("code", "cpp")
        
        # Verify sorting (priority 1 should be first)
        self.assertEqual(len(errors), 3)
        self.assertEqual(errors[0].priority, 1)  # Highest priority
        self.assertEqual(errors[1].priority, 2)
        self.assertEqual(errors[2].priority, 3)  # Lowest priority
        
        print("✓ Stress Test: Multiple errors sorted correctly")
        print(f"  Priority order: {[e.priority for e in errors]}")
    
    def test_complex_whitespace_patterns(self):
        """Test position mapping with complex whitespace."""
        # Mix of tabs, spaces, newlines
        marked_code = "[TAB]if[SPACE](x)[SPACE]{[NEWLINE]\n[TAB][TAB]return[SPACE]true;[NEWLINE]\n[TAB]}[NEWLINE]\n"
        
        mapper = PositionMapper(marked_code)
        clean_code = mapper.get_clean_code()
        
        # Verify clean code
        self.assertIn('\t', clean_code)
        self.assertIn(' ', clean_code)
        self.assertIn('\n', clean_code)
        
        # Verify position mapping
        keystroke_count = mapper.get_keystroke_count(2, 10)
        self.assertGreater(keystroke_count, 0)
        
        print("✓ Stress Test: Complex whitespace handled correctly")
        print(f"  Clean code length: {len(clean_code)}")


# ============================================================
# Run Tests
# ============================================================

if __name__ == "__main__":
    print("\n" + "="*60)
    print("PhantomKey Complete Pipeline - Integration Tests")
    print("Testing Phases 1-4 Integration")
    print("="*60 + "\n")
    
    # Run tests with verbose output
    unittest.main(verbosity=2)
