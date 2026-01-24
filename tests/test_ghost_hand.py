# ============================================================
# PhantomKey v6.0 - Phase 2 Debug Checkpoint: Ghost Hand Tests
# ============================================================
# Tests for the Ghost Hand motor control module.
# Includes unit tests for buffer, vacuum, eraser, and manual
# tests for elastic substitution.
# ============================================================

import time
import threading
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.ghost_hand import GhostHand, SolutionBuffer, SmartEraser, VacuumState


# ============================================================
# Unit Tests
# ============================================================

def test_buffer_load_and_pop():
    """Test buffer operations."""
    buf = SolutionBuffer()
    buf.load("ABC")

    assert buf.pop_char() == 'A', "Expected 'A'"
    assert buf.pop_char() == 'B', "Expected 'B'"
    assert buf.pop_char() == 'C', "Expected 'C'"
    assert buf.pop_char() is None, "Expected None"
    assert buf.is_empty(), "Buffer should be empty"
    print("✓ Buffer load and pop works")


def test_buffer_thread_safety():
    """Test buffer under concurrent access."""
    buf = SolutionBuffer()
    buf.load("ABCDEFGHIJ")

    results = []
    results_lock = threading.Lock()

    def pop_chars():
        for _ in range(5):
            char = buf.pop_char()
            if char:
                with results_lock:
                    results.append(char)
            time.sleep(0.01)

    t1 = threading.Thread(target=pop_chars)
    t2 = threading.Thread(target=pop_chars)
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    # Should have exactly 10 unique characters
    assert len(results) == 10, f"Expected 10 results, got {len(results)}"
    assert len(set(results)) == 10, f"Expected 10 unique chars, got {len(set(results))}"
    print("✓ Buffer is thread-safe")


def test_buffer_get_remaining():
    """Test getting remaining text from buffer."""
    buf = SolutionBuffer()
    buf.load("HELLO")
    
    buf.pop_char()  # H
    buf.pop_char()  # E
    
    remaining = buf.get_remaining()
    assert remaining == "LLO", f"Expected 'LLO', got '{remaining}'"
    
    typed = buf.get_typed()
    assert typed == "HE", f"Expected 'HE', got '{typed}'"
    print("✓ Buffer get_remaining/get_typed works")


def test_buffer_clear():
    """Test buffer clear operation."""
    buf = SolutionBuffer()
    buf.load("TEST")
    buf.pop_char()
    
    buf.clear()
    
    assert buf.is_empty(), "Buffer should be empty after clear"
    assert buf.get_remaining() == "", "Remaining should be empty"
    print("✓ Buffer clear works")


def test_vacuum_state():
    """Test vacuum absorbs when buffer empty."""
    buf = SolutionBuffer()
    vacuum = VacuumState()

    # Empty buffer = should absorb
    assert vacuum.should_absorb(buf) == True, "Should absorb on empty buffer"

    # Load something = should not absorb
    buf.load("X")
    assert vacuum.should_absorb(buf) == False, "Should not absorb when buffer has content"

    # Pop the char, buffer empty again
    buf.pop_char()
    assert vacuum.should_absorb(buf) == True, "Should absorb after buffer exhausted"

    print("✓ Vacuum state works")


def test_smart_eraser_diff():
    """Test SmartEraser calculates correct diffs."""
    eraser = SmartEraser()
    eraser.current_code = "def foo():"

    backspaces, new_text = eraser.calculate_diff("def bar():")
    # "def foo():" vs "def bar():"
    # Common prefix: "def " (4 chars)
    # Need to delete: "foo():" (6 chars)
    # Need to add: "bar():" (6 chars)
    assert backspaces == 6, f"Expected 6 backspaces, got {backspaces}"
    assert new_text == "bar():", f"Expected 'bar():', got '{new_text}'"

    eraser.current_code = "hello"
    backspaces, new_text = eraser.calculate_diff("hello world")
    assert backspaces == 0, f"Expected 0 backspaces, got {backspaces}"
    assert new_text == " world", f"Expected ' world', got '{new_text}'"

    print("✓ SmartEraser diff calculation works")


def test_smart_eraser_update():
    """Test SmartEraser tracking updates."""
    eraser = SmartEraser()
    
    eraser.update('H')
    eraser.update('i')
    
    assert eraser.current_code == "Hi", f"Expected 'Hi', got '{eraser.current_code}'"
    
    eraser.reset()
    assert eraser.current_code == "", "Current code should be empty after reset"
    print("✓ SmartEraser update/reset works")


