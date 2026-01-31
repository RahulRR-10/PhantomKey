# ============================================================
# PhantomKey v6.0 - Double Indentation Bug Fix Tests
# ============================================================
# Tests for the language-specific indentation handling.
# ============================================================

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.text_sanitizer import (
    sanitize_for_ide,
    flatten_indentation,
    detect_language,
    parse_ide_hint,
    BRACE_LANGUAGES,
    WHITESPACE_SENSITIVE_LANGUAGES
)


def test_flatten_indentation():
    """Test that flatten_indentation strips all leading whitespace."""
    print("\n--- test_flatten_indentation ---")
    
    # C++ code with indentation
    cpp_code = """int main() {
    int x = 5;
    if (x > 0) {
        cout << "positive";
    }
    return 0;
}"""
    
    flattened = flatten_indentation(cpp_code)
    
    # Check that no line starts with whitespace
    for line in flattened.split('\n'):
        assert not line.startswith(' '), f"Line still has leading space: '{line}'"
        assert not line.startswith('\t'), f"Line still has leading tab: '{line}'"
    
    # Check that content is preserved
    assert 'int main()' in flattened
    assert 'int x = 5;' in flattened
    assert 'cout << "positive";' in flattened
    assert 'return 0;' in flattened
    
    # Check newlines are preserved
    assert flattened.count('\n') == cpp_code.count('\n')
    
    print("✓ flatten_indentation works correctly")
    return True


def test_detect_language():
    """Test language detection from code patterns."""
    print("\n--- test_detect_language ---")
    
    # Python
    python_code = """def hello():
    print("Hello")
    return True"""
    assert detect_language(python_code) == 'python', "Should detect Python"
    
    # C++
    cpp_code = """#include <iostream>
int main() {
    std::cout << "Hello";
    return 0;
}"""
    assert detect_language(cpp_code) == 'cpp', "Should detect C++"
    
    # JavaScript
    js_code = """const x = 5;
function hello() {
    console.log("Hello");
}"""
    assert detect_language(js_code) == 'javascript', "Should detect JavaScript"
    
    # Java
    java_code = """public class Main {
    public static void main(String[] args) {
        System.out.println("Hello");
    }
}"""
    assert detect_language(java_code) == 'java', "Should detect Java"
    
    print("✓ detect_language works correctly")
    return True


def test_sanitize_cpp():
    """Test that C++ code is flattened for IDE injection."""
    print("\n--- test_sanitize_cpp ---")
    
    cpp_code = """int solve(vector<int>& nums) {
    int result = 0;
    for (int i = 0; i < nums.size(); i++) {
        result += nums[i];
    }
    return result;
}"""
    
    sanitized = sanitize_for_ide(cpp_code, language='cpp')
    
    # All lines should be flattened (no leading whitespace)
    for line in sanitized.split('\n'):
        if line:  # Skip empty lines
            assert not line.startswith(' '), f"C++ line has leading space: '{line}'"
    
    print(f"Original:\n{cpp_code}")
    print(f"\nSanitized (flattened):\n{sanitized}")
    print("\n✓ C++ code flattened correctly")
    return True


def test_sanitize_java():
    """Test that Java code is flattened for IDE injection."""
    print("\n--- test_sanitize_java ---")
    
    java_code = """public int solve(int[] nums) {
    int sum = 0;
    for (int n : nums) {
        sum += n;
    }
    return sum;
}"""
    
    sanitized = sanitize_for_ide(java_code, language='java')
    
    # All lines should be flattened
    for line in sanitized.split('\n'):
        if line:
            assert not line.startswith(' '), f"Java line has leading space: '{line}'"
    
    print(f"Original:\n{java_code}")
    print(f"\nSanitized (flattened):\n{sanitized}")
    print("\n✓ Java code flattened correctly")
    return True


def test_sanitize_python_smart_ide():
    """Test that Python code is flattened for smart IDEs."""
    print("\n--- test_sanitize_python_smart_ide ---")
    
    python_code = """def solve(nums):
    result = 0
    for n in nums:
        result += n
    return result"""
    
    # Smart IDE (VS Code, PyCharm) - should flatten
    sanitized = sanitize_for_ide(python_code, language='python', smart_ide=True)
    
    # All lines should be flattened
    for line in sanitized.split('\n'):
        if line:
            assert not line.startswith(' '), f"Python line has leading space with smart IDE: '{line}'"
    
    print(f"Original:\n{python_code}")
    print(f"\nSanitized (smart IDE - flattened):\n{sanitized}")
    print("\n✓ Python code flattened for smart IDE")
    return True


