# ============================================================
# PhantomKey - Audio Test Suite Runner
# ============================================================
# Runs all audio-related tests in sequence.
# ============================================================

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    """Run all audio tests."""
    print("="*70)
    print("PhantomKey Audio Integration - Full Test Suite")
    print("="*70)
    
    results = {}
    
    # Phase 1: Audio Capture
    try:
        from tests.test_audio_capture import run_phase1_tests
        results["Phase 1: Audio Capture"] = run_phase1_tests()
    except Exception as e:
        print(f"Phase 1 error: {e}")
        results["Phase 1: Audio Capture"] = False
    
    # Phase 2: Local Whisper
    try:
        from tests.test_local_whisper import run_phase2_tests
        results["Phase 2: Local Whisper"] = run_phase2_tests()
    except Exception as e:
        print(f"Phase 2 error: {e}")
        results["Phase 2: Local Whisper"] = False
    
    # Phase 3: Instruction Classifier
    try:
        from tests.test_instruction_classifier import run_phase3_tests
        results["Phase 3: Instruction Classifier"] = run_phase3_tests()
    except Exception as e:
        print(f"Phase 3 error: {e}")
        results["Phase 3: Instruction Classifier"] = False
    
    # Phase 4: Audio Processor
    try:
        from tests.test_audio_processor import run_phase4_tests
        results["Phase 4: Audio Processor"] = run_phase4_tests()
    except Exception as e:
        print(f"Phase 4 error: {e}")
        results["Phase 4: Audio Processor"] = False
    
    # Phase 5: Integration
    try:
        from tests.test_audio_integration import run_phase5_tests
        results["Phase 5: Integration"] = run_phase5_tests()
    except Exception as e:
        print(f"Phase 5 error: {e}")
        results["Phase 5: Integration"] = False
    
    # Final Summary
    print("\n" + "="*70)
    print("FINAL SUMMARY")
    print("="*70)
    
    all_passed = True
    for phase, passed in results.items():
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"  {status}: {phase}")
        if not passed:
            all_passed = False
    
    print("="*70)
    if all_passed:
        print("🎉 ALL TESTS PASSED - Ready for integration!")
    else:
        print("⚠ SOME TESTS FAILED - Please fix before integration")
    print("="*70)
    
    return all_passed


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
