# ============================================================
# PhantomKey - Error Analyzer Tests
# ============================================================
# Unit tests for Phase 3: Error Analyzer Module
# ============================================================

import sys
import os
import unittest
from unittest.mock import Mock, MagicMock
import json

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ai.error_analyzer import ErrorAnalyzer, ErrorInfo, format_error_report


class TestErrorInfo(unittest.TestCase):
    """Test ErrorInfo dataclass."""
    
    def test_error_info_creation(self):
        """Test creating ErrorInfo object."""
        error = ErrorInfo(
            line=3,
            column=18,
            error_type="syntax",
            description="missing semicolon",
            fix_type="insert",
            fix_content=";",
            delete_count=0,
            priority=1
        )
        
        self.assertEqual(error.line, 3)
        self.assertEqual(error.column, 18)
        self.assertEqual(error.error_type, "syntax")
        self.assertEqual(error.description, "missing semicolon")
        self.assertEqual(error.fix_type, "insert")
        self.assertEqual(error.fix_content, ";")
        self.assertEqual(error.delete_count, 0)
        self.assertEqual(error.priority, 1)
    
    def test_error_info_with_delete(self):
        """Test ErrorInfo for delete operation."""
        error = ErrorInfo(
            line=5,
            column=10,
            error_type="syntax",
            description="extra semicolon",
            fix_type="delete",
            fix_content="",
            delete_count=1,
            priority=2
        )
        
        self.assertEqual(error.fix_type, "delete")
        self.assertEqual(error.delete_count, 1)
        self.assertEqual(error.fix_content, "")
    
    def test_error_info_with_replace(self):
        """Test ErrorInfo for replace operation."""
        error = ErrorInfo(
            line=2,
            column=5,
            error_type="syntax",
            description="wrong operator",
            fix_type="replace",
            fix_content="==",
            delete_count=1,
            priority=1
        )
        
        self.assertEqual(error.fix_type, "replace")
        self.assertEqual(error.fix_content, "==")
        self.assertEqual(error.delete_count, 1)


class TestMessageBuilder(unittest.TestCase):
    """Test message building for GPT API."""
    
    def setUp(self):
        """Set up mock client."""
        self.mock_client = Mock()
        self.analyzer = ErrorAnalyzer(self.mock_client)
    
    def test_build_messages_structure(self):
        """Test that messages are built correctly."""
        code = "int main() { return 0; }"
        messages = self.analyzer._build_messages(code, "cpp")
        
        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0]["role"], "system")
        self.assertEqual(messages[1]["role"], "user")
        self.assertIn("cpp", messages[1]["content"])
        self.assertIn(code, messages[1]["content"])
    
    def test_build_messages_different_languages(self):
        """Test message building for different languages."""
        test_cases = [
            ("python", "def foo(): pass"),
            ("java", "public class Main {}"),
            ("javascript", "function test() {}")
        ]
        
        for lang, code in test_cases:
            messages = self.analyzer._build_messages(code, lang)
            self.assertIn(lang, messages[1]["content"])
            self.assertIn(code, messages[1]["content"])


