# ============================================================
# PhantomKey v6.0 - Smart Closure Protocol Tests
# ============================================================
# Tests for [ACTION:STEP_OVER] token parsing and navigation.
# ============================================================

import sys
import os
import unittest

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.ghost_hand import GhostHand, SolutionBuffer
from utils.text_sanitizer import convert_braces_to_navigation


class TestBraceToNavigationConversion(unittest.TestCase):
    """Test automatic conversion of closing braces to navigation tokens."""
    
    def test_simple_braces_converted(self):
        """Test simple closing braces are converted to [ACTION:STEP_OVER]."""
        code = "if (x > 0) { return true; }"
        result = convert_braces_to_navigation(code, smart_ide=True)
        
        self.assertNotIn('}', result)
        self.assertIn('[ACTION:STEP_OVER]', result)
    
    def test_nested_braces_all_converted(self):
        """Test all nested closing braces are converted."""
        code = """class Solution {
    int solve() {
        if (x > 0) {
            return 1;
        }
    }
};"""
        result = convert_braces_to_navigation(code, smart_ide=True)
        
        # Should have 3 step-over tokens (one for each closing brace)
        self.assertEqual(result.count('[ACTION:STEP_OVER]'), 3)
        self.assertNotIn('}', result)
    
    def test_class_ending_semicolon_preserved(self):
        """Test `};` is converted to `[ACTION:STEP_OVER];`."""
        code = "class Foo { };"
        result = convert_braces_to_navigation(code, smart_ide=True)
        
        self.assertIn('[ACTION:STEP_OVER];', result)
    
    def test_braces_in_strings_not_converted(self):
        """Test braces inside string literals are NOT converted."""
        code = 'cout << "{ hello }";'
        result = convert_braces_to_navigation(code, smart_ide=True)
        
        # The braces in the string should remain
        self.assertIn('"{ hello }"', result)
    
    def test_braces_in_chars_not_converted(self):
        """Test braces inside character literals are NOT converted."""
        code = "char c = '}';"
        result = convert_braces_to_navigation(code, smart_ide=True)
        
        # The brace in the char literal should remain
        self.assertIn("'}'", result)
    
    def test_dumb_editor_no_conversion(self):
        """Test braces are NOT converted when smart_ide=False."""
        code = "if (x > 0) { return true; }"
        result = convert_braces_to_navigation(code, smart_ide=False)
        
        # Braces should remain unchanged
        self.assertIn('}', result)
        self.assertNotIn('[ACTION:STEP_OVER]', result)
    
    def test_already_has_step_over_no_double_conversion(self):
        """Test code that already has [ACTION:STEP_OVER] is not double-converted."""
        code = """if (x > 0) {
    return true;
[ACTION:STEP_OVER]"""
        result = convert_braces_to_navigation(code, smart_ide=True)
        
        # Should have exactly 1 token, not convert any { since they already have tokens
        self.assertEqual(result.count('[ACTION:STEP_OVER]'), 1)
    
    def test_aggressive_cows_example(self):
        """Test the aggressive cows example from the user's issue."""
        code = """class Solution {
    public:
    int aggressiveCows(vector<int> &stalls, int k) {
        auto canPlaceCows = [&](int distance) {
            for (int i = 1; i < stalls.size(); i++) {
                if (stalls[i] > 0) {
                    return true;
                }
            }
            return false;
        };
        return result;
    }
};"""
        result = convert_braces_to_navigation(code, smart_ide=True)
        
        # Count opening braces to verify conversion
        opening_braces = code.count('{')
        step_over_count = result.count('[ACTION:STEP_OVER]')
        
        # Should have equal number of step-over tokens as opening braces
        self.assertEqual(step_over_count, opening_braces)
        self.assertNotIn('}', result)


class TestSmartClosureTokenParsing(unittest.TestCase):
    """Test [CONFIG:SMART_IDE] detection and deterministic brace replacement."""
    
    def setUp(self):
        """Create a fresh GhostHand for each test (without starting hooks)."""
        self.ghost = GhostHand()
    
    def test_single_brace_converted_in_smart_mode(self):
        """Test single closing brace is replaced with \\x1D in SMART_IDE mode."""
        code = """[CONFIG:SMART_IDE]
if (x > 0) {
    return true;
}"""
        
        self.ghost.load_solution(code)
        remaining = self.ghost.buffer.get_remaining()
        
        # Brace should be replaced with \x1D
        self.assertIn('\x1D', remaining)
        self.assertNotIn('}', remaining)
    
    def test_multiple_braces_all_converted(self):
        """Test all closing braces are replaced with \\x1D markers."""
        code = """[CONFIG:SMART_IDE]
void outer() {
    if (condition) {
        doSomething();
    }
}"""
        
        self.ghost.load_solution(code)
        remaining = self.ghost.buffer.get_remaining()
        
        # Both braces should be replaced
        self.assertEqual(remaining.count('\x1D'), 2)
        self.assertNotIn('}', remaining)
    
    def test_nested_blocks_all_converted(self):
        """Test nested blocks with multiple closing braces."""
        code = """[CONFIG:SMART_IDE]
class Solution {
public:
    void solve() {
        for (int i = 0; i < n; i++) {
            if (arr[i] > 0) {
                sum += arr[i];
            }
        }
    }
}"""
        
        self.ghost.load_solution(code)
        remaining = self.ghost.buffer.get_remaining()
        
        # All 4 braces should be replaced
        self.assertEqual(remaining.count('\x1D'), 4)
        self.assertNotIn('}', remaining)
    
    def test_no_step_over_for_dumb_editor(self):
        """Test normal closing brace is preserved for dumb editors."""
        # With [CONFIG:DUMB_IDE], braces should NOT be converted
        code = """[CONFIG:DUMB_IDE]
if (x > 0) {
    return true;
}"""
        
        self.ghost.load_solution(code)
        remaining = self.ghost.buffer.get_remaining()
        
        # No navigation marker should be present - brace should be preserved
        self.assertNotIn('\x1D', remaining)
        self.assertIn('}', remaining)


