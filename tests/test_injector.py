"""
PhantomKey Input Injector Tests
===============================
Test suite for Phase 1: Low-Level Input Injection System

Usage:
    1. Open Notepad or any text editor
    2. Focus the editor window
    3. Run: python -m pytest tests/test_injector.py -v
    
    For manual testing, run: python tests/test_injector.py
"""

import sys
import os
import time

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.input_injector import (
    send_key, send_string, send_backspace, send_special_key,
    send_key_by_vk, send_unicode_char, send_key_combo,
    send_enter, send_tab, send_space,
    send_arrow_left, send_arrow_right, send_arrow_up, send_arrow_down,
    _char_to_vk, _vk_to_scancode, _is_extended_key
)
from config import (
    VK_RETURN, VK_TAB, VK_BACK, VK_SHIFT,
    VK_LEFT, VK_RIGHT, VK_UP, VK_DOWN,
    EXTRA_INFO_FLAG
)


# =============================================================================
# UNIT TESTS
# =============================================================================

def test_char_to_vk_lowercase():
    """Test virtual key conversion for lowercase letters."""
    vk, shift = _char_to_vk('a')
    assert vk != 0, "Should find VK for 'a'"
    assert shift == False, "Lowercase 'a' should not need shift"


def test_char_to_vk_uppercase():
    """Test virtual key conversion for uppercase letters."""
    vk, shift = _char_to_vk('A')
    assert vk != 0, "Should find VK for 'A'"
    assert shift == True, "Uppercase 'A' should need shift"


def test_char_to_vk_digit():
    """Test virtual key conversion for digits."""
    vk, shift = _char_to_vk('5')
    assert vk != 0, "Should find VK for '5'"
    assert shift == False, "Digit '5' should not need shift"


def test_char_to_vk_symbol():
    """Test virtual key conversion for symbols."""
    vk, shift = _char_to_vk('!')
    assert vk != 0, "Should find VK for '!'"
    assert shift == True, "'!' typically needs shift"


def test_vk_to_scancode():
    """Test virtual key to scancode conversion."""
    # Backspace should have a scancode
    scancode = _vk_to_scancode(VK_BACK)
    assert scancode != 0, "VK_BACK should have a scancode"


def test_is_extended_key():
    """Test extended key detection."""
    assert _is_extended_key(VK_LEFT) == True, "Left arrow is extended"
    assert _is_extended_key(VK_RIGHT) == True, "Right arrow is extended"
    assert _is_extended_key(VK_BACK) == False, "Backspace is not extended"


# =============================================================================
# INTEGRATION TESTS (MANUAL VERIFICATION NEEDED)
# =============================================================================

def test_single_char_injection():
    """
    Test single character injection.
    
    Validation:
    - Character 'A' should appear in focused text editor
    """
    print("\n[TEST] Single Character Injection")
    print("Expected: 'A' appears in editor")
    result = send_key('A')
    assert result == True, "send_key should return True"
    return result


def test_string_injection():
    """
    Test string injection with timing variance.
    
    Validation:
    - "Hello World" should appear in editor
    - Characters should appear with variable timing (not instant)
    """
    print("\n[TEST] String Injection")
    print("Expected: 'Hello World' with variable timing")
    result = send_string("Hello World")
    assert result == True, "send_string should return True"
    return result


def test_backspace():
    """
    Test backspace injection.
    
    Validation:
    - Type "ABC"
    - Send 3 backspaces
    - Result should be empty
    """
    print("\n[TEST] Backspace")
    print("Expected: 'ABC' typed, then erased")
    result1 = send_string("ABC")
    time.sleep(0.3)
    result2 = send_backspace(3)
    assert result1 == True and result2 == True
    return result1 and result2


def test_special_keys():
    """
    Test special key injection.
    
    Validation:
    - Enter creates new line
    - Tab creates indentation
    """
    print("\n[TEST] Special Keys (Enter, Tab)")
    print("Expected: New line, then tab indent")
    result1 = send_enter()
    time.sleep(0.2)
    result2 = send_tab()
    time.sleep(0.2)
    result3 = send_string("Indented text")
    assert result1 and result2 and result3
    return result1 and result2 and result3


def test_arrow_keys():
    """
    Test arrow key injection.
    
    Validation:
    - Cursor should move in editor
    """
    print("\n[TEST] Arrow Keys")
    print("Expected: Cursor movement")
    result1 = send_arrow_left()
    time.sleep(0.1)
    result2 = send_arrow_right()
    time.sleep(0.1)
    result3 = send_arrow_up()
    time.sleep(0.1)
    result4 = send_arrow_down()
    return result1 and result2 and result3 and result4


def test_special_characters():
    """
    Test special characters and symbols.
    
    Validation:
    - Symbols should appear correctly: !@#$%^&*()
    """
    print("\n[TEST] Special Characters")
    print("Expected: '!@#$%^&*()'")
    result = send_string("!@#$%^&*()")
    return result


