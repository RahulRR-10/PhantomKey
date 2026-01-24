"""
Quick test for the specific issues reported:
1. 'H' missing in "Hello World"
2. 'd' missing in "def"
3. 'A' missing in "ABC"
"""

import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.input_injector import send_string, send_backspace

print("=" * 60)
print("FOCUSED BUG FIX TEST")
print("=" * 60)
print("\nOpen Notepad and focus it NOW!")
print("Test starting in 3 seconds...\n")

time.sleep(3)

print("Test 1: 'Hello World' (checking if 'H' appears)")
send_string("Hello World")
time.sleep(0.5)
send_string("\n")
time.sleep(0.5)

print("Test 2: Python function (checking if 'd' in 'def' appears)")
send_string("def hello():")
time.sleep(0.5)
send_string("\n")
time.sleep(0.5)

print("Test 3: 'ABC' then backspace (checking if 'A' appears)")
send_string("ABC")
time.sleep(0.5)
send_backspace(3)
time.sleep(0.5)
send_string("\n")

print("Test 4: Multiple sentences starting with capitals")
send_string("First sentence. Second sentence. Third sentence.")
time.sleep(0.5)
send_string("\n")

print("Test 5: All uppercase word")
send_string("HELLO")
time.sleep(0.5)
send_string("\n")

print("\n" + "=" * 60)
print("Tests complete! Check Notepad for:")
print("  - 'Hello World' with capital H")
print("  - 'def hello():' with d present")
print("  - Nothing after ABC (it was backspaced)")
print("  - Three sentences with capital letters")
print("  - 'HELLO' in all caps")
print("=" * 60)
