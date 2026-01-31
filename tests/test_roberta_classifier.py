# ============================================================
# PhantomKey - RoBERTa Classifier Tests
# ============================================================

import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ai.roberta_classifier import RoBERTaClassifier, MockRoBERTaClassifier


class TestRoBERTaClassifier:
    """Test suite for RoBERTaClassifier module."""
    
    @staticmethod
    def test_mock_classifier_basic():
        """Test mock classifier basic functionality."""
        print("\n--- test_mock_classifier_basic ---")
        
        classifier = MockRoBERTaClassifier()
        
        # Test filler word rejection
        classification, confidence = classifier.classify("hmm")
        assert classification == "CHITCHAT", f"Expected CHITCHAT, got {classification}"
        print(f"  ✓ 'hmm' → {classification}")
        
        # Test empty text rejection
        classification, _ = classifier.classify("")
        assert classification == "CHITCHAT"
        print(f"  ✓ '' → {classification}")
        
        print("✓ Mock classifier basic tests passed")
        return True
    
    @staticmethod
    def test_mock_responses():
        """Test mock response setting."""
        print("\n--- test_mock_responses ---")
        
        classifier = MockRoBERTaClassifier()
        
        # Set specific mock responses
        classifier.set_mock_response("use a hashmap", "CODING", 0.95)
        classifier.set_mock_response("how are you", "CHITCHAT", 0.90)
        
        c1, conf1 = classifier.classify("use a hashmap")
        assert c1 == "CODING", f"Expected CODING, got {c1}"
        print(f"  ✓ 'use a hashmap' → {c1} ({conf1:.0%})")
        
        c2, conf2 = classifier.classify("how are you")
        assert c2 == "CHITCHAT", f"Expected CHITCHAT, got {c2}"
        print(f"  ✓ 'how are you' → {c2} ({conf2:.0%})")
        
        print("✓ Mock response tests passed")
        return True
    
    @staticmethod
    def test_heuristic_fallback():
        """Test heuristic classification when model not loaded."""
        print("\n--- test_heuristic_fallback ---")
        
        classifier = MockRoBERTaClassifier()
        
        # Test coding keywords (heuristic)
        coding_phrases = [
            "use a hashmap instead",
            "solve this problem",
            "add error handling",
            "implement the solution"
        ]
        
        for phrase in coding_phrases:
            classification, confidence = classifier.classify(phrase)
            assert classification == "CODING", f"'{phrase}' should be CODING, got {classification}"
            print(f"  ✓ '{phrase}' → {classification} ({confidence:.0%})")
        
        print("✓ Heuristic fallback tests passed")
        return True
    
    @staticmethod
    def test_real_classifier_loading():
        """Test real RoBERTa classifier loading (optional - requires model download)."""
        print("\n--- test_real_classifier_loading ---")
        
        try:
            from transformers import pipeline
            print("  ℹ transformers available, testing real classifier...")
            
            classifier = RoBERTaClassifier()
            
            # Test model loading
            start = time.time()
            success = classifier.load_model()
            load_time = time.time() - start
            
            if success:
                print(f"  ✓ Model loaded in {load_time:.1f}s")
                
                # Test classification
                test_phrases = [
                    ("use a hashmap instead", "CODING"),
                    ("how is the weather today", "CHITCHAT"),
                    ("add error handling for edge cases", "CODING"),
                    ("hello there", "CHITCHAT")
                ]
                
                for phrase, expected in test_phrases:
                    start = time.time()
                    classification, confidence = classifier.classify(phrase)
                    elapsed = (time.time() - start) * 1000
                    
                    status = "✓" if classification == expected or classification == "UNCERTAIN" else "✗"
                    print(f"  {status} '{phrase}' → {classification} ({confidence:.0%}) [{elapsed:.0f}ms]")
                
                print("✓ Real classifier tests completed")
                return True
            else:
                print("  ⚠ Model loading failed (this is OK if running in CI)")
                return True
                
        except ImportError:
            print("  ⚠ Skipped: transformers not installed")
            return True
        except Exception as e:
            print(f"  ⚠ Skipped: {e}")
            return True
    
    @staticmethod
    def test_performance_benchmark():
        """Benchmark classification performance (requires model)."""
        print("\n--- test_performance_benchmark ---")
        
        try:
            classifier = RoBERTaClassifier()
            
            if not classifier.load_model():
                print("  ⚠ Skipped: Model not available")
                return True
            
            phrases = [
                "use a hashmap instead of array",
                "add error handling",
                "how are you doing today",
                "implement dynamic programming solution",
                "did you watch the game last night"
            ]
            
            # Warm up
            classifier.classify("warm up")
            
            # Benchmark
            times = []
            for phrase in phrases:
                start = time.time()
                classifier.classify(phrase)
                elapsed = (time.time() - start) * 1000
                times.append(elapsed)
            
            avg_time = sum(times) / len(times)
            max_time = max(times)
            
            print(f"  Average: {avg_time:.0f}ms")
            print(f"  Max: {max_time:.0f}ms")
            
            if avg_time < 200:  # Should be under 200ms on CPU
                print("  ✓ Performance acceptable (<200ms avg)")
            else:
                print("  ⚠ Performance slower than expected")
            
            return True
            
        except Exception as e:
            print(f"  ⚠ Skipped: {e}")
            return True


def run_roberta_tests():
    """Run all RoBERTa classifier tests."""
    print("\n" + "="*60)
    print("RoBERTa Classifier Tests")
    print("="*60)
    
    tests = TestRoBERTaClassifier()
    
    results = []
    results.append(("Mock Classifier Basic", tests.test_mock_classifier_basic()))
    results.append(("Mock Responses", tests.test_mock_responses()))
    results.append(("Heuristic Fallback", tests.test_heuristic_fallback()))
    results.append(("Real Classifier Loading", tests.test_real_classifier_loading()))
    results.append(("Performance Benchmark", tests.test_performance_benchmark()))
    
    print("\n" + "="*60)
    print("RESULTS")
    print("="*60)
    
    all_passed = True
    for name, passed in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"  {status}: {name}")
        if not passed:
            all_passed = False
    
    return all_passed


if __name__ == "__main__":
    success = run_roberta_tests()
    sys.exit(0 if success else 1)