class TestResponseParsing(unittest.TestCase):
    """Test JSON response parsing."""
    
    def setUp(self):
        """Set up mock client."""
        self.mock_client = Mock()
        self.analyzer = ErrorAnalyzer(self.mock_client)
    
    def test_parse_valid_response(self):
        """Test parsing valid JSON response from specification."""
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
        
        errors = self.analyzer._parse_response(response)
        
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0].line, 3)
        self.assertEqual(errors[0].column, 18)
        self.assertEqual(errors[0].fix_type, "insert")
        self.assertEqual(errors[0].fix_content, ";")
    
    def test_parse_no_errors(self):
        """Test parsing response with no errors."""
        response = '{"errors": [], "has_errors": false}'
        
        errors = self.analyzer._parse_response(response)
        
        self.assertEqual(len(errors), 0)
    
    def test_parse_markdown_wrapped_json(self):
        """Test parsing JSON wrapped in markdown code blocks."""
        response = '''```json
        {
            "errors": [
                {
                    "line": 1,
                    "column": 5,
                    "error_type": "syntax",
                    "description": "test error",
                    "fix_type": "insert",
                    "fix_content": "x",
                    "delete_count": 0,
                    "priority": 1
                }
            ],
            "has_errors": true
        }
        ```'''
        
        errors = self.analyzer._parse_response(response)
        
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0].description, "test error")
    
    def test_parse_generic_code_block(self):
        """Test parsing JSON in generic code blocks."""
        response = '''```
        {
            "errors": [],
            "has_errors": false
        }
        ```'''
        
        errors = self.analyzer._parse_response(response)
        self.assertEqual(len(errors), 0)
    
    def test_parse_multiple_errors(self):
        """Test parsing multiple errors."""
        response = '''{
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
                },
                {
                    "line": 5,
                    "column": 10,
                    "error_type": "syntax",
                    "description": "extra brace",
                    "fix_type": "delete",
                    "fix_content": "",
                    "delete_count": 1,
                    "priority": 2
                }
            ],
            "has_errors": true
        }'''
        
        errors = self.analyzer._parse_response(response)
        
        self.assertEqual(len(errors), 2)
        self.assertEqual(errors[0].priority, 1)
        self.assertEqual(errors[1].priority, 2)
    
    def test_parse_priority_sorting(self):
        """Test that errors are sorted by priority."""
        response = '''{
            "errors": [
                {
                    "line": 5,
                    "column": 1,
                    "error_type": "style",
                    "description": "minor issue",
                    "fix_type": "insert",
                    "fix_content": " ",
                    "delete_count": 0,
                    "priority": 3
                },
                {
                    "line": 3,
                    "column": 1,
                    "error_type": "syntax",
                    "description": "critical error",
                    "fix_type": "insert",
                    "fix_content": ";",
                    "delete_count": 0,
                    "priority": 1
                }
            ],
            "has_errors": true
        }'''
        
        errors = self.analyzer._parse_response(response)
        
        # Should be sorted by priority (1 before 3)
        self.assertEqual(errors[0].priority, 1)
        self.assertEqual(errors[0].description, "critical error")
        self.assertEqual(errors[1].priority, 3)
        self.assertEqual(errors[1].description, "minor issue")
    
    def test_parse_invalid_json(self):
        """Test handling of invalid JSON."""
        response = "This is not JSON at all!"
        
        errors = self.analyzer._parse_response(response)
        
        # Should return empty list, not crash
        self.assertEqual(len(errors), 0)
    
    def test_parse_missing_required_fields(self):
        """Test handling of JSON with missing fields."""
        response = '''{
            "errors": [
                {
                    "line": 3,
                    "description": "error without column"
                }
            ],
            "has_errors": true
        }'''
        
        errors = self.analyzer._parse_response(response)
        
        # Should skip malformed error
        self.assertEqual(len(errors), 0)
    
    def test_parse_optional_fields(self):
        """Test that optional fields use defaults."""
        response = '''{
            "errors": [
                {
                    "line": 1,
                    "column": 1,
                    "description": "test",
                    "fix_type": "insert",
                    "fix_content": "x"
                }
            ],
            "has_errors": true
        }'''
        
        errors = self.analyzer._parse_response(response)
        
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0].error_type, "syntax")  # Default
        self.assertEqual(errors[0].delete_count, 0)  # Default
        self.assertEqual(errors[0].priority, 1)  # Default


class TestErrorAnalyzer(unittest.TestCase):
    """Test ErrorAnalyzer class functionality."""
    
    def test_analyze_with_mock_client(self):
        """Test analyze method with mocked client."""
        mock_client = Mock()
        mock_client.generate_sync.return_value = '''{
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
        }'''
        
        analyzer = ErrorAnalyzer(mock_client)
        errors = analyzer.analyze("test code", "cpp")
        
        # Verify client was called correctly
        mock_client.generate_sync.assert_called_once()
        call_args = mock_client.generate_sync.call_args
        messages = call_args[0][0]
        
        self.assertEqual(len(messages), 2)
        self.assertIn("cpp", messages[1]["content"])
        
        # Verify errors parsed correctly
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0].line, 3)
    
    def test_analyze_handles_client_error(self):
        """Test that analyze handles client errors gracefully."""
        mock_client = Mock()
        mock_client.generate_sync.side_effect = Exception("API Error")
        
        analyzer = ErrorAnalyzer(mock_client)
        errors = analyzer.analyze("test code", "cpp")
        
        # Should return empty list, not crash
        self.assertEqual(len(errors), 0)


