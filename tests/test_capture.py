# ============================================================
# PhantomKey v6.0 - Phase 3: Stealth Capture Tests
# ============================================================
# Tests for ScreenCapture, EvidenceStack, and StealthPerception
# ============================================================

import sys
import os
import unittest
import base64
import threading
import time

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.stealth_capture import ScreenCapture, EvidenceStack, StealthPerception


# ============================================================
# ScreenCapture Tests
# ============================================================

class TestScreenCapture(unittest.TestCase):
    """Unit tests for ScreenCapture class."""

    def setUp(self):
        self.capture = ScreenCapture()

    def test_capture_full_returns_bytes(self):
        """capture_full() should return PNG bytes."""
        result = self.capture.capture_full()
        self.assertIsInstance(result, bytes)
        # PNG files start with specific magic bytes
        self.assertTrue(result.startswith(b'\x89PNG'), "Should be valid PNG data")

    def test_capture_full_has_content(self):
        """capture_full() should return non-empty data."""
        result = self.capture.capture_full()
        self.assertGreater(len(result), 1000, "Screenshot should have substantial data")

    def test_capture_region_returns_bytes(self):
        """capture_region() should return PNG bytes."""
        result = self.capture.capture_region(0, 0, 100, 100)
        self.assertIsInstance(result, bytes)
        self.assertTrue(result.startswith(b'\x89PNG'), "Should be valid PNG data")

    def test_capture_region_smaller_than_full(self):
        """capture_region() of small area should be smaller than full capture."""
        region = self.capture.capture_region(0, 0, 100, 100)
        full = self.capture.capture_full()
        self.assertLess(len(region), len(full), "Region should be smaller than full")

    def test_capture_to_base64_returns_string(self):
        """capture_to_base64() should return a string."""
        result = self.capture.capture_to_base64()
        self.assertIsInstance(result, str)

    def test_capture_to_base64_is_valid(self):
        """capture_to_base64() should return valid base64 that decodes to PNG."""
        b64_string = self.capture.capture_to_base64()
        
        # Should decode without error
        decoded = base64.b64decode(b64_string)
        
        # Decoded should be PNG
        self.assertTrue(decoded.startswith(b'\x89PNG'), "Decoded should be PNG")

    def test_capture_region_to_base64(self):
        """capture_region_to_base64() should work correctly."""
        b64_string = self.capture.capture_region_to_base64(0, 0, 200, 200)
        
        self.assertIsInstance(b64_string, str)
        decoded = base64.b64decode(b64_string)
        self.assertTrue(decoded.startswith(b'\x89PNG'))


# ============================================================
# EvidenceStack Tests
# ============================================================

class TestEvidenceStack(unittest.TestCase):
    """Unit tests for EvidenceStack class."""

    def setUp(self):
        self.stack = EvidenceStack(max_size=5)

    def test_initial_state_empty(self):
        """New stack should be empty."""
        self.assertTrue(self.stack.is_empty())
        self.assertEqual(self.stack.size(), 0)

    def test_push_adds_item(self):
        """push() should add item to stack."""
        self.stack.push("image1")
        self.assertFalse(self.stack.is_empty())
        self.assertEqual(self.stack.size(), 1)

    def test_push_multiple_items(self):
        """push() should handle multiple items."""
        self.stack.push("image1")
        self.stack.push("image2")
        self.stack.push("image3")
        self.assertEqual(self.stack.size(), 3)

    def test_fifo_order(self):
        """Stack should maintain FIFO order."""
        self.stack.push("first")
        self.stack.push("second")
        self.stack.push("third")
        
        result = self.stack.flush()
        self.assertEqual(result, ["first", "second", "third"])

    def test_max_size_enforced(self):
        """Stack should not exceed max_size."""
        for i in range(10):
            self.stack.push(f"image{i}")
        
        self.assertEqual(self.stack.size(), 5)  # max_size is 5

    def test_fifo_eviction(self):
        """Oldest items should be evicted when max_size exceeded."""
        for i in range(10):
            self.stack.push(f"image{i}")
        
        # Should have last 5 items (FIFO eviction of oldest)
        result = self.stack.flush()
        self.assertEqual(result, ["image5", "image6", "image7", "image8", "image9"])

    def test_flush_clears_stack(self):
        """flush() should return items and clear stack."""
        self.stack.push("image1")
        self.stack.push("image2")
        
        result = self.stack.flush()
        self.assertEqual(len(result), 2)
        self.assertTrue(self.stack.is_empty())

    def test_peek_does_not_clear(self):
        """peek() should return items without clearing."""
        self.stack.push("image1")
        self.stack.push("image2")
        
        result1 = self.stack.peek()
        result2 = self.stack.peek()
        
        self.assertEqual(result1, result2)
        self.assertEqual(self.stack.size(), 2)

    def test_clear(self):
        """clear() should empty the stack."""
        self.stack.push("image1")
        self.stack.push("image2")
        
        self.stack.clear()
        self.assertTrue(self.stack.is_empty())

    def test_thread_safety(self):
        """Stack should be thread-safe for concurrent access."""
        results = []
        errors = []
        
        def pusher():
            try:
                for i in range(100):
                    self.stack.push(f"thread_item_{i}")
                    time.sleep(0.001)
            except Exception as e:
                errors.append(e)
        
        def reader():
            try:
                for _ in range(100):
                    self.stack.size()
                    self.stack.is_empty()
                    self.stack.peek()
                    time.sleep(0.001)
            except Exception as e:
                errors.append(e)
        
        threads = [
            threading.Thread(target=pusher),
            threading.Thread(target=reader),
            threading.Thread(target=reader)
        ]
        
        for t in threads:
            t.start()
        
        for t in threads:
            t.join()
        
        self.assertEqual(len(errors), 0, f"Thread safety errors: {errors}")


