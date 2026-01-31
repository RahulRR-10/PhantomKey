# ============================================================
# PhantomKey - Error Corrector Tests
# ============================================================
# Tests for Phase 4 of the Error Correction Pipeline
# ============================================================

import unittest
from unittest.mock import Mock, MagicMock, patch, call
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.error_corrector import ErrorCorrector, CorrectionResult
from utils.code_extractor import ExtractionResult
from utils.position_mapper import PositionMapper
from ai.error_analyzer import ErrorInfo


# ============================================================
# Test 1: CorrectionResult Dataclass
# ============================================================

class TestCorrectionResult(unittest.TestCase):
    """Test the CorrectionResult dataclass."""
    
    def test_success_result(self):
        """Test creating a successful result."""
        result = CorrectionResult(
            success=True,
            errors_found=2,
            errors_fixed=1,
            message="Fixed: missing semicolon"
        )
        
        self.assertTrue(result.success)
        self.assertEqual(result.errors_found, 2)
        self.assertEqual(result.errors_fixed, 1)
        self.assertIn("semicolon", result.message)
    
    def test_failure_result(self):
        """Test creating a failure result."""
        result = CorrectionResult(
            success=False,
            errors_found=0,
            errors_fixed=0,
            message="Extraction failed: timeout"
        )
        
        self.assertFalse(result.success)
        self.assertEqual(result.errors_found, 0)
        self.assertEqual(result.errors_fixed, 0)
        self.assertIn("timeout", result.message)


# ============================================================
# Test 2: Language Detection
# ============================================================

class TestLanguageDetection(unittest.TestCase):
    """Test the _detect_language method."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.mock_client = Mock()
        self.corrector = ErrorCorrector(self.mock_client)
    
    def test_detect_cpp_from_includes(self):
        """Test C++ detection from #include."""
        code = "#include <iostream>\nint main() { return 0; }"
        language = self.corrector._detect_language(code, "unknown")
        self.assertEqual(language, "cpp")
    
    def test_detect_cpp_from_std(self):
        """Test C++ detection from std:: namespace."""
        code = "std::vector<int> nums;\nstd::cout << 'test';"
        language = self.corrector._detect_language(code, "unknown")
        self.assertEqual(language, "cpp")
    
    def test_detect_cpp_from_cout(self):
        """Test C++ detection from cout."""
        code = "int main() {\n    cout << 'Hello';\n}"
        language = self.corrector._detect_language(code, "unknown")
        self.assertEqual(language, "cpp")
    
    def test_detect_java_from_main(self):
        """Test Java detection from main method."""
        code = "public static void main(String[] args) { }"
        language = self.corrector._detect_language(code, "unknown")
        self.assertEqual(language, "java")
    
    def test_detect_java_from_system_out(self):
        """Test Java detection from System.out."""
        code = "System.out.println('test');"
        language = self.corrector._detect_language(code, "unknown")
        self.assertEqual(language, "java")
    
    def test_detect_python_from_def(self):
        """Test Python detection from def keyword."""
        code = "def solve(self):\n    return 42"
        language = self.corrector._detect_language(code, "unknown")
        self.assertEqual(language, "python")
    
    def test_detect_javascript_from_function(self):
        """Test JavaScript detection from function keyword."""
        code = "function solve() { return 42; }"
        language = self.corrector._detect_language(code, "unknown")
        self.assertEqual(language, "javascript")
    
    def test_detect_javascript_from_arrow(self):
        """Test JavaScript detection from arrow function."""
        code = "const solve = () => { return 42; }"
        language = self.corrector._detect_language(code, "unknown")
        self.assertEqual(language, "javascript")
    
    def test_detect_javascript_from_console(self):
        """Test JavaScript detection from console.log."""
        code = "console.log('test');"
        language = self.corrector._detect_language(code, "unknown")
        self.assertEqual(language, "javascript")
    
    def test_leetcode_cpp_detection(self):
        """Test LeetCode C++ detection."""
        code = "class Solution {\npublic:\n    int solve() { return 0; }\n};"
        language = self.corrector._detect_language(code, "leetcode")
        self.assertEqual(language, "cpp")
    
    def test_leetcode_java_detection(self):
        """Test LeetCode Java detection."""
        code = "public class Solution {\n    public int solve() { return 0; }\n}"
        language = self.corrector._detect_language(code, "leetcode")
        self.assertEqual(language, "java")
    
    def test_leetcode_python_detection(self):
        """Test LeetCode Python detection."""
        code = "class Solution:\n    def solve(self):\n        return 0"
        language = self.corrector._detect_language(code, "leetcode")
        self.assertEqual(language, "python")
    
    def test_default_fallback(self):
        """Test default fallback to C++."""
        code = "some random text"
        language = self.corrector._detect_language(code, "unknown")
        self.assertEqual(language, "cpp")


