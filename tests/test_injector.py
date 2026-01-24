# ============================================================
# PhantomKey v6.0 - Phase 1 Debug Checkpoint: Input Injector Tests
# ============================================================
# Test the low-level SendInput wrapper with Unicode character injection.
# Run each test with Notepad open and focused to see the results.
# ============================================================

import time
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.input_injector import (
    send_unicode_char, send_string, send_backspace,
    send_virtual_key, send_special_key
)
from config import VK_RETURN, VK_TAB, VK_BACK


def test_single_char_injection():
    """Test: Open Notepad, run this, verify 'A' appears."""
    print("Injecting 'A' in 3 seconds... Focus Notepad!")
    time.sleep(3)
    send_unicode_char('A')
    print("Done. Check Notepad for 'A'")


def test_unicode_injection():
    """Test: Verify Unicode characters work (emoji, symbols)."""
    print("Injecting Unicode chars in 3 seconds...")
    time.sleep(3)
    send_unicode_char('α')  # Greek alpha
    send_unicode_char('β')  # Greek beta
    send_unicode_char('→')  # Arrow
    send_unicode_char('★')  # Star
    print("Done. Check for: αβ→★")


def test_string_injection():
    """Test: Inject string with natural timing variance."""
    print("Injecting 'Hello World' in 3 seconds...")
    time.sleep(3)
    send_string("Hello World")
    print("Done. Timing should vary between characters.")


def test_backspace():
    """Test: Type ABC, then erase with backspaces."""
    print("Injecting 'ABC' then 3 backspaces in 3 seconds...")
    time.sleep(3)
    send_string("ABC")
    time.sleep(0.5)
    send_backspace(3)
    print("Done. Should be empty.")


def test_special_keys():
    """Test: Inject Enter, Tab, verify cursor movement."""
    print("Injecting Enter and Tab in 3 seconds...")
    time.sleep(3)
    send_string("Line 1")
    send_special_key(VK_RETURN)
    send_string("Line 2")
    send_special_key(VK_TAB)
    send_string("Tabbed")
    print("Done. Check line breaks and tab.")


def test_multiline_code():
    """Test: Inject a Python function."""
    print("Injecting Python code in 3 seconds...")
    time.sleep(3)
    code = '''def hello():
    print("Hello, World!")
    return True'''
    send_string(code)
    print("Done. Check code formatting.")


def run_all_tests():
    """Run all tests interactively."""
    tests = [
        ("Single Character", test_single_char_injection),
        ("Unicode Characters", test_unicode_injection),
        ("String Injection", test_string_injection),
        ("Backspace", test_backspace),
        ("Special Keys", test_special_keys),
        ("Multiline Code", test_multiline_code),
    ]
    
    print("=" * 50)
    print("PhantomKey Phase 1 - Input Injector Tests")
    print("=" * 50)
    print("\nOpen Notepad and focus it before running tests!")
    print("\nAvailable tests:")
    
    for i, (name, _) in enumerate(tests, 1):
        print(f"  {i}. {name}")
    print(f"  0. Run all tests")
    print(f"  q. Quit")
    
    while True:
        choice = input("\nSelect test (1-6, 0 for all, q to quit): ").strip().lower()
        
        if choice == 'q':
            print("Exiting...")
            break
        elif choice == '0':
            for name, test_func in tests:
                print(f"\n--- Running: {name} ---")
                test_func()
                input("Press Enter for next test...")
            print("\nAll tests completed!")
        elif choice.isdigit() and 1 <= int(choice) <= len(tests):
            idx = int(choice) - 1
            name, test_func = tests[idx]
            print(f"\n--- Running: {name} ---")
            test_func()
        else:
            print("Invalid choice. Try again.")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        test_name = sys.argv[1]
        if test_name in globals():
            globals()[test_name]()
        else:
            print(f"Unknown test: {test_name}")
            print("Available tests:")
            for name in dir():
                if name.startswith('test_'):
                    print(f"  {name}")
    else:
        run_all_tests()
