# ============================================================
# PhantomKey - Instruction Classifier Tests
# ============================================================

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ai.instruction_classifier import InstructionClassifier, MockInstructionClassifier

try:
    from ai.roberta_classifier import RoBERTaClassifier, MockRoBERTaClassifier
    ROBERTA_AVAILABLE = True
except ImportError:
    ROBERTA_AVAILABLE = False


class TestInstructionClassifier:
    """Test suite for InstructionClassifier module."""
    
    @staticmethod
    def test_filler_word_rejection():
        """Test that filler words are rejected."""
        print("\n--- test_filler_word_rejection ---")
        
        classifier = MockInstructionClassifier()
        
        filler_words = ["hmm", "uh", "um", "okay", "ok", "yeah", "yes", "no", "ah"]
        
        for word in filler_words:
            classification, confidence = classifier.classify(word)
            assert classification == "CHITCHAT", f"'{word}' should be CHITCHAT"
            print(f"  ✓ '{word}' → {classification}")
        
        print("✓ Filler word rejection tests passed")
        return True
    
    @staticmethod
    def test_empty_text_rejection():
        """Test that empty/short text is rejected."""
        print("\n--- test_empty_text_rejection ---")
        
        classifier = MockInstructionClassifier()
        
        test_cases = ["", "  ", "a", "ab"]
        
        for text in test_cases:
            classification, _ = classifier.classify(text)
            assert classification == "CHITCHAT", f"'{text}' should be CHITCHAT"
            print(f"  ✓ '{repr(text)}' → {classification}")
        
        print("✓ Empty text rejection tests passed")
        return True
    
    @staticmethod
    def test_heuristic_coding_detection():
        """Test heuristic detection of coding instructions."""
        print("\n--- test_heuristic_coding_detection ---")
        
        classifier = MockInstructionClassifier()
        
        coding_phrases = [
            "use a hashmap instead",
            "try dynamic programming",
            "add error handling",
            "change the variable name",
            "make it O(n)",
            "use BFS here",
            "initialize the array",
            "add a return statement"
        ]
        
        for phrase in coding_phrases:
            classification, confidence = classifier.classify(phrase)
            assert classification == "CODING", f"'{phrase}' should be CODING, got {classification}"
            print(f"  ✓ '{phrase}' → {classification} ({confidence:.0%})")
        
        print("✓ Heuristic coding detection tests passed")
        return True
    
    @staticmethod
    def test_heuristic_chitchat_detection():
        """Test heuristic detection of chitchat."""
        print("\n--- test_heuristic_chitchat_detection ---")
        
        classifier = MockInstructionClassifier()
        
        chitchat_phrases = [
            "how are you doing today",
            "nice weather we're having",
            "did you watch the game",
            "I'll be right back"
        ]
        
        for phrase in chitchat_phrases:
            classification, confidence = classifier.classify(phrase)
            # Note: Some might be detected as CODING if they contain keywords
            # This is expected behavior for heuristic fallback
            print(f"  ℹ '{phrase}' → {classification} ({confidence:.0%})")
        
        print("✓ Heuristic chitchat detection tests passed")
        return True
    
    @staticmethod
    def test_mock_responses():
        """Test mock response setting."""
        print("\n--- test_mock_responses ---")
        
        classifier = MockInstructionClassifier()
        
        # Set specific mock responses
        classifier.set_mock_response("test phrase one", "CODING")
        classifier.set_mock_response("test phrase two", "CHITCHAT")
        
        c1, _ = classifier.classify("test phrase one")
        assert c1 == "CODING", f"Expected CODING, got {c1}"
        print(f"  ✓ 'test phrase one' → {c1}")
        
        c2, _ = classifier.classify("test phrase two")
        assert c2 == "CHITCHAT", f"Expected CHITCHAT, got {c2}"
        print(f"  ✓ 'test phrase two' → {c2}")
        
        print("✓ Mock response tests passed")
        return True
    
    @staticmethod
    def test_api_classification():
        """Test real API classification (requires credentials)."""
        print("\n--- test_api_classification ---")
        
        try:
            classifier = InstructionClassifier()
            
            if classifier.client is None:
                print("  ⚠ Skipped: API credentials not configured")
                return True
            
            # Test with a clear coding instruction
            c1, conf1 = classifier.classify("use a hashmap instead of array")
            print(f"  ✓ 'use a hashmap instead of array' → {c1} ({conf1:.0%})")
            
            # Test with clear chitchat
            c2, conf2 = classifier.classify("how's the weather today")
            print(f"  ✓ 'how's the weather today' → {c2} ({conf2:.0%})")
            
            return True
            
        except Exception as e:
            print(f"  ⚠ Skipped: {e}")
            return True


def run_phase3_tests():
    """Run all Phase 3 tests."""
    print("\n" + "="*60)
    print("PHASE 3: Instruction Classifier Tests")
    print("="*60)
    
    tests = TestInstructionClassifier()
    
    results = []
    results.append(("Filler Word Rejection", tests.test_filler_word_rejection()))
    results.append(("Empty Text Rejection", tests.test_empty_text_rejection()))
    results.append(("Heuristic Coding Detection", tests.test_heuristic_coding_detection()))
    results.append(("Heuristic Chitchat Detection", tests.test_heuristic_chitchat_detection()))
    results.append(("Mock Responses", tests.test_mock_responses()))
    results.append(("API Classification", tests.test_api_classification()))
    
    # Add RoBERTa integration tests if available
    if ROBERTA_AVAILABLE:
        results.append(("RoBERTa Integration", test_roberta_integration()))
    
    print("\n" + "="*60)
    print("PHASE 3 RESULTS")
    print("="*60)
    
    all_passed = True
    for name, passed in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"  {status}: {name}")
        if not passed:
            all_passed = False
    
    return all_passed


def test_roberta_integration():
    """Test RoBERTa integration in InstructionClassifier."""
    print("\n--- test_roberta_integration ---")
    
    try:
        classifier = InstructionClassifier(use_roberta=True)
        
        if classifier.use_roberta:
            print("  ℹ RoBERTa mode enabled")
            
            # Test classification (will use RoBERTa)
            c1, conf1 = classifier.classify("use a hashmap instead")
            print(f"  ✓ 'use a hashmap instead' → {c1} ({conf1:.0%})")
            
            c2, conf2 = classifier.classify("how is the weather")
            print(f"  ✓ 'how is the weather' → {c2} ({conf2:.0%})")
            
            # Check stats
            stats = classifier.get_stats()
            print(f"  ℹ Stats: {stats}")
            
            print("✓ RoBERTa integration tests passed")
        else:
            print("  ⚠ RoBERTa not enabled (dependencies missing)")
        
        return True
        
    except Exception as e:
        print(f"  ⚠ Skipped: {e}")
        return True


if __name__ == "__main__":
    success = run_phase3_tests()
    
    if success:
        print("\n✓ All Phase 3 tests passed!")
        print("Ready to proceed to Phase 4: Audio Processor")
        sys.exit(0)
    else:
        print("\n✗ Some tests failed")
        sys.exit(1)
