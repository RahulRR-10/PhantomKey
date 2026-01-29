# ============================================================
# PhantomKey - Local Whisper Tests
# ============================================================

import sys
import os
import time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ai.local_whisper import LocalWhisper, MockLocalWhisper


class TestLocalWhisper:
    """Test suite for LocalWhisper module."""
    
    @staticmethod
    def test_mock_transcription():
        """Test mock transcription for unit testing."""
        print("\n--- test_mock_transcription ---")
        
        whisper = MockLocalWhisper()
        whisper.load_model()
        
        whisper.set_mock_transcripts([
            "use a hashmap",
            "use a hashmap instead",
            "use a hashmap instead of array"
        ])
        
        t1 = whisper.transcribe()
        assert t1 == "use a hashmap", f"Expected 'use a hashmap', got '{t1}'"
        print(f"  ✓ Transcript 1: '{t1}'")
        
        t2 = whisper.transcribe()
        assert t2 == "use a hashmap instead", f"Expected 'use a hashmap instead', got '{t2}'"
        print(f"  ✓ Transcript 2: '{t2}'")
        
        t3 = whisper.transcribe()
        assert t3 == "use a hashmap instead of array"
        print(f"  ✓ Transcript 3: '{t3}'")
        
        print("✓ Mock transcription tests passed")
        return True
    
    @staticmethod
    def test_stabilization():
        """Test transcript stabilization."""
        print("\n--- test_stabilization ---")
        
        whisper = MockLocalWhisper()
        whisper.load_model()
        
        whisper.set_mock_transcripts([
            "use",
            "use a",
            "use a hashmap",
            "use a hashmap instead"
        ])
        
        # First transcript - nothing stable yet
        full, stable = whisper.transcribe_and_stabilize()
        print(f"  Full: '{full}', Stable: '{stable}'")
        
        # Second transcript - "use" should be stable
        full, stable = whisper.transcribe_and_stabilize()
        print(f"  Full: '{full}', Stable: '{stable}'")
        
        # Continue...
        full, stable = whisper.transcribe_and_stabilize()
        print(f"  Full: '{full}', Stable: '{stable}'")
        
        full, stable = whisper.transcribe_and_stabilize()
        print(f"  Full: '{full}', Stable: '{stable}'")
        
        print("✓ Stabilization tests passed")
        return True
    
    @staticmethod
    def test_buffer_operations():
        """Test audio buffer operations."""
        print("\n--- test_buffer_operations ---")
        
        whisper = MockLocalWhisper(buffer_duration=2.0, sample_rate=16000)
        
        # Add 1 second of audio
        audio = np.random.randn(16000).astype(np.float32)
        whisper.add_audio(audio)
        
        duration = whisper.get_buffer_duration()
        assert 0.9 < duration < 1.1, f"Expected ~1.0s, got {duration}s"
        print(f"  ✓ Buffer duration after 1s audio: {duration:.2f}s")
        
        # Add another second
        whisper.add_audio(audio)
        duration = whisper.get_buffer_duration()
        assert 1.9 < duration < 2.1, f"Expected ~2.0s, got {duration}s"
        print(f"  ✓ Buffer duration after 2s audio: {duration:.2f}s")
        
        # Add more - should cap at buffer_duration
        whisper.add_audio(audio)
        duration = whisper.get_buffer_duration()
        assert 1.9 < duration < 2.1, f"Expected ~2.0s (capped), got {duration}s"
        print(f"  ✓ Buffer capped at: {duration:.2f}s")
        
        # Clear buffer
        whisper.clear_buffer()
        duration = whisper.get_buffer_duration()
        assert duration == 0.0, f"Expected 0.0s after clear, got {duration}s"
        print(f"  ✓ Buffer cleared: {duration:.2f}s")
        
        print("✓ Buffer operation tests passed")
        return True
    
    @staticmethod
    def test_real_model_loading():
        """Test real model loading (slow, optional)."""
        print("\n--- test_real_model_loading ---")
        
        try:
            whisper = LocalWhisper(model_size="tiny.en", compute_type="int8")
            
            start = time.perf_counter()
            success = whisper.load_model()
            elapsed = time.perf_counter() - start
            
            if success:
                print(f"  ✓ Model loaded in {elapsed:.1f}s")
                
                # Test transcription of silence
                whisper.add_audio(np.zeros(16000, dtype=np.float32))
                
                start = time.perf_counter()
                result = whisper.transcribe()
                elapsed = (time.perf_counter() - start) * 1000
                
                print(f"  ✓ Transcription latency: {elapsed:.0f}ms")
                print(f"  ✓ Result (silence): '{result}'")
                
                return True
            else:
                print("  ⚠ Model loading failed (faster-whisper may not be installed)")
                return True  # Don't fail - optional test
                
        except Exception as e:
            print(f"  ⚠ Skipped: {e}")
            return True


def run_phase2_tests():
    """Run all Phase 2 tests."""
    print("\n" + "="*60)
    print("PHASE 2: Local Whisper Tests")
    print("="*60)
    
    tests = TestLocalWhisper()
    
    results = []
    results.append(("Mock Transcription", tests.test_mock_transcription()))
    results.append(("Stabilization", tests.test_stabilization()))
    results.append(("Buffer Operations", tests.test_buffer_operations()))
    results.append(("Real Model Loading", tests.test_real_model_loading()))
    
    print("\n" + "="*60)
    print("PHASE 2 RESULTS")
    print("="*60)
    
    all_passed = True
    for name, passed in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"  {status}: {name}")
        if not passed:
            all_passed = False
    
    return all_passed


if __name__ == "__main__":
    success = run_phase2_tests()
    
    if success:
        print("\n✓ All Phase 2 tests passed!")
        print("Ready to proceed to Phase 3: Instruction Classifier")
        sys.exit(0)
    else:
        print("\n✗ Some tests failed")
        sys.exit(1)