def test_unicode_fallback():
    """
    Test Unicode character injection.
    
    Validation:
    - Unicode characters should appear
    """
    print("\n[TEST] Unicode Characters")
    print("Expected: Unicode symbols appear")
    # Test with a simple Unicode character
    result = send_unicode_char('★')
    return result


def test_code_snippet():
    """
    Test typing a realistic code snippet.
    
    Validation:
    - Python function should appear correctly formatted
    """
    print("\n[TEST] Code Snippet")
    print("Expected: Python function with proper formatting")
    code = '''def hello():
    print("Hello, World!")
    return True'''
    result = send_string(code)
    return result


def test_rapid_typing():
    """
    Test rapid character injection.
    
    Validation:
    - All characters should appear without drops
    """
    print("\n[TEST] Rapid Typing")
    print("Expected: All 50 characters appear")
    text = "abcdefghijklmnopqrstuvwxyz0123456789ABCDEFGHIJKLMN"
    result = send_string(text, min_delay=0.01, max_delay=0.02)
    return result


# =============================================================================
# SCANCODE/DWEXTRAINFO VERIFICATION
# =============================================================================

def test_scancode_mode():
    """
    Verify that scancodes are being used instead of virtual keys.
    
    NOTE: Full verification requires Spy++ or API Monitor.
    This test just ensures the conversion functions work.
    """
    print("\n[TEST] Scancode Mode")
    print("Expected: Scancodes are generated for keys")
    
    # Test that common keys have scancodes
    test_chars = ['a', 'z', '1', '0', ' ']
    for char in test_chars:
        vk, _ = _char_to_vk(char)
        if vk:
            scancode = _vk_to_scancode(vk)
            print(f"  '{char}' -> VK: {vk:#x} -> Scancode: {scancode:#x}")
            assert scancode != 0, f"Character '{char}' should have a scancode"
    
    return True


def verify_dwextrainfo():
    """
    Manual verification helper for dwExtraInfo.
    
    Use Spy++ or API Monitor to verify that:
    - dwExtraInfo = 0xDEADBEEF for all injected inputs
    """
    print("\n[INFO] dwExtraInfo Verification")
    print(f"Expected dwExtraInfo value: {EXTRA_INFO_FLAG:#x}")
    print("Use Spy++ or API Monitor to verify injected inputs have this value.")
    print("\nSending test input now...")
    send_string("TEST")


# =============================================================================
# MANUAL TEST RUNNER
# =============================================================================

def run_all_tests_interactive():
    """
    Run all tests interactively with manual verification.
    """
    print("=" * 60)
    print("PhantomKey Input Injector - Interactive Test Suite")
    print("=" * 60)
    print("\nINSTRUCTIONS:")
    print("1. Open Notepad (or any text editor)")
    print("2. Make sure the editor window is focused")
    print("3. Press Enter to start each test")
    print("4. Verify the output visually")
    print("\nStarting in 5 seconds... Switch to your text editor!\n")
    
    time.sleep(5)
    
    tests = [
        ("Single Character", test_single_char_injection),
        ("String Injection", test_string_injection),
        ("Backspace", test_backspace),
        ("Special Keys", test_special_keys),
        ("Arrow Keys", test_arrow_keys),
        ("Special Characters", test_special_characters),
        ("Code Snippet", test_code_snippet),
        ("Scancode Mode", test_scancode_mode),
    ]
    
    results = []
    
    for name, test_func in tests:
        print(f"\n{'=' * 40}")
        print(f"Running: {name}")
        print('=' * 40)
        
        try:
            result = test_func()
            results.append((name, "PASS" if result else "FAIL"))
            print(f"Result: {'PASS' if result else 'FAIL'}")
        except Exception as e:
            results.append((name, f"ERROR: {e}"))
            print(f"Result: ERROR - {e}")
        
        time.sleep(1)
        
        # Clear line and add separator
        send_enter()
        send_string("-" * 30)
        send_enter()
    
    # Print summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    for name, result in results:
        print(f"  {name}: {result}")
    
    passed = sum(1 for _, r in results if r == "PASS")
    print(f"\nTotal: {passed}/{len(results)} passed")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="PhantomKey Input Injector Tests")
    parser.add_argument("--quick", action="store_true", 
                       help="Run quick automated tests only")
    parser.add_argument("--verify-scancode", action="store_true",
                       help="Send test input for Spy++ verification")
    
    args = parser.parse_args()
    
    if args.verify_scancode:
        verify_dwextrainfo()
    elif args.quick:
        # Run unit tests only
        print("Running unit tests...")
        test_char_to_vk_lowercase()
        test_char_to_vk_uppercase()
        test_char_to_vk_digit()
        test_vk_to_scancode()
        test_is_extended_key()
        print("All unit tests passed!")
    else:
        run_all_tests_interactive()
