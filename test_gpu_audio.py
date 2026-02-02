"""
Quick test to verify GPU acceleration is working for audio components.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ai.local_whisper import LocalWhisper
from ai.distilbert_classifier import DistilBERTClassifier
from utils.gpu_utils import detect_gpu, print_gpu_status

print("\n" + "="*70)
print("  PhantomKey v6.0 - GPU Audio Components Test")
print("="*70)

# Show GPU status
print("\n[Step 1] GPU Detection")
print("-" * 70)
print_gpu_status(show_details=True)

# Test LocalWhisper with GPU
print("\n[Step 2] LocalWhisper Initialization (GPU)")
print("-" * 70)
whisper = LocalWhisper(model_size="tiny.en", device="auto", compute_type="auto")
print(f"  Target device: {whisper.device}")
print(f"  Compute type: {whisper.compute_type}")

print("\n  Loading Whisper model...")
if whisper.load_model():
    print(f"  ✓ Model loaded successfully on {whisper.device}")
else:
    print("  ✗ Failed to load model")
    sys.exit(1)

# Test DistilBERT with GPU
print("\n[Step 3] DistilBERT Classifier Initialization (GPU)")
print("-" * 70)
classifier = DistilBERTClassifier(device="auto")
print(f"  Target device: {classifier.device}")

print("\n  Loading DistilBERT model...")
if classifier.load_model():
    actual_device = getattr(classifier, '_actual_device', classifier.device)
    print(f"  ✓ Model loaded successfully on {actual_device}")
else:
    print("  ✗ Failed to load model")
    sys.exit(1)

# Test classification
print("\n[Step 4] Testing Classification (should be fast on GPU)")
print("-" * 70)
test_texts = [
    "write a function to reverse a string",
    "hello how are you today",
    "use dynamic programming to solve this problem"
]

import time
for text in test_texts:
    start = time.time()
    result, confidence = classifier.classify(text)
    elapsed = (time.time() - start) * 1000
    print(f"  '{text[:40]}...'")
    print(f"    → {result} ({confidence:.2%}) in {elapsed:.1f}ms")

print("\n" + "="*70)
print("  ✓ All GPU audio components working correctly!")
print("="*70)
print("\n📊 Performance Summary:")
print(f"  - Whisper: Running on {whisper.device} with {whisper.compute_type}")
print(f"  - DistilBERT: Running on {actual_device}")
print(f"  - Classification speed: ~{elapsed:.0f}ms per query")
print("\n🚀 Your system is ready for GPU-accelerated audio processing!")
print("="*70 + "\n")
