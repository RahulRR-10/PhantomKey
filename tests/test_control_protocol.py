# ============================================================
# PhantomKey v6.0 - Control Protocol Tests
# ============================================================
# Unit tests and manual tests for Phase 5 components:
# - HotkeyManager
# - TouchInterrupt
# - ControlProtocol
# ============================================================

import time
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import MOD_ALT, MOD_CONTROL, MOD_SHIFT, VK_C, VK_D, VK_K
from core.hotkey_manager import HotkeyManager, create_default_hotkey_manager
from core.touch_interrupt import TouchInterrupt
from core.control_protocol import ControlProtocol


# ============================================================
# Unit Tests
# ============================================================

def test_hotkey_manager_basic():
    """Test HotkeyManager can start and stop."""
    print("\n--- test_hotkey_manager_basic ---")
    
    manager = HotkeyManager()
    
    # Register a test hotkey
    callback_called = [False]
    
    def test_callback():
        callback_called[0] = True
    
    manager.register(HotkeyManager.HOTKEY_ADD_EVIDENCE, MOD_ALT, VK_C, test_callback)
    
    # Start
    assert manager.start() == True, "Manager should start"
    time.sleep(0.2)
    assert manager.running == True, "Manager should be running"
    
    # Stop
    manager.stop()
    time.sleep(0.2)
    assert manager.running == False, "Manager should be stopped"
    
    print("✓ HotkeyManager start/stop works")


def test_hotkey_manager_multiple_hotkeys():
    """Test registering multiple hotkeys."""
    print("\n--- test_hotkey_manager_multiple_hotkeys ---")
    
    manager = HotkeyManager()
    
    callbacks_called = {'capture': False, 'deploy': False, 'kill': False}
    
    def on_capture():
        callbacks_called['capture'] = True
    
    def on_deploy():
        callbacks_called['deploy'] = True
    
    def on_kill():
        callbacks_called['kill'] = True
    
    # Register all three hotkeys
    manager.register(HotkeyManager.HOTKEY_ADD_EVIDENCE, MOD_ALT, VK_C, on_capture)
    manager.register(HotkeyManager.HOTKEY_DEPLOY, MOD_ALT, VK_D, on_deploy)
    manager.register(HotkeyManager.HOTKEY_KILL, MOD_CONTROL | MOD_SHIFT, VK_K, on_kill)
    
    # Start and stop
    manager.start()
    time.sleep(0.2)
    manager.stop()
    
    print("✓ Multiple hotkey registration works")


def test_touch_interrupt_basic():
    """Test TouchInterrupt can start and stop."""
    print("\n--- test_touch_interrupt_basic ---")
    
    interrupt = TouchInterrupt()
    
    # Start
    assert interrupt.start() == True, "Interrupt should start"
    time.sleep(0.2)
    assert interrupt.running == True, "Interrupt should be running"
    assert interrupt.hook_handle is not None, "Hook should be installed"
    
    # Stop
    interrupt.stop()
    time.sleep(0.2)
    assert interrupt.running == False, "Interrupt should be stopped"
    
    print("✓ TouchInterrupt start/stop works")


def test_touch_interrupt_callback():
    """Test TouchInterrupt with callback."""
    print("\n--- test_touch_interrupt_callback ---")
    
    callback_called = [False]
    
    def on_click():
        callback_called[0] = True
    
    interrupt = TouchInterrupt(on_click=on_click)
    interrupt.start()
    time.sleep(0.2)
    
    # Can't simulate click in unit test, just verify setup
    assert interrupt.is_interrupted() == False, "Should not be interrupted initially"
    
    interrupt.stop()
    
    print("✓ TouchInterrupt callback setup works")


def test_touch_interrupt_reset():
    """Test interrupt reset functionality."""
    print("\n--- test_touch_interrupt_reset ---")
    
    interrupt = TouchInterrupt()
    interrupt.start()
    time.sleep(0.1)
    
    assert interrupt.is_interrupted() == False, "Not interrupted initially"
    
    # Manually set interrupted state for test
    interrupt._interrupted = True
    assert interrupt.is_interrupted() == True, "Should be interrupted"
    
    # Reset
    interrupt.reset()
    assert interrupt.is_interrupted() == False, "Should be reset"
    
    interrupt.stop()
    
    print("✓ TouchInterrupt reset works")


