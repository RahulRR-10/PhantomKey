# ============================================================
# PhantomKey v6.0 - Integration Tests
# ============================================================
# Tests for the complete end-to-end PhantomKey system.
# Run these after implementing Phase 6.
# ============================================================

import time
import sys
import os
import threading

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.ghost_hand import GhostHand
from core.stealth_capture import StealthPerception
from core.context_brain import ContextBrain
from core.control_protocol import ControlProtocol
from ai.api_client import AIClient


# ============================================================
# Unit Tests
# ============================================================

def test_api_connection():
    """Test Azure OpenAI API connection."""
    print("\n--- test_api_connection ---")
    
    try:
        client = AIClient()
        assert client.test_connection() == True
        print("✓ API connection works")
    except Exception as e:
        print(f"✗ API connection failed: {e}")
        return False
    
    return True


def test_screen_capture():
    """Test screen capture functionality."""
    print("\n--- test_screen_capture ---")
    
    perception = StealthPerception()
    
    # Capture a screenshot
    perception.add_evidence()
    assert perception.get_evidence_count() == 1
    
    # Deploy (should return the image)
    images = perception.deploy_evidence()
    assert len(images) >= 1  # At least 1 (may auto-capture)
    assert len(images[0]) > 1000  # Base64 should be substantial
    
    # Stack should be empty after flush
    assert perception.get_evidence_count() == 0
    
    print("✓ Screen capture works")
    return True


def test_ghost_hand_lifecycle():
    """Test GhostHand start/stop lifecycle."""
    print("\n--- test_ghost_hand_lifecycle ---")
    
    gh = GhostHand()
    
    # Start
    gh.start()
    time.sleep(0.3)
    assert gh.running == True
    assert gh.hook_handle is not None
    
    # Pause/Resume
    gh.pause()
    assert gh.is_paused() == True
    gh.resume()
    assert gh.is_paused() == False
    
    # Stop
    gh.stop()
    time.sleep(0.3)
    assert gh.running == False
    
    print("✓ GhostHand lifecycle works")
    return True


def test_control_protocol_lifecycle():
    """Test ControlProtocol start/stop lifecycle."""
    print("\n--- test_control_protocol_lifecycle ---")
    
    control = ControlProtocol()
    
    # Set dummy handlers
    control.set_capture_handler(lambda: None)
    control.set_deploy_handler(lambda: None)
    control.set_kill_handler(lambda: None)
    control.set_interrupt_handler(lambda: None)
    
    # Start
    assert control.start() == True
    time.sleep(0.3)
    assert control.running == True
    
    # Stop
    control.stop()
    time.sleep(0.3)
    assert control.running == False
    
    print("✓ ControlProtocol lifecycle works")
    return True


def test_context_brain():
    """Test ContextBrain with a simple query."""
    print("\n--- test_context_brain ---")
    
    try:
        brain = ContextBrain()
        
        # Test with a simple instruction (no images)
        # This uses the text-only request
        from ai.prompt_engine import PromptBuilder
        builder = PromptBuilder()
        messages = builder.build_text_request(
            user_instruction="Output only: print('hello')",
            ghost_state=None,
            audio_context=None
        )
        
        code = brain.ai_client.generate_sync(messages)
        assert "print" in code.lower()
        
        print(f"✓ ContextBrain works (got: {code[:30]}...)")
        return True
        
    except Exception as e:
        print(f"✗ ContextBrain test failed: {e}")
        return False


def test_full_component_wiring():
    """Test that all components wire together correctly."""
    print("\n--- test_full_component_wiring ---")
    
    # Initialize all components
    ai_client = AIClient()
    ghost_hand = GhostHand()
    perception = StealthPerception()
    brain = ContextBrain(ai_client=ai_client)
    control = ControlProtocol()
    
    # Track callback invocations
    callbacks_called = {
        'capture': False,
        'deploy': False,
        'interrupt': False,
        'kill': False
    }
    
    def on_capture():
        callbacks_called['capture'] = True
        perception.add_evidence()
    
    def on_deploy():
        callbacks_called['deploy'] = True
        ghost_hand.pause()
        images = perception.deploy_evidence()
        # Don't actually call AI in this test
        ghost_hand.resume()
    
    def on_interrupt():
        callbacks_called['interrupt'] = True
        ghost_hand.pause()
    
    def on_kill():
        callbacks_called['kill'] = True
    
    # Wire handlers
    control.set_capture_handler(on_capture)
    control.set_deploy_handler(on_deploy)
    control.set_interrupt_handler(on_interrupt)
    control.set_kill_handler(on_kill)
    
    # Start components
    ghost_hand.pause()  # Start paused
    ghost_hand.start()
    control.start()
    
    time.sleep(0.3)
    
    # Simulate callbacks (manually invoke)
    on_capture()
    assert callbacks_called['capture'] == True
    assert perception.get_evidence_count() == 1  # Capture adds one
    
    on_deploy()  # This clears the evidence
    assert callbacks_called['deploy'] == True
    assert perception.get_evidence_count() == 0  # deploy_evidence clears it
    
    on_interrupt()
    assert callbacks_called['interrupt'] == True
    assert ghost_hand.is_paused() == True
    
    # Cleanup
    control.stop()
    ghost_hand.stop()
    
    print("✓ Full component wiring works")
    return True