# ============================================================
# Test 3: Pipeline Integration (Mocked)
# ============================================================

class TestErrorCorrectorPipeline(unittest.TestCase):
    """Test the complete pipeline with mocked components."""
    
    def setUp(self):
        """Set up test fixtures with mocks."""
        self.mock_client = Mock()
        self.corrector = ErrorCorrector(self.mock_client, countdown=0)
    
    @patch('core.error_corrector.CodeExtractor')
    def test_extraction_failure(self, mock_extractor_class):
        """Test handling of extraction failure."""
        # Mock extraction failure
        mock_extractor = Mock()
        mock_extractor.extract.return_value = ExtractionResult(
            success=False,
            marked_code="",
            original_code="",
            method_used="",
            platform="",
            error="Connection timeout"
        )
        mock_extractor_class.return_value = mock_extractor
        
        corrector = ErrorCorrector(self.mock_client)
        result = corrector.run()
        
        self.assertFalse(result.success)
        self.assertEqual(result.errors_found, 0)
        self.assertEqual(result.errors_fixed, 0)
        self.assertIn("timeout", result.message)
    
    @patch('core.error_corrector.send_unicode_char')
    @patch('core.error_corrector.send_virtual_key')
    @patch('core.error_corrector.CodeExtractor')
    @patch('core.error_corrector.ErrorAnalyzer')
    def test_no_errors_found(self, mock_analyzer_class, mock_extractor_class,
                             mock_send_vk, mock_send_unicode):
        """Test handling when no errors are found."""
        # Mock successful extraction
        mock_extractor = Mock()
        mock_extractor.extract.return_value = ExtractionResult(
            success=True,
            marked_code="int[SPACE]main()[SPACE]{[NEWLINE]\n[SPACE][SPACE]return[SPACE]0;[NEWLINE]\n}",
            original_code="int main() {\n  return 0;\n}",
            method_used="Monaco",
            platform="leetcode",
            error=None
        )
        mock_extractor_class.return_value = mock_extractor
        
        # Mock analyzer returning no errors
        mock_analyzer = Mock()
        mock_analyzer.analyze.return_value = []
        mock_analyzer_class.return_value = mock_analyzer
        
        corrector = ErrorCorrector(self.mock_client)
        result = corrector.run()
        
        self.assertTrue(result.success)
        self.assertEqual(result.errors_found, 0)
        self.assertEqual(result.errors_fixed, 0)
        self.assertIn("No errors", result.message)
        
        # Verify no navigation/fixing occurred
        mock_send_vk.assert_not_called()
        mock_send_unicode.assert_not_called()
    
    @patch('core.error_corrector.send_unicode_char')
    @patch('core.error_corrector.send_virtual_key')
    @patch('core.error_corrector.CodeExtractor')
    @patch('core.error_corrector.ErrorAnalyzer')
    def test_successful_error_fix_insert(self, mock_analyzer_class, mock_extractor_class,
                                         mock_send_vk, mock_send_unicode):
        """Test successful error correction with insert fix."""
        # Mock successful extraction
        marked = "class[SPACE]Solution[SPACE]{[NEWLINE]\n[SPACE][SPACE]int[SPACE]x[NEWLINE]\n};"
        original = "class Solution {\n  int x\n};"
        
        mock_extractor = Mock()
        mock_extractor.extract.return_value = ExtractionResult(
            success=True,
            marked_code=marked,
            original_code=original,
            method_used="Monaco",
            platform="leetcode",
            error=None
        )
        mock_extractor_class.return_value = mock_extractor
        
        # Mock analyzer finding missing semicolon
        mock_analyzer = Mock()
        error = ErrorInfo(
            line=2,
            column=8,  # After 'x'
            error_type="syntax",
            description="missing semicolon",
            fix_type="insert",
            fix_content=";",
            delete_count=0,
            priority=1
        )
        mock_analyzer.analyze.return_value = [error]
        mock_analyzer_class.return_value = mock_analyzer
        
        corrector = ErrorCorrector(self.mock_client)
        result = corrector.run()
        
        self.assertTrue(result.success)
        self.assertEqual(result.errors_found, 1)
        self.assertEqual(result.errors_fixed, 1)
        self.assertIn("semicolon", result.message)
        
        # Verify navigation occurred (Ctrl key + Home key + arrows + insert)
        mock_send_vk.assert_called()     # Multiple virtual keys (Ctrl, Home, Right arrows)
        mock_send_unicode.assert_called_with(';')  # Insert semicolon
    
    @patch('core.error_corrector.send_backspace')
    @patch('core.error_corrector.send_virtual_key')
    @patch('core.error_corrector.CodeExtractor')
    @patch('core.error_corrector.ErrorAnalyzer')
    def test_successful_error_fix_delete(self, mock_analyzer_class, mock_extractor_class,
                                         mock_send_vk, mock_send_backspace):
        """Test successful error correction with delete fix."""
        # Mock extraction
        marked = "int[SPACE]x[SPACE]==[SPACE]5;"
        
        mock_extractor = Mock()
        mock_extractor.extract.return_value = ExtractionResult(
            success=True,
            marked_code=marked,
            original_code="int x == 5;",
            method_used="Monaco",
            platform="leetcode",
            error=None
        )
        mock_extractor_class.return_value = mock_extractor
        
        # Mock analyzer finding extra equals
        mock_analyzer = Mock()
        error = ErrorInfo(
            line=1,
            column=8,
            error_type="syntax",
            description="extra equals sign",
            fix_type="delete",
            fix_content="",
            delete_count=1,
            priority=1
        )
        mock_analyzer.analyze.return_value = [error]
        mock_analyzer_class.return_value = mock_analyzer
        
        corrector = ErrorCorrector(self.mock_client)
        result = corrector.run()
        
        self.assertTrue(result.success)
        self.assertEqual(result.errors_fixed, 1)
        mock_send_backspace.assert_called_with(1)
    
    @patch('core.error_corrector.send_unicode_char')
    @patch('core.error_corrector.send_backspace')
    @patch('core.error_corrector.send_virtual_key')
    @patch('core.error_corrector.CodeExtractor')
    @patch('core.error_corrector.ErrorAnalyzer')
    def test_successful_error_fix_replace(self, mock_analyzer_class, mock_extractor_class,
                                          mock_send_vk, mock_send_backspace,
                                          mock_send_unicode):
        """Test successful error correction with replace fix."""
        # Mock extraction
        marked = "int[SPACE]x[SPACE]=[SPACE]5;"
        
        mock_extractor = Mock()
        mock_extractor.extract.return_value = ExtractionResult(
            success=True,
            marked_code=marked,
            original_code="int x = 5;",
            method_used="Monaco",
            platform="leetcode",
            error=None
        )
        mock_extractor_class.return_value = mock_extractor
        
        # Mock analyzer suggesting to replace = with ==
        mock_analyzer = Mock()
        error = ErrorInfo(
            line=1,
            column=7,
            error_type="logic",
            description="assignment in condition",
            fix_type="replace",
            fix_content="==",
            delete_count=1,
            priority=2
        )
        mock_analyzer.analyze.return_value = [error]
        mock_analyzer_class.return_value = mock_analyzer
        
        corrector = ErrorCorrector(self.mock_client)
        result = corrector.run()
        
        self.assertTrue(result.success)
        self.assertEqual(result.errors_fixed, 1)
        mock_send_backspace.assert_called_with(1)
        # Should insert both '=' characters
        self.assertEqual(mock_send_unicode.call_count, 2)