def test_sanitize_python_dumb_editor():
    """Test that Python code keeps indentation for dumb editors."""
    print("\n--- test_sanitize_python_dumb_editor ---")
    
    python_code = """def solve(nums):
    result = 0
    for n in nums:
        result += n
    return result"""
    
    # Dumb editor (Notepad) - should keep indentation
    sanitized = sanitize_for_ide(python_code, language='python', smart_ide=False)
    
    # Lines should keep their indentation
    lines = sanitized.split('\n')
    assert lines[1].startswith('    '), "Line 2 should have 4 spaces"
    assert lines[2].startswith('    '), "Line 3 should have 4 spaces"
    assert lines[3].startswith('        '), "Line 4 should have 8 spaces"
    
    print(f"Original:\n{python_code}")
    print(f"\nSanitized (dumb editor - kept indentation):\n{sanitized}")
    print("\n✓ Python code kept indentation for dumb editor")
    return True


def test_parse_ide_hint():
    """Test parsing IDE hints from LLM response."""
    print("\n--- test_parse_ide_hint ---")
    
    # Smart IDE hint
    code1 = "[SMART_IDE]\ndef hello():\nprint('hi')"
    clean, is_smart = parse_ide_hint(code1)
    assert is_smart == True
    assert "[SMART_IDE]" not in clean
    
    # Dumb editor hint
    code2 = "[DUMB_EDITOR]\ndef hello():\n    print('hi')"
    clean, is_smart = parse_ide_hint(code2)
    assert is_smart == False
    assert "[DUMB_EDITOR]" not in clean
    
    # No hint (default to smart)
    code3 = "def hello():\n    print('hi')"
    clean, is_smart = parse_ide_hint(code3)
    assert is_smart == True
    
    print("✓ parse_ide_hint works correctly")
    return True


def test_auto_detect_and_sanitize():
    """Test auto-detection with sanitization."""
    print("\n--- test_auto_detect_and_sanitize ---")
    
    # C++ code without specifying language
    cpp_code = """#include <iostream>
int main() {
    int x = 5;
    return 0;
}"""
    
    sanitized = sanitize_for_ide(cpp_code)  # No language specified
    
    # Should auto-detect as C++ and flatten
    for line in sanitized.split('\n'):
        if line:
            assert not line.startswith(' '), f"Auto-detected C++ should be flattened: '{line}'"
    
    print("✓ Auto-detection and sanitization works")
    return True


def test_ghost_hand_integration():
    """Test that GhostHand.load_solution uses the new sanitization."""
    print("\n--- test_ghost_hand_integration ---")
    
    from core.ghost_hand import GhostHand
    
    gh = GhostHand()
    
    # Load C++ code with SMART_IDE config tag
    cpp_code = """[CONFIG:SMART_IDE]
int solve() {
    int x = 5;
    return x;
}"""
    
    gh.load_solution(cpp_code)
    
    # Get buffer content
    buffer_content = gh.buffer.get_remaining()
    
    # Buffer should have flattened code
    for line in buffer_content.split('\n'):
        if line:
            assert not line.startswith(' '), f"Buffer should have flattened code: '{line}'"
    
    print(f"Buffer content (flattened):\n{buffer_content}")
    print("\n✓ GhostHand integration works")
    return True


def run_all_tests():
    """Run all double-indentation fix tests."""
    print("\n" + "="*60)
    print("Double Indentation Bug Fix - Test Suite")
    print("="*60)
    
    results = []
    
    results.append(("Flatten Indentation", test_flatten_indentation()))
    results.append(("Detect Language", test_detect_language()))
    results.append(("Sanitize C++", test_sanitize_cpp()))
    results.append(("Sanitize Java", test_sanitize_java()))
    results.append(("Python Smart IDE", test_sanitize_python_smart_ide()))
    results.append(("Python Dumb Editor", test_sanitize_python_dumb_editor()))
    results.append(("Parse IDE Hint", test_parse_ide_hint()))
    results.append(("Auto-Detect", test_auto_detect_and_sanitize()))
    results.append(("GhostHand Integration", test_ghost_hand_integration()))
    
    print("\n" + "="*60)
    print("Test Results")
    print("="*60)
    
    passed = 0
    failed = 0
    
    for name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"  {status}: {name}")
        if result:
            passed += 1
        else:
            failed += 1
    
    print(f"\nTotal: {passed} passed, {failed} failed")
    print("="*60)
    
    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
