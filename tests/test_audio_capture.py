# ============================================================
# PhantomKey - Audio Capture Tests
# ============================================================

import sys
import os
import time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.audio_capture import AudioCapture, MockAudioCapture


class TestAudioCapture:
    """Test suite for AudioCapture module."""
    
    @staticmethod
    def test_rms_calculation():
        """Test RMS energy calculation."""
        print("\n--- test_rms_calculation ---")
        
        # Test silence (all zeros)
        silence = np.zeros(16000, dtype=np.float32)
        rms = AudioCapture.calculate_rms(silence)
        assert rms == 0.0, f"Expected 0.0, got {rms}"
        print(f"  ✓ Silence RMS: {rms}")
        
        # Test known signal (sine wave)
        t = np.linspace(0, 1, 16000, dtype=np.float32)
        sine = np.sin(2 * np.pi * 440 * t) * 0.5  # 440Hz, amplitude 0.5
        rms = AudioCapture.calculate_rms(sine)
        expected = 0.5 / np.sqrt(2)  # RMS of sine wave
        assert abs(rms - expected) < 0.01, f"Expected ~{expected:.3f}, got {rms:.3f}"
        print(f"  ✓ Sine wave RMS: {rms:.3f} (expected ~{expected:.3f})")
        
        # Test noise
        noise = np.random.randn(16000).astype(np.float32) * 0.1
        rms = AudioCapture.calculate_rms(noise)
        assert 0.05 < rms < 0.15, f"Noise RMS out of range: {rms}"
        print(f"  ✓ Noise RMS: {rms:.3f}")
        
        print("✓ RMS calculation tests passed")
        return True
    
    @staticmethod
    def test_energy_gate():
        """Test that silence is skipped and speech passes."""
        print("\n--- test_energy_gate ---")
        
        captured_windows = []
        
        def on_window(audio):
            captured_windows.append(audio)
        
        capture = MockAudioCapture(
            sample_rate=16000,
            window_duration=0.1,  # Short for testing
            energy_threshold=0.01,
            on_audio_window=on_window
        )
        
        # Inject test audio
        silence = np.zeros(1600, dtype=np.float32)
        speech = np.random.randn(1600).astype(np.float32) * 0.1
        
        capture.inject_test_audio(silence)
        capture.inject_test_audio(speech)
        capture.inject_test_audio(silence)
        capture.inject_test_audio(speech)
        
        capture.start()
        time.sleep(0.6)  # Let it process
        capture.stop()
        
        stats = capture.get_stats()
        print(f"  Windows captured: {stats['windows_captured']}")
        print(f"  Windows skipped (silence): {stats['windows_skipped_silence']}")
        
        assert stats['windows_captured'] == 2, f"Expected 2 captured, got {stats['windows_captured']}"
        assert stats['windows_skipped_silence'] >= 2, f"Expected >=2 skipped, got {stats['windows_skipped_silence']}"
        
        print("✓ Energy gate tests passed")
        return True
    
    @staticmethod
    def test_pause_resume():
        """Test pause and resume functionality."""
        print("\n--- test_pause_resume ---")
        
        captured_count = [0]
        
        def on_window(audio):
            captured_count[0] += 1
        
        capture = MockAudioCapture(
            sample_rate=16000,
            window_duration=0.1,
            energy_threshold=0.001,  # Very low to capture everything
            on_audio_window=on_window
        )
        
        # Inject speech
        for _ in range(10):
            capture.inject_test_audio(np.random.randn(1600).astype(np.float32) * 0.1)
        
        capture.start()
        time.sleep(0.3)
        
        count_before_pause = captured_count[0]
        capture.pause()
        time.sleep(0.3)
        count_during_pause = captured_count[0]
        
        assert count_during_pause == count_before_pause, "Capture should be paused"
        print(f"  ✓ Count before pause: {count_before_pause}, during pause: {count_during_pause}")
        
        capture.resume()
        time.sleep(0.3)
        count_after_resume = captured_count[0]
        
        capture.stop()
        
        print(f"  ✓ Count after resume: {count_after_resume}")
        print("✓ Pause/resume tests passed")
        return True
    
    @staticmethod
    def test_hardware_available():
        """Test if audio hardware is available (informational)."""
        print("\n--- test_hardware_available ---")
        
        try:
            import soundcard as sc
            mics = sc.all_microphones()
            print(f"  Found {len(mics)} microphone(s):")
            for m in mics[:3]:  # Show first 3
                print(f"    - {m.name}")
            
            default = sc.default_microphone()
            print(f"  Default: {default.name}")
            print("✓ Hardware available")
            return True
            
        except Exception as e:
            print(f"  ⚠ Hardware test skipped: {e}")
            return True  # Don't fail - hardware may not be available in CI


def run_phase1_tests():
    """Run all Phase 1 tests."""
    print("\n" + "="*60)
    print("PHASE 1: Audio Capture Tests")
    print("="*60)
    
    tests = TestAudioCapture()
    
    results = []
    results.append(("RMS Calculation", tests.test_rms_calculation()))
    results.append(("Energy Gate", tests.test_energy_gate()))
    results.append(("Pause/Resume", tests.test_pause_resume()))
    results.append(("Hardware Check", tests.test_hardware_available()))
    
    print("\n" + "="*60)
    print("PHASE 1 RESULTS")
    print("="*60)
    
    all_passed = True
    for name, passed in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"  {status}: {name}")
        if not passed:
            all_passed = False
    
    return all_passed


if __name__ == "__main__":
    success = run_phase1_tests()
    
    if success:
        print("\n✓ All Phase 1 tests passed!")
        print("Ready to proceed to Phase 2: Local Whisper ASR")
        sys.exit(0)
    else:
        print("\n✗ Some tests failed")
        sys.exit(1)