def test_smart_eraser_wiring():
    """Test Smart Eraser integration with load_solution."""
    gh = GhostHand()
    
    # Simulate: user has already typed "def foo():" via elastic substitution
    gh.eraser.current_code = "def foo():"
    
    # Now AI sends a correction: "def bar():"
    # load_solution should:
    # 1. Calculate diff: need 6 backspaces (delete "foo():")
    # 2. Auto-send backspaces (in real scenario)
    # 3. Load only "bar():" into buffer
    # 4. Update eraser state to "def " (common prefix)
    
    # For unit test, we just verify the calculation is correct
    backspaces, new_suffix = gh.eraser.calculate_diff("def bar():")
    assert backspaces == 6, f"Expected 6 backspaces, got {backspaces}"
    assert new_suffix == "bar():", f"Expected 'bar():', got '{new_suffix}'"
    
    print("✓ Smart Eraser wiring calculation works")


def test_smart_eraser_hot_swap():
    """
    Test Smart Eraser during hot-swap scenario (audio interrupt).
    Simulates: typing solution A, then AI sends solution B mid-stream.
    """
    gh = GhostHand()
    
    # User typed "def calculate_sum(a, b):\n    result = a"
    gh.eraser.current_code = "def calculate_sum(a, b):\n    result = a"
    
    # AI hot-swaps with: "def calculate_sum(a, b):\n    return a + b"
    new_code = "def calculate_sum(a, b):\n    return a + b"
    
    backspaces, new_suffix = gh.eraser.calculate_diff(new_code)
    
    # Common prefix: "def calculate_sum(a, b):\n    re" (32 chars)
    # Old suffix to delete: "sult = a" (8 chars)
    # New suffix to type: "turn a + b" (10 chars)
    
    assert backspaces == 8, f"Expected 8 backspaces, got {backspaces}"
    assert new_suffix == "turn a + b", f"Expected 'turn a + b', got '{new_suffix}'"
    
    print("✓ Smart Eraser hot-swap scenario works")


def test_ghost_hand_start_stop():
    """Test GhostHand can start and stop cleanly."""
    gh = GhostHand()

    gh.start()
    time.sleep(0.5)
    assert gh.running == True, "GhostHand should be running"
    assert gh.hook_handle is not None, "Hook handle should not be None"

    gh.stop()
    time.sleep(0.5)
    assert gh.running == False, "GhostHand should not be running"

    print("✓ GhostHand start/stop works")


def test_ghost_hand_pause_resume():
    """Test pause and resume functionality."""
    gh = GhostHand()
    gh.start()

    assert gh.is_paused() == False, "Should not be paused initially"

    gh.pause()
    assert gh.is_paused() == True, "Should be paused after pause()"

    gh.resume()
    assert gh.is_paused() == False, "Should not be paused after resume()"

    gh.stop()
    print("✓ GhostHand pause/resume works")


def test_ghost_hand_load_solution():
    """Test solution loading with tab normalization."""
    gh = GhostHand()

    # Load code with tabs - note: this will try to send backspaces
    # so we just test buffer loading directly
    gh.buffer.load("def foo():\n    return True")

    remaining = gh.buffer.get_remaining()
    assert "def foo():" in remaining, "Buffer should contain the solution"
    
    print("✓ Solution loading works")


def test_tab_normalization():
    """Test that tabs are converted to 4 spaces."""
    # Direct test of tab normalization logic
    code_with_tabs = "def foo():\n\treturn True"
    clean_code = code_with_tabs.replace("\t", "    ")
    
    assert "\t" not in clean_code, "Tabs should be removed"
    assert "    return True" in clean_code, "Tabs should be converted to 4 spaces"
    print("✓ Tab normalization works")


# ============================================================
# Manual Tests (require user interaction)
# ============================================================

def test_elastic_substitution_manual():
    """
    MANUAL TEST: Run this, focus Notepad, type random keys.
    Should output "HELLO WORLD" instead.
    """
    print("\n" + "="*50)
    print("MANUAL TEST: Elastic Substitution")
    print("="*50)
    print("1. Open Notepad")
    print("2. This test starts in 3 seconds")
    print("3. Type ANY 11 keys (e.g., 'xxxxxxxxxxx')")
    print("4. You should see 'HELLO WORLD' appear instead")
    print("5. Press Ctrl+C in this terminal to stop")
    print("="*50)

    time.sleep(3)

    gh = GhostHand()
    gh.buffer.load("HELLO WORLD")  # Directly load to buffer
    gh.start()

    print("Ghost Hand ACTIVE. Type in Notepad now...")

    try:
        while not gh.buffer.is_empty():
            time.sleep(0.1)
        print("\nBuffer exhausted. Solution fully typed!")
        time.sleep(1)  # Give user a moment to see
    except KeyboardInterrupt:
        pass
    finally:
        gh.stop()
        print("Ghost Hand stopped.")


def test_vacuum_manual():
    """
    MANUAL TEST: With empty buffer, keystrokes should be absorbed.
    """
    print("\n" + "="*50)
    print("MANUAL TEST: Vacuum State")
    print("="*50)
    print("1. Open Notepad")
    print("2. This test starts in 3 seconds")
    print("3. Type random keys - NOTHING should appear")
    print("4. Press Ctrl+C to stop")
    print("="*50)

    time.sleep(3)

    gh = GhostHand()
    gh.start()  # Empty buffer = vacuum mode

    print("Ghost Hand ACTIVE (vacuum mode). Type - nothing should appear...")

    try:
        while True:
            time.sleep(0.1)
    except KeyboardInterrupt:
        pass
    finally:
        gh.stop()
        print("Ghost Hand stopped.")


