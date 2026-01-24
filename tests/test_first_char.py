"""
Specific test for first character reliability.
Tests multiple strings in sequence to ensure first char is never dropped.
"""

import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.input_injector import send_string, send_enter

print("=" * 60)
print("FIRST CHARACTER RELIABILITY TEST")
print("=" * 60)
print("\nThis test will type 10 strings, each on a new line.")
print("VERIFY that every line starts with the correct letter!\n")
print("Open Notepad and focus it NOW!")
print("Starting in 3 seconds...\n")

time.sleep(3)

test_strings = [
    "Apple",
    "Banana", 
    "Cherry",
    "Dog",
    "Elephant",
    "First",
    "Great",
    "Hello",
    "Ice",
    "Jump"
]

print("Typing test strings...")
for s in test_strings:
    print(f"  Typing: {s}")
    send_string(s)
    send_enter()
    time.sleep(0.3)  # Small pause between lines

print("\n" + "=" * 60)
print("Test complete!")
print("\nCheck Notepad - you should see:")
print("  Apple")
print("  Banana")
print("  Cherry")
print("  Dog")
print("  Elephant")
print("  First")
print("  Great")
print("  Hello")
print("  Ice")
print("  Jump")
print("\nALL first letters must be present!")
print("=" * 60)