# ============================================================
# Test 4: Navigation Testing
# ============================================================

class TestNavigationAndFix(unittest.TestCase):
    """Test the _navigate_and_fix method."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.mock_client = Mock()
        self.corrector = ErrorCorrector(self.mock_client)
    
    @patch('core.error_corrector.send_unicode_char')
    @patch('core.error_corrector.send_virtual_key')
    def test_navigate_short_distance(self, mock_send_vk, mock_send_unicode):
        """Test navigation for short keystroke count."""
        error = ErrorInfo(
            line=1, column=5,
            error_type="syntax",
            description="test",
            fix_type="insert",
            fix_content=";",
            delete_count=0,
            priority=1
        )
        
        self.corrector._navigate_and_fix(10, error)
        
        # Verify Ctrl key pressed, Home key pressed, Ctrl released
        # Then 10 right arrows, then insertion
        # Total: 3 (Ctrl+Home) + 10 (arrows) = 13 virtual key calls
        self.assertGreaterEqual(mock_send_vk.call_count, 10)
        
        # Verify insertion
        mock_send_unicode.assert_called_once_with(';')
    
    @patch('core.error_corrector.send_unicode_char')
    @patch('core.error_corrector.send_virtual_key')
    def test_navigate_long_distance(self, mock_send_vk, mock_send_unicode):
        """Test navigation for long keystroke count (with progress indicator)."""
        error = ErrorInfo(
            line=10, column=50,
            error_type="syntax",
            description="test",
            fix_type="insert",
            fix_content=";",
            delete_count=0,
            priority=1
        )
        
        self.corrector._navigate_and_fix(100, error)
        
        # Verify many virtual key calls (Ctrl, Home, 100 arrows)
        self.assertGreaterEqual(mock_send_vk.call_count, 100)
    
    @patch('core.error_corrector.send_backspace')
    @patch('core.error_corrector.send_virtual_key')
    def test_delete_fix(self, mock_send_vk, mock_send_backspace):
        """Test delete fix type."""
        error = ErrorInfo(
            line=1, column=5,
            error_type="syntax",
            description="extra char",
            fix_type="delete",
            fix_content="",
            delete_count=3,
            priority=1
        )
        
        self.corrector._navigate_and_fix(5, error)
        
        # Verify backspace called with count
        mock_send_backspace.assert_called_once_with(3)
    
    @patch('core.error_corrector.send_unicode_char')
    @patch('core.error_corrector.send_backspace')
    @patch('core.error_corrector.send_virtual_key')
    def test_replace_fix_multichar(self, mock_send_vk, 
                                    mock_send_backspace, mock_send_unicode):
        """Test replace fix with multiple characters."""
        error = ErrorInfo(
            line=1, column=5,
            error_type="syntax",
            description="wrong operator",
            fix_type="replace",
            fix_content="!=",
            delete_count=1,
            priority=1
        )
        
        self.corrector._navigate_and_fix(5, error)
        
        # Verify delete then insert
        mock_send_backspace.assert_called_once_with(1)
        self.assertEqual(mock_send_unicode.call_count, 2)
        mock_send_unicode.assert_any_call('!')
        mock_send_unicode.assert_any_call('=')


# ============================================================
# Run Tests
# ============================================================


# ============================================================
# Phase 8: Position Mapper Tests
# ============================================================

class TestPositionMapper(unittest.TestCase):
    """Test position mapping accuracy."""
    
    def test_simple_mapping(self):
        """Test basic position mapping with space and newline."""
        marked = "hello[SPACE]world[NEWLINE]\n"
        mapper = PositionMapper(marked)
        
        self.assertEqual(mapper.get_clean_code(), "hello world\n")
        self.assertEqual(mapper.get_keystroke_count(1, 1), 0)  # Start
        self.assertEqual(mapper.get_keystroke_count(1, 6), 5)  # After 'hello'
        self.assertEqual(mapper.get_keystroke_count(1, 7), 6)  # After space
    
    def test_multiline_mapping(self):
        """Test position mapping across multiple lines."""
        marked = "line1[NEWLINE]\nline2[NEWLINE]\n"
        mapper = PositionMapper(marked)
        
        self.assertEqual(mapper.get_keystroke_count(2, 1), 6)  # Start of line 2
    
    def test_tabs_and_spaces(self):
        """Test position mapping with tabs and spaces."""
        marked = "[TAB]x[SPACE]=[SPACE]1[NEWLINE]\n"
        mapper = PositionMapper(marked)
        
        self.assertEqual(mapper.get_keystroke_count(1, 1), 0)   # Tab position
        self.assertEqual(mapper.get_keystroke_count(1, 2), 1)   # 'x' position
        self.assertEqual(mapper.get_keystroke_count(1, 5), 4)   # '1' position


# ============================================================
# Phase 8: Error Analyzer Parsing Tests
# ============================================================

class TestErrorAnalyzerParsing(unittest.TestCase):
    """Test error response parsing."""
    
    def test_parse_valid_response(self):
        """Test parsing a valid error response from GPT."""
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
        
        from ai.error_analyzer import ErrorAnalyzer
        analyzer = ErrorAnalyzer(None)  # Client not needed for parsing
        errors = analyzer._parse_response(response)
        
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0].line, 3)
        self.assertEqual(errors[0].column, 18)
        self.assertEqual(errors[0].fix_type, "insert")
        self.assertEqual(errors[0].fix_content, ";")


# ============================================================

if __name__ == "__main__":
    print("\n" + "="*60)
    print("PhantomKey Error Corrector - All Tests")
    print("="*60 + "\n")
    
    # Run tests
    unittest.main(verbosity=2)