# ============================================================
# Manual Tests (require user interaction)
# ============================================================

def test_full_pipeline_manual():
    """
    MANUAL TEST: Full end-to-end pipeline.
    
    Instructions:
    1. Run this test
    2. Open Notepad or any text editor
    3. Press Alt+C to capture screenshot(s)
    4. Press Alt+D to deploy AI solution
    5. Type random keys - should see AI code appear
    6. Click mouse to pause, type manually
    7. Press Alt+D to resume
    8. Press Ctrl+Shift+K to kill
    """
    print("\n" + "="*60)
    print("MANUAL TEST: Full Pipeline")
    print("="*60)
    print("""
Instructions:
1. Open Notepad or VS Code
2. Show some code or a problem you want to solve
3. Press Alt+C to capture screenshot(s)
4. Press Alt+D to deploy - AI will analyze and generate code
5. Type ANY keys - AI code will appear instead!
6. Click mouse to pause and type manually
7. Press Alt+D to resume with AI
8. Press Ctrl+Shift+K to exit

Starting in 3 seconds...
    """)
    
    time.sleep(3)
    
    # Import and run main
    from main import PhantomKey
    
    phantom = PhantomKey(debug=True)
    phantom.start()
    phantom.wait()


def test_elastic_substitution_manual():
    """
    MANUAL TEST: Test elastic substitution without AI.
    
    Loads a fixed string and verifies typing produces it.
    """
    print("\n" + "="*60)
    print("MANUAL TEST: Elastic Substitution")
    print("="*60)
    print("""
Instructions:
1. Open Notepad
2. Test starts in 3 seconds
3. Type any 20 keys
4. You should see "HELLO PHANTOM KEY!" appear instead
5. Press Ctrl+C in terminal to stop
    """)
    
    time.sleep(3)
    
    gh = GhostHand()
    gh.load_solution("HELLO PHANTOM KEY!")
    gh.start()
    
    print("Ghost Hand ACTIVE. Type in Notepad now...")
    
    try:
        while not gh.buffer.is_empty():
            time.sleep(0.1)
        print("\n✓ Buffer exhausted. Solution fully typed!")
    except KeyboardInterrupt:
        pass
    finally:
        gh.stop()
        print("Ghost Hand stopped.")


def test_hotkey_detection_manual():
    """
    MANUAL TEST: Test hotkey detection.
    """
    print("\n" + "="*60)
    print("MANUAL TEST: Hotkey Detection")
    print("="*60)
    print("""
Instructions:
1. Press Alt+C - should see "Capture" message
2. Press Alt+D - should see "Deploy" message
3. Press Ctrl+Shift+K to exit
    """)
    
    control = ControlProtocol()
    
    def on_capture():
        print("📸 Alt+C pressed - CAPTURE!")
    
    def on_deploy():
        print("🚀 Alt+D pressed - DEPLOY!")
    
    def on_kill():
        print("💀 Ctrl+Shift+K pressed - KILL!")
        control.stop()
    
    control.set_capture_handler(on_capture)
    control.set_deploy_handler(on_deploy)
    control.set_kill_handler(on_kill)
    control.set_interrupt_handler(lambda: print("🖱 Mouse clicked!"))
    
    control.start()
    print("\nHotkeys registered. Press keys to test...")
    
    try:
        while control.running:
            time.sleep(0.1)
    except KeyboardInterrupt:
        control.stop()


# ============================================================
# Main Test Runner
# ============================================================

def run_unit_tests():
    """Run all unit tests."""
    print("\n" + "="*60)
    print("Running PhantomKey Unit Tests")
    print("="*60)
    
    results = []
    
    results.append(("API Connection", test_api_connection()))
    results.append(("Screen Capture", test_screen_capture()))
    results.append(("GhostHand Lifecycle", test_ghost_hand_lifecycle()))
    results.append(("ControlProtocol Lifecycle", test_control_protocol_lifecycle()))
    results.append(("Context Brain", test_context_brain()))
    results.append(("Component Wiring", test_full_component_wiring()))
    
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
    import sys
    
    if len(sys.argv) > 1:
        test_name = sys.argv[1]
        
        if test_name == "full":
            test_full_pipeline_manual()
        elif test_name == "elastic":
            test_elastic_substitution_manual()
        elif test_name == "hotkey":
            test_hotkey_detection_manual()
        else:
            print(f"Unknown test: {test_name}")
            print("\nAvailable manual tests:")
            print("  python test_integration.py full     # Full pipeline")
            print("  python test_integration.py elastic  # Elastic substitution")
            print("  python test_integration.py hotkey   # Hotkey detection")
    else:
        # Run unit tests
        success = run_unit_tests()
        
        print("\nFor manual tests, run:")
        print("  python test_integration.py full     # Full pipeline")
        print("  python test_integration.py elastic  # Elastic substitution")
        print("  python test_integration.py hotkey   # Hotkey detection")
        
        sys.exit(0 if success else 1)