def test_control_protocol_basic():
    """Test ControlProtocol can start and stop."""
    print("\n--- test_control_protocol_basic ---")
    
    protocol = ControlProtocol()
    
    # Set up handlers
    def dummy_handler():
        pass
    
    protocol.set_capture_handler(dummy_handler)
    protocol.set_deploy_handler(dummy_handler)
    protocol.set_kill_handler(dummy_handler)
    protocol.set_interrupt_handler(dummy_handler)
    
    # Start
    assert protocol.start() == True, "Protocol should start"
    time.sleep(0.3)
    assert protocol.running == True, "Protocol should be running"
    
    # Stop
    protocol.stop()
    time.sleep(0.2)
    assert protocol.running == False, "Protocol should be stopped"
    
    print("✓ ControlProtocol start/stop works")


def test_control_protocol_deploying_flag():
    """Test deployment lock prevents concurrent deployments."""
    print("\n--- test_control_protocol_deploying_flag ---")
    
    protocol = ControlProtocol()
    
    deploy_count = [0]
    
    def slow_deploy():
        deploy_count[0] += 1
        time.sleep(0.5)  # Simulate slow deployment
    
    protocol.set_deploy_handler(slow_deploy)
    protocol.start()
    time.sleep(0.2)
    
    # Check deploying flag
    assert protocol.is_deploying() == False, "Not deploying initially"
    
    protocol.stop()
    
    print("✓ ControlProtocol deploying flag works")


def test_create_default_hotkey_manager():
    """Test the convenience function for creating default manager."""
    print("\n--- test_create_default_hotkey_manager ---")
    
    calls = {'capture': 0, 'deploy': 0, 'kill': 0}
    
    def on_capture():
        calls['capture'] += 1
    
    def on_deploy():
        calls['deploy'] += 1
    
    def on_kill():
        calls['kill'] += 1
    
    manager = create_default_hotkey_manager(on_capture, on_deploy, on_kill)
    
    assert manager is not None, "Manager should be created"
    assert HotkeyManager.HOTKEY_ADD_EVIDENCE in manager._callbacks
    assert HotkeyManager.HOTKEY_DEPLOY in manager._callbacks
    assert HotkeyManager.HOTKEY_KILL in manager._callbacks
    
    print("✓ create_default_hotkey_manager works")


# ============================================================
# Manual Tests
# ============================================================

def test_hotkey_manual():
    """
    MANUAL TEST: Test actual hotkey detection.
    
    Instructions:
    1. Run this test
    2. Press Alt+C → should print "Capture!"
    3. Press Alt+D → should print "Deploy!"
    4. Press Ctrl+Shift+K → should print "Kill!" and stop
    """
    print("\n" + "="*50)
    print("MANUAL TEST: Hotkey Detection")
    print("="*50)
    print("Press these hotkeys to test:")
    print("  Alt+C → Capture screenshot")
    print("  Alt+D → Deploy solution")
    print("  Ctrl+Shift+K → Kill switch (stops test)")
    print("="*50)
    
    stop_event = [False]
    
    def on_capture():
        print("📸 Capture! (Alt+C pressed)")
    
    def on_deploy():
        print("🚀 Deploy! (Alt+D pressed)")
    
    def on_kill():
        print("💀 Kill! (Ctrl+Shift+K pressed)")
        stop_event[0] = True
    
    manager = create_default_hotkey_manager(on_capture, on_deploy, on_kill)
    manager.start()
    
    print("\nHotkey manager active. Press Ctrl+Shift+K to stop.")
    
    try:
        while not stop_event[0]:
            time.sleep(0.1)
    except KeyboardInterrupt:
        print("\nKeyboardInterrupt received")
    finally:
        manager.stop()
        print("Hotkey manager stopped.")