class TestFormatErrorReport(unittest.TestCase):
    """Test error report formatting."""
    
    def test_format_no_errors(self):
        """Test formatting when no errors."""
        report = format_error_report([])
        self.assertIn("No errors", report)
    
    def test_format_single_error(self):
        """Test formatting single error."""
        error = ErrorInfo(
            line=3,
            column=18,
            error_type="syntax",
            description="missing semicolon",
            fix_type="insert",
            fix_content=";",
            delete_count=0,
            priority=1
        )
        
        report = format_error_report([error])
        
        self.assertIn("1 error", report)
        self.assertIn("Line 3", report)
        self.assertIn("Column 18", report)
        self.assertIn("missing semicolon", report)
        self.assertIn("insert", report)
    
    def test_format_multiple_errors(self):
        """Test formatting multiple errors."""
        errors = [
            ErrorInfo(1, 1, "syntax", "error1", "insert", "x", 0, 1),
            ErrorInfo(2, 2, "syntax", "error2", "delete", "", 1, 2),
        ]
        
        report = format_error_report(errors)
        
        self.assertIn("2 error", report)
        self.assertIn("error1", report)
        self.assertIn("error2", report)
    
    def test_format_different_fix_types(self):
        """Test formatting different fix types."""
        test_cases = [
            ("insert", ";", 0),
            ("delete", "", 3),
            ("replace", "==", 1),
        ]
        
        for fix_type, content, count in test_cases:
            error = ErrorInfo(
                line=1,
                column=1,
                error_type="syntax",
                description="test",
                fix_type=fix_type,
                fix_content=content,
                delete_count=count,
                priority=1
            )
            
            report = format_error_report([error])
            self.assertIn(fix_type, report)


def run_all_tests():
    """Run all unit tests."""
    print("\n" + "="*70)
    print("🚀 PhantomKey Error Analyzer - Unit Tests")
    print("="*70)
    print("\nPhase 3 Testing: Error Analyzer Module")
    print("Tests cover dataclass, parsing, formatting, and integration")
    
    # Create test suite
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Add all test classes
    suite.addTests(loader.loadTestsFromTestCase(TestErrorInfo))
    suite.addTests(loader.loadTestsFromTestCase(TestMessageBuilder))
    suite.addTests(loader.loadTestsFromTestCase(TestResponseParsing))
    suite.addTests(loader.loadTestsFromTestCase(TestErrorAnalyzer))
    suite.addTests(loader.loadTestsFromTestCase(TestFormatErrorReport))
    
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
    
    print("\n💡 Integration with Phase 1 & 2:")
    print("  from utils.code_extractor import CodeExtractor")
    print("  from utils.position_mapper import PositionMapper")
    print("  from ai.error_analyzer import ErrorAnalyzer")
    print("  from ai.api_client import AIClient")
    print("  ")
    print("  # Extract code")
    print("  extractor = CodeExtractor()")
    print("  result = extractor.extract()")
    print("  ")
    print("  # Map positions")
    print("  mapper = PositionMapper(result.marked_code)")
    print("  clean_code = mapper.get_clean_code()")
    print("  ")
    print("  # Analyze errors")
    print("  client = AIClient()")
    print("  analyzer = ErrorAnalyzer(client)")
    print("  errors = analyzer.analyze(clean_code, language='cpp')")
    print("  ")
    print("  # Navigate to fix")
    print("  for error in errors:")
    print("      keystrokes = mapper.get_keystroke_count(error.line, error.column)")
    
    sys.exit(0 if success else 1)