# ============================================================
# StealthPerception Tests
# ============================================================

class TestStealthPerception(unittest.TestCase):
    """Unit tests for StealthPerception controller."""

    def setUp(self):
        self.perception = StealthPerception(max_evidence=5)

    def test_initial_state(self):
        """New controller should have empty evidence."""
        self.assertFalse(self.perception.has_evidence())
        self.assertEqual(self.perception.get_evidence_count(), 0)

    def test_add_evidence_captures(self):
        """add_evidence() should capture and store screenshot."""
        self.perception.add_evidence()
        
        self.assertTrue(self.perception.has_evidence())
        self.assertEqual(self.perception.get_evidence_count(), 1)

    def test_add_evidence_multiple(self):
        """add_evidence() should accumulate screenshots."""
        self.perception.add_evidence()
        self.perception.add_evidence()
        self.perception.add_evidence()
        
        self.assertEqual(self.perception.get_evidence_count(), 3)

    def test_deploy_evidence_returns_all(self):
        """deploy_evidence() should return all accumulated images plus deploy capture."""
        self.perception.add_evidence()
        self.perception.add_evidence()
        
        # deploy_evidence auto-captures, so 2 + 1 = 3
        result = self.perception.deploy_evidence()
        
        self.assertEqual(len(result), 3)
        # Should be valid base64 PNG
        for img_b64 in result:
            decoded = base64.b64decode(img_b64)
            self.assertTrue(decoded.startswith(b'\x89PNG'))

    def test_deploy_evidence_clears_stack(self):
        """deploy_evidence() should clear the stack."""
        self.perception.add_evidence()
        self.perception.add_evidence()
        
        result = self.perception.deploy_evidence()
        self.assertEqual(len(result), 3)  # 2 + deploy capture
        
        self.assertFalse(self.perception.has_evidence())
        self.assertEqual(self.perception.get_evidence_count(), 0)

    def test_deploy_evidence_auto_capture_when_empty(self):
        """deploy_evidence() on empty stack should auto-capture."""
        # Stack is empty
        self.assertFalse(self.perception.has_evidence())
        
        result = self.perception.deploy_evidence()
        
        # Should still return one image (auto-captured)
        self.assertEqual(len(result), 1)
        
        # Should be valid base64 PNG
        decoded = base64.b64decode(result[0])
        self.assertTrue(decoded.startswith(b'\x89PNG'))

    def test_clear_evidence(self):
        """clear_evidence() should remove all stored images."""
        self.perception.add_evidence()
        self.perception.add_evidence()
        
        self.perception.clear_evidence()
        
        self.assertFalse(self.perception.has_evidence())


# ============================================================
# Main Test Runner
# ============================================================

if __name__ == '__main__':
    print("=" * 60)
    print("PhantomKey v6.0 - Phase 3: Stealth Capture Tests")
    print("=" * 60)
    print()
    
    # Run unit tests
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Add test classes
    suite.addTests(loader.loadTestsFromTestCase(TestScreenCapture))
    suite.addTests(loader.loadTestsFromTestCase(TestEvidenceStack))
    suite.addTests(loader.loadTestsFromTestCase(TestStealthPerception))
    
    # Run with verbosity
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    print()
    print("=" * 60)
    if result.wasSuccessful():
        print("✓ All Phase 3 tests passed!")
    else:
        print("✗ Some tests failed")
    print("=" * 60)