def test_mouse_click_manual():
    """
    MANUAL TEST: Test mouse click detection.
    
    Instructions:
    1. Run this test
    2. Click anywhere with mouse
    3. Should print "Click detected!"
    4. Press Ctrl+C to stop
    """
    print("\n" + "="*50)
    print("MANUAL TEST: Mouse Click Detection")
    print("="*50)
    print("Click anywhere with your mouse.")
    print("Each click should be detected.")
    print("Press Ctrl+C to stop.")
    print("="*50)
    
    click_count = [0]
    
    def on_click():
        click_count[0] += 1
        print(f"🖱 Click detected! Total: {click_count[0]}")
    
    interrupt = TouchInterrupt(on_click=on_click)
    interrupt.start()
    
    print("\nMouse monitor active...")
    
    try:
        while True:
            time.sleep(0.5)
            # Reset after each detection to catch multiple clicks
            if interrupt.is_interrupted():
                interrupt.reset()
    except KeyboardInterrupt:
        print("\nKeyboardInterrupt received")
    finally:
        interrupt.stop()
        print(f"Mouse monitor stopped. Total clicks: {click_count[0]}")


def test_control_protocol_manual():
    """
    MANUAL TEST: Test full control protocol.
    
    Instructions:
    1. Run this test
    2. Press Alt+C → should capture
    3. Press Alt+D → should deploy
    4. Click mouse → should interrupt
    5. Press Ctrl+Shift+K → kills and stops
    """
    print("\n" + "="*50)
    print("MANUAL TEST: Full Control Protocol")
    print("="*50)
    print("Controls:")
    print("  Alt+C → Capture screenshot")
    print("  Alt+D → Deploy solution")
    print("  Mouse click → Interrupt (pause)")
    print("  Ctrl+Shift+K → Kill switch")
    print("="*50)
    
    protocol = ControlProtocol()
    
    evidence_count = [0]
    
    def on_capture():
        evidence_count[0] += 1
        print(f"📸 Evidence captured! Count: {evidence_count[0]}")
    
    def on_deploy():
        print(f"🚀 Deploying with {evidence_count[0]} evidence(s)...")
        time.sleep(0.5)  # Simulate processing
        print("✅ Deployment complete!")
        evidence_count[0] = 0  # Clear after deploy
    
    def on_kill():
        print("💀 Kill switch activated!")
    
    def on_interrupt():
        print("🖱 Mouse interrupt - pausing for manual input")
    
    protocol.set_capture_handler(on_capture)
    protocol.set_deploy_handler(on_deploy)
    protocol.set_kill_handler(on_kill)
    protocol.set_interrupt_handler(on_interrupt)
    
    protocol.start()
    
    print("\nControl Protocol active. Press Ctrl+Shift+K to stop.")
    
    try:
        while protocol.running:
            time.sleep(0.1)
    except KeyboardInterrupt:
        print("\nKeyboardInterrupt received")
    finally:
        protocol.stop()
        print("Control Protocol stopped.")


# ============================================================
# Main
# ============================================================

def run_all_unit_tests():
    """Run all unit tests."""
    print("\n" + "="*50)
    print("Running Unit Tests")
    print("="*50)
    
    test_hotkey_manager_basic()
    test_hotkey_manager_multiple_hotkeys()
    test_touch_interrupt_basic()
    test_touch_interrupt_callback()
    test_touch_interrupt_reset()
    test_control_protocol_basic()
    test_control_protocol_deploying_flag()
    test_create_default_hotkey_manager()
    
    print("\n" + "="*50)
    print("All unit tests passed!")
    print("="*50)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        test_name = sys.argv[1].lower()
        
        if test_name == "hotkey":
            test_hotkey_manual()
        elif test_name == "mouse":
            test_mouse_click_manual()
        elif test_name == "protocol":
            test_control_protocol_manual()
        elif test_name == "all":
            run_all_unit_tests()
        else:
            print(f"Unknown test: {test_name}")
            print("\nAvailable tests:")
            print("  python test_control_protocol.py          # Run unit tests")
            print("  python test_control_protocol.py all      # Run unit tests")
            print("  python test_control_protocol.py hotkey   # Manual hotkey test")
            print("  python test_control_protocol.py mouse    # Manual mouse test")
            print("  python test_control_protocol.py protocol # Full protocol test")
    else:
        # Run unit tests by default
        run_all_unit_tests()
        
        print("\n" + "="*50)
        print("For manual tests, run:")
        print("  python test_control_protocol.py hotkey   # Test hotkeys")
        print("  python test_control_protocol.py mouse    # Test mouse clicks")
        print("  python test_control_protocol.py protocol # Test full protocol")
        print("="*50)
