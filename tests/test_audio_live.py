# ============================================================
# PhantomKey - Live Audio Capture Test
# ============================================================
# Real-time test for audio capture and transcription.
# Use this to verify your microphone is working.
# ============================================================

import sys
import os
import time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_microphone_capture():
    """Test that microphone captures audio."""
    print("\n" + "="*60)
    print("TEST 1: Microphone Audio Capture")
    print("="*60)
    
    try:
        import soundcard as sc
        
        print("\n📍 Available microphones:")
        mics = sc.all_microphones()
        for i, mic in enumerate(mics):
            print(f"  [{i}] {mic.name}")
        
        default_mic = sc.default_microphone()
        print(f"\n✓ Using default: {default_mic.name}")
        
        print("\n🎤 Recording 3 seconds of audio...")
        print("   SPEAK NOW into your microphone!")
        
        captured_windows = []
        
        with default_mic.recorder(samplerate=16000, channels=1) as recorder:
            for i in range(6):  # 6 windows of 0.5s = 3 seconds
                audio = recorder.record(numframes=8000)  # 0.5s at 16kHz
                
                # Convert safely
                if isinstance(audio, np.ndarray):
                    audio = audio.flatten().astype(np.float32)
                else:
                    audio = np.frombuffer(audio, dtype=np.float32).flatten()
                
                rms = float(np.sqrt(np.mean(audio ** 2)))
                captured_windows.append((audio, rms))
                
                # Visual feedback
                bars = int(rms * 100)
                print(f"   [{i+1}/6] RMS: {rms:.4f} {'█' * min(bars, 50)}")
                
        print("\n✓ Audio captured successfully!")
        
        # Analyze results
        non_silent = sum(1 for _, rms in captured_windows if rms > 0.01)
        print(f"\n📊 Analysis:")
        print(f"   Total windows: {len(captured_windows)}")
        print(f"   Non-silent windows: {non_silent}")
        print(f"   Silent windows: {len(captured_windows) - non_silent}")
        
        if non_silent == 0:
            print("\n⚠ WARNING: No audio detected!")
            print("   Possible issues:")
            print("   - Microphone is muted")
            print("   - Wrong microphone selected")
            print("   - Microphone volume too low")
            return False
        
        print("\n✓ Audio capture working!")
        return True
        
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_whisper_transcription():
    """Test Whisper model loading and transcription."""
    print("\n" + "="*60)
    print("TEST 2: Whisper Model & Transcription")
    print("="*60)
    
    try:
        from ai.local_whisper import LocalWhisper
        
        print("\n⚙ Initializing Whisper (tiny.en for fast testing)...")
        whisper = LocalWhisper(model_size="tiny.en", compute_type="int8")
        
        print("📥 Loading model...")
        if not whisper.load_model():
            print("✗ Model failed to load!")
            return False
        
        print("✓ Model loaded successfully!")
        
        print("\n🎤 Recording 5 seconds for transcription...")
        print("   SPEAK A CLEAR SENTENCE NOW!")
        
        import soundcard as sc
        mic = sc.default_microphone()
        
        with mic.recorder(samplerate=16000, channels=1) as recorder:
            # Record 5 seconds
            audio = recorder.record(numframes=80000)  # 5s at 16kHz
            
            # Convert safely
            if isinstance(audio, np.ndarray):
                audio = audio.flatten().astype(np.float32)
            else:
                audio = np.frombuffer(audio, dtype=np.float32).flatten()
        
        print("\n🔄 Transcribing...")
        
        # Add to whisper buffer
        whisper.add_audio(audio)
        
        # Transcribe
        start_time = time.time()
        transcript = whisper.transcribe()
        elapsed = time.time() - start_time
        
        print(f"\n✓ Transcription complete in {elapsed:.2f}s")
        print(f"\n📝 Result: \"{transcript}\"")
        
        if not transcript or len(transcript.strip()) == 0:
            print("\n⚠ WARNING: Empty transcription!")
            print("   Possible issues:")
            print("   - Audio too quiet")
            print("   - No speech detected")
            print("   - Background noise only")
            return False
        
        print("\n✓ Whisper transcription working!")
        return True
        
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_full_pipeline():
    """Test the complete audio pipeline."""
    print("\n" + "="*60)
    print("TEST 3: Full Audio Pipeline")
    print("="*60)
    
    try:
        from core.audio_capture import AudioCapture
        from core.audio_processor import AudioProcessor
        from ai.local_whisper import LocalWhisper
        from ai.instruction_classifier import InstructionClassifier
        
        detected_instructions = []
        
        def on_instruction(text):
            detected_instructions.append(text)
            print(f"\n🎯 DETECTED: \"{text}\"")
        
        print("\n⚙ Setting up components...")
        
        # Create components
        whisper = LocalWhisper(model_size="tiny.en", compute_type="int8")
        classifier = InstructionClassifier()
        
        processor = AudioProcessor(
            local_whisper=whisper,
            classifier=classifier,
            on_coding_instruction=on_instruction,
            transcription_interval=1.0,  # Check every 1 second
            min_phrase_length=2,  # Lower threshold for testing
            action_cooldown=3.0
        )
        
        capture = AudioCapture(
            window_duration=0.5,
            energy_threshold=0.005,  # Lower threshold for testing
            on_audio_window=processor.on_audio_window
        )
        
        print("✓ Components created")
        
        # Start everything
        print("\n🚀 Starting audio pipeline...")
        processor.start()
        capture.start()
        
        print("\n🎤 SPEAK A CODING INSTRUCTION for 10 seconds!")
        print("   Examples:")
        print("   - 'use a hashmap instead'")
        print("   - 'add error handling'")
        print("   - 'try dynamic programming'")
        print("\n   Recording...")
        
        # Record for 10 seconds
        for i in range(10):
            time.sleep(1)
            print(f"   {10-i} seconds remaining...")
        
        # Stop
        capture.stop()
        processor.stop()
        
        # Results
        stats = processor.get_stats()
        print(f"\n📊 Results:")
        print(f"   Transcriptions: {stats['transcriptions']}")
        print(f"   Coding Instructions: {stats['coding_instructions']}")
        print(f"   Chitchat Filtered: {stats['chitchat_filtered']}")
        print(f"   Detected: {detected_instructions}")
        
        if stats['transcriptions'] == 0:
            print("\n⚠ WARNING: No transcriptions!")
            print("   The Whisper model may not be working.")
            return False
        
        if stats['coding_instructions'] == 0 and stats['chitchat_filtered'] == 0:
            print("\n⚠ WARNING: No classification occurred!")
            print("   The classifier may not be working.")
            return False
        
        print("\n✓ Full pipeline working!")
        return True
        
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all tests."""
    print("\n" + "="*70)
    print("PhantomKey - Live Audio System Test")
    print("="*70)
    print("\nThis will test:")
    print("  1. Microphone capture")
    print("  2. Whisper transcription")
    print("  3. Full audio pipeline")
    print("\nMake sure:")
    print("  ✓ Your microphone is plugged in")
    print("  ✓ Microphone is not muted")
    print("  ✓ You're in a quiet environment")
    
    input("\nPress ENTER to start tests...")
    
    results = []
    
    # Test 1: Microphone
    results.append(("Microphone Capture", test_microphone_capture()))
    
    if not results[0][1]:
        print("\n⚠ Microphone test failed - skipping further tests")
        return False
    
    # Test 2: Whisper
    results.append(("Whisper Transcription", test_whisper_transcription()))
    
    if not results[1][1]:
        print("\n⚠ Whisper test failed - skipping pipeline test")
        return False
    
    # Test 3: Full pipeline
    results.append(("Full Pipeline", test_full_pipeline()))
    
    # Summary
    print("\n" + "="*70)
    print("TEST SUMMARY")
    print("="*70)
    
    all_passed = True
    for name, passed in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"  {status}: {name}")
        if not passed:
            all_passed = False
    
    print("="*70)
    
    if all_passed:
        print("\n🎉 All tests passed! Your audio system is working.")
        print("\nYou can now use: python main.py --audio")
    else:
        print("\n⚠ Some tests failed. Check the output above for details.")
    
    return all_passed


if __name__ == "__main__":
    try:
        success = main()
        sys.exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n⚠ Test interrupted by user")
        sys.exit(1)
