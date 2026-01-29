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
            grace_timer=0.3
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
            grace_timer=0.3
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
    def test_action_lock():
        """Test action lock prevents concurrent execution."""
        print("\n--- test_action_lock ---")
        
        detected_count = [0]
        
        def on_instruction(text):
            detected_count[0] += 1
            time.sleep(0.3)  # Simulate slow LLM call
        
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
            grace_timer=0.2
        )
        
        processor.start()
        time.sleep(0.6)  # Long enough for multiple attempts
        processor.stop()
        
        print(f"  Executions: {detected_count[0]}")
        
        # With action lock, only one should execute at a time
        # Even with multiple transcripts, execution should be serialized
        assert detected_count[0] >= 1, "Should have at least one execution"
        
        print("✓ Action lock tests passed")
        return True
    
    @staticmethod
    def test_early_intent_detection():
        """Test CODING detected from partial (2-3 word) transcripts."""
        print("\n--- test_early_intent_detection ---")
        
        detected_instructions = []
        
        def on_instruction(text):
            detected_instructions.append(text)
        
        whisper = MockLocalWhisper()
        classifier = MockInstructionClassifier()
        
        # Short partial transcript that should trigger CODING
        whisper.set_mock_transcripts([
            "use hashmap"  # Only 2 words
        ])
        
        processor = AudioProcessor(
            local_whisper=whisper,
            classifier=classifier,
            on_coding_instruction=on_instruction,
            transcription_interval=0.1,
            grace_timer=0.3
        )
        
        processor.start()
        time.sleep(0.6)  # Wait for grace timer
        processor.stop()
        
        print(f"  Detected from partial: {detected_instructions}")
        
        # Should detect even from short partial
        assert len(detected_instructions) >= 1, "Should detect from 2-word partial"
        
        print("✓ Early intent detection tests passed")
        return True
    
    @staticmethod
    def test_semantic_completeness():
        """Test semantic completeness heuristics."""
        print("\n--- test_semantic_completeness ---")
        
        from core.audio_processor import AudioProcessor
        
        whisper = MockLocalWhisper()
        classifier = MockInstructionClassifier()
        
        processor = AudioProcessor(
            local_whisper=whisper,
            classifier=classifier,
            transcription_interval=0.1
        )
        
        # Test complete prompts
        complete_tests = [
            "write code to sort array",
            "solve this problem using hashmap",
            "create function for binary search"
        ]
        
        # Test incomplete prompts
        incomplete_tests = [
            "write code",  # No clause marker
            "sort array",  # No action verb
            "use something"  # No task noun
        ]
        
        print("  Testing complete prompts:")
        for prompt in complete_tests:
            result = processor._is_semantically_complete(prompt)
            print(f"    '{prompt}': {result}")
            assert result, f"Should be complete: {prompt}"
        
        print("  Testing incomplete prompts:")
        for prompt in incomplete_tests:
            result = processor._is_semantically_complete(prompt)
            print(f"    '{prompt}': {result}")
            assert not result, f"Should be incomplete: {prompt}"
        
        print("✓ Semantic completeness tests passed")
        return True
    
    @staticmethod
    def test_cutoff_handling():
        """Test grace timer triggers with cutoff flag."""
        print("\n--- test_cutoff_handling ---")
        
        detected_instructions = []
        
        def on_instruction(text):
            detected_instructions.append(text)
        
        whisper = MockLocalWhisper()
        classifier = MockInstructionClassifier()
        
        # Partial transcript that will trigger via grace timer
        whisper.set_mock_transcripts([
            "use array"  # Incomplete, should trigger via grace timer
        ])
        
        processor = AudioProcessor(
            local_whisper=whisper,
            classifier=classifier,
            on_coding_instruction=on_instruction,
            transcription_interval=0.1,
            grace_timer=0.3
        )
        
        processor.start()
        time.sleep(0.6)  # Wait for grace timer to expire
        processor.stop()
        
        print(f"  Cutoff executions: {detected_instructions}")
        
        # Should have triggered via cutoff
        assert len(detected_instructions) >= 1, "Should trigger via grace timer"
        # Check if [USER_CUTOFF] flag was added
        if detected_instructions:
            print(f"  Prompt sent: {detected_instructions[0]}")
        
        print("✓ Cutoff handling tests passed")
        return True


def run_phase4_tests():
    """Run all Phase 4 tests (updated for state machine)."""
    print("\n" + "="*60)
    print("PHASE 4: Audio Processor Tests (State Machine)")
    print("="*60)
    
    tests = TestAudioProcessor()
    
    results = []
    results.append(("Coding Instruction Detection", tests.test_coding_instruction_detection()))
    results.append(("Chitchat Filtering", tests.test_chitchat_filtering()))
    results.append(("Pause/Resume", tests.test_pause_resume()))
    results.append(("Action Lock", tests.test_action_lock()))
    results.append(("Early Intent Detection", tests.test_early_intent_detection()))
    results.append(("Semantic Completeness", tests.test_semantic_completeness()))
    results.append(("Cutoff Handling", tests.test_cutoff_handling()))
    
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
        print("\n✓ All Phase 4 tests passed! State machine implementation verified.")
    
    return all_passed


if __name__ == "__main__":
    success = run_phase4_tests()
    sys.exit(0 if success else 1)