class TestNavigationMarkerInBuffer(unittest.TestCase):
    """Test that navigation markers are correctly stored in buffer."""
    
    def setUp(self):
        self.buffer = SolutionBuffer()
    
    def test_pop_navigation_marker(self):
        """Test that \x1D marker can be popped from buffer."""
        self.buffer.load("abc\x1Ddef")
        
        # Pop first 3 chars
        self.assertEqual(self.buffer.pop_char(), 'a')
        self.assertEqual(self.buffer.pop_char(), 'b')
        self.assertEqual(self.buffer.pop_char(), 'c')
        
        # Next should be the navigation marker
        self.assertEqual(self.buffer.pop_char(), '\x1D')
        
        # Then the rest
        self.assertEqual(self.buffer.pop_char(), 'd')
        self.assertEqual(self.buffer.pop_char(), 'e')
        self.assertEqual(self.buffer.pop_char(), 'f')
    
    def test_peek_navigation_marker(self):
        """Test that peek shows navigation marker without consuming it."""
        self.buffer.load("\x1Dabc")
        
        # Peek should show marker
        self.assertEqual(self.buffer.peek_char(), '\x1D')
        
        # Buffer position should not change
        self.assertEqual(self.buffer.peek_char(), '\x1D')
        
        # Pop should still return the marker
        self.assertEqual(self.buffer.pop_char(), '\x1D')


class TestCodeFlowWithSmartIDE(unittest.TestCase):
    """Test realistic code flows with SMART_IDE config tag."""
    
    def setUp(self):
        self.ghost = GhostHand()
    
    def test_cpp_function_in_smart_mode(self):
        """Test C++ function has closing brace converted in smart mode."""
        code = """[CONFIG:SMART_IDE]
int main() {
    cout << "Hello";
    return 0;
}"""
        
        self.ghost.load_solution(code)
        remaining = self.ghost.buffer.get_remaining()
        
        # Should have navigation marker instead of brace
        self.assertIn('\x1D', remaining)
        self.assertNotIn('}', remaining)
        self.assertIn('cout', remaining)
    
    def test_javascript_callback_in_smart_mode(self):
        """Test JavaScript callback with nested braces in smart mode."""
        code = """[CONFIG:SMART_IDE]
fetch(url).then(response => {
    return response.json();
}).then(data => {
    console.log(data);
});"""
        
        self.ghost.load_solution(code)
        remaining = self.ghost.buffer.get_remaining()
        
        # Should have 2 navigation markers (for each })
        self.assertEqual(remaining.count('\x1D'), 2)
        self.assertNotIn('}', remaining)
        self.assertIn('fetch', remaining)
        self.assertIn('then', remaining)
    
    def test_java_class_in_smart_mode(self):
        """Test Java class with nested braces in smart mode."""
        code = """[CONFIG:SMART_IDE]
public class Solution {
    public int solve(int n) {
        if (n <= 0) {
            return 0;
        }
        return n * 2;
    }
}"""
        
        self.ghost.load_solution(code)
        remaining = self.ghost.buffer.get_remaining()
        
        # 3 navigation markers for class, method, and if block
        self.assertEqual(remaining.count('\x1D'), 3)
        self.assertNotIn('}', remaining)


class TestPromptEngineIntegration(unittest.TestCase):
    """Test that prompt engine includes IDE configuration protocol."""
    
    def test_system_prompt_has_ide_config_protocol(self):
        """Test SYSTEM_PROMPT_CODE contains IDE configuration protocol."""
        from ai.prompt_engine import SYSTEM_PROMPT_CODE
        
        # Check for key phrases in the new prompt
        self.assertIn('IDE CONFIGURATION PROTOCOL', SYSTEM_PROMPT_CODE)
        self.assertIn('[CONFIG:SMART_IDE]', SYSTEM_PROMPT_CODE)
        self.assertIn('[CONFIG:DUMB_IDE]', SYSTEM_PROMPT_CODE)
        self.assertIn('SMART IDE', SYSTEM_PROMPT_CODE)
        self.assertIn('DUMB EDITOR', SYSTEM_PROMPT_CODE)
    
    def test_system_prompt_has_visual_analysis_instruction(self):
        """Test prompt instructs AI to analyze screenshot for IDE type."""
        from ai.prompt_engine import SYSTEM_PROMPT_CODE
        
        # Should mention analyzing the screenshot and IDE detection
        self.assertIn('Detect the IDE', SYSTEM_PROMPT_CODE)
        self.assertIn('screenshot', SYSTEM_PROMPT_CODE)


if __name__ == '__main__':
    print("=" * 60)
    print("PhantomKey v6.0 - Smart Closure Protocol Tests")
    print("=" * 60)
    
    # Run tests
    unittest.main(verbosity=2)