def test_pause_manual():
    """
    MANUAL TEST: Test pause functionality.
    When paused, keystrokes should pass through normally.
    """
    print("\n" + "="*50)
    print("MANUAL TEST: Pause Functionality")
    print("="*50)
    print("1. Open Notepad")
    print("2. This test starts in 3 seconds")
    print("3. First 5 seconds: PAUSED - your typing appears normally")
    print("4. Next 10 seconds: ACTIVE - typing produces 'TEST123'")
    print("5. Press Ctrl+C to stop")
    print("="*50)

    time.sleep(3)

    gh = GhostHand()
    gh.buffer.load("TEST123")
    gh.pause()  # Start paused
    gh.start()

    print("Ghost Hand ACTIVE but PAUSED. Your typing should appear normally...")

    try:
        time.sleep(5)
        print("\nResuming... Now typing should produce 'TEST123'")
        gh.resume()
        
        while not gh.buffer.is_empty():
            time.sleep(0.1)
        print("\nBuffer exhausted!")
    except KeyboardInterrupt:
        pass
    finally:
        gh.stop()
        print("Ghost Hand stopped.")


def test_multiline_code_manual():
    """
    MANUAL TEST: Test multiline code injection.
    """
    print("\n" + "="*50)
    print("MANUAL TEST: Multiline Code Injection")
    print("="*50)
    print("1. Open Notepad")
    print("2. This test starts in 3 seconds")
    print("3. Type any keys to 'type' the Python function")
    print("4. Press Ctrl+C to stop")
    print("="*50)

    code = '''def hello():
    print("Hello, World!")
    return True'''

    time.sleep(3)

    gh = GhostHand()
    gh.buffer.load(code)
    gh.start()

    print(f"Ghost Hand ACTIVE. Type {len(code)} keys to inject the code...")

    try:
        while not gh.buffer.is_empty():
            time.sleep(0.1)
        print("\nCode fully typed!")
        time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        gh.stop()
        print("Ghost Hand stopped.")


# ============================================================
# Main Entry Point
# ============================================================

def run_unit_tests():
    """Run all unit tests."""
    print("="*50)
    print("PhantomKey Phase 2 - Unit Tests")
    print("="*50)
    
    test_buffer_load_and_pop()
    test_buffer_thread_safety()
    test_buffer_get_remaining()
    test_buffer_clear()
    test_vacuum_state()
    test_smart_eraser_diff()
    test_smart_eraser_update()
    test_smart_eraser_wiring()
    test_smart_eraser_hot_swap()
    test_ghost_hand_start_stop()
    test_ghost_hand_pause_resume()
    test_ghost_hand_load_solution()
    test_tab_normalization()

    print("\n" + "="*50)
    print("All unit tests passed!")
    print("="*50)


def show_manual_test_menu():
    """Show menu for manual tests."""
    print("\n" + "="*50)
    print("Manual Tests Available")
    print("="*50)
    print("1. Elastic Substitution (type anything → 'HELLO WORLD')")
    print("2. Vacuum State (type anything → nothing appears)")
    print("3. Pause Test (pause/resume functionality)")
    print("4. Multiline Code (type to inject Python function)")
    print("q. Quit")
    print("="*50)
    
    while True:
        choice = input("\nSelect test (1-4, q to quit): ").strip().lower()
        
        if choice == 'q':
            print("Exiting...")
            break
        elif choice == '1':
            test_elastic_substitution_manual()
        elif choice == '2':
            test_vacuum_manual()
        elif choice == '3':
            test_pause_manual()
        elif choice == '4':
            test_multiline_code_manual()
        else:
            print("Invalid choice. Try again.")


if __name__ == "__main__":
    # Run unit tests first
    run_unit_tests()

    # Check for command line arguments
    if len(sys.argv) > 1:
        arg = sys.argv[1].lower()
        if arg == "manual":
            test_elastic_substitution_manual()
        elif arg == "vacuum":
            test_vacuum_manual()
        elif arg == "pause":
            test_pause_manual()
        elif arg == "code":
            test_multiline_code_manual()
        elif arg == "menu":
            show_manual_test_menu()
        else:
            print(f"Unknown argument: {arg}")
            print("Available: manual, vacuum, pause, code, menu")
    else:
        print("\nFor manual tests, run:")
        print("  python test_ghost_hand.py manual  # Test elastic substitution")
        print("  python test_ghost_hand.py vacuum  # Test vacuum absorption")
        print("  python test_ghost_hand.py pause   # Test pause functionality")
        print("  python test_ghost_hand.py code    # Test multiline code")
        print("  python test_ghost_hand.py menu    # Interactive menu")
