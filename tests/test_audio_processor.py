# ============================================================
# PhantomKey - Audio Processor Tests
# ============================================================

import sys
import os
import time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.audio_processor import AudioProcessor
from ai.local_whisper import MockLocalWhisper
from ai.instruction_classifier import MockInstructionClassifier


class TestAudioProcessor:
    """Test suite for AudioProcessor module."""
    
    @staticmethod
    def test_coding_instruction_detection():
        """Test that coding instructions trigger callback."""
        print("\n--- test_coding_instruction_detection ---")
        
        detected_instructions = []
        
        def on_instruction(text):
            detected_instructions.append(text)
        
        whisper = MockLocalWhisper()
        classifier = MockInstructionClassifier()
        
        # Set up mock transcripts
        whisper.set_mock_transcripts([
            "use a hashmap",
            "use a hashmap instead",
            "use a hashmap instead of array"
        ])
        
        processor = AudioProcessor(
            local_whisper=whisper,
            classifier=classifier,
            on_coding_instruction=on_instruction,
            transcription_interval=0.1,
            min_phrase_length=3,
            action_cooldown=0.5
        )
        
        processor.start()
        time.sleep(0.5)
        processor.stop()
        
        print(f"  Detected instructions: {detected_instructions}")
        print(f"  Stats: {processor.get_stats()}")
        
        # Should have detected at least one coding instruction
        assert processor.stats["coding_instructions"] >= 1, "Should detect coding instructions"
        print("✓ Coding instruction detection tests passed")
        return True
    
    @staticmethod
    def test_chitchat_filtering():
        """Test that chitchat is filtered out."""
        print("\n--- test_chitchat_filtering ---")
        
        detected_instructions = []
        
        def on_instruction(text):
            detected_instructions.append(text)
        
        whisper = MockLocalWhisper()
        classifier = MockInstructionClassifier()
        
        # Set up chitchat transcripts
        whisper.set_mock_transcripts([
            "how are you",
            "how are you doing",
            "how are you doing today"
        ])
        
        processor = AudioProcessor(
            local_whisper=whisper,
            classifier=classifier,
            on_coding_instruction=on_instruction,
            transcription_interval=0.1,
            min_phrase_length=3,
            action_cooldown=0.1
        )
        
        processor.start()
        time.sleep(0.5)
        processor.stop()
        
        print(f"  Detected instructions: {detected_instructions}")
        print(f"  Chitchat filtered: {processor.stats['chitchat_filtered']}")
        
        # Should have filtered chitchat, not triggered callback
        assert len(detected_instructions) == 0, "Chitchat should not trigger callback"
        print("✓ Chitchat filtering tests passed")
        return True
    
    @staticmethod
    def test_pause_resume():
        """Test pause and resume functionality."""
        print("\n--- test_pause_resume ---")
        
        whisper = MockLocalWhisper()
        classifier = MockInstructionClassifier()
        
        whisper.set_mock_transcripts(["test transcript"])
        
        processor = AudioProcessor(
            local_whisper=whisper,
            classifier=classifier,
            transcription_interval=0.1
        )
        
        processor.start()
        assert processor.is_running(), "Should be running"
        
        processor.pause()
        assert not processor.is_running(), "Should be paused"
        
        processor.resume()
        assert processor.is_running(), "Should be running again"
        
        processor.stop()
        
        print("✓ Pause/resume tests passed")
        return True
    
    @staticmethod
    def test_action_cooldown():
        """Test action cooldown prevents rapid-fire triggers."""
        print("\n--- test_action_cooldown ---")
        
        detected_times = []
        
        def on_instruction(text):
            detected_times.append(time.time())
        
        whisper = MockLocalWhisper()
        classifier = MockInstructionClassifier()
        
        # Multiple coding instructions in quick succession
        whisper.set_mock_transcripts([
            "use array",
            "use hashmap",
            "use vector",
            "use list"
        ])
        
        processor = AudioProcessor(
            local_whisper=whisper,
            classifier=classifier,
            on_coding_instruction=on_instruction,
            transcription_interval=0.1,
            min_phrase_length=2,
            action_cooldown=0.5  # 500ms cooldown
        )
        
        processor.start()
        time.sleep(0.8)
        processor.stop()
        
        print(f"  Triggers: {len(detected_times)}")
        
        # With cooldown, should not trigger for every transcript
        if len(detected_times) >= 2:
            gap = detected_times[1] - detected_times[0]
            print(f"  Gap between triggers: {gap:.2f}s")
            assert gap >= 0.4, f"Cooldown not respected: {gap}s"
        
        print("✓ Action cooldown tests passed")
        return True


def run_phase4_tests():
    """Run all Phase 4 tests."""
    print("\n" + "="*60)
    print("PHASE 4: Audio Processor Tests")
    print("="*60)
    
    tests = TestAudioProcessor()
    
    results = []
    results.append(("Coding Instruction Detection", tests.test_coding_instruction_detection()))
    results.append(("Chitchat Filtering", tests.test_chitchat_filtering()))
    results.append(("Pause/Resume", tests.test_pause_resume()))
    results.append(("Action Cooldown", tests.test_action_cooldown()))
    
    print("\n" + "="*60)
    print("PHASE 4 RESULTS")
    print("="*60)
    
    all_passed = True
    for name, passed in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"  {status}: {name}")
        if not passed:
            all_passed = False
    
    if all_passed:
        print("\n✓ All Phase 4 tests passed! Ready to proceed to Phase 5: Main.py Integration")
    
    return all_passed


if __name__ == "__main__":
    success = run_phase4_tests()
    sys.exit(0 if success else 1)
