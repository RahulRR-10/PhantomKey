# ============================================================
# PhantomKey v6.0 - GPU Utilities Test
# ============================================================
# Tests GPU detection and device configuration without
# requiring actual GPU hardware (graceful fallback to CPU).
# ============================================================

import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def test_gpu_detection():
    """Test GPU detection functionality."""
    print("=" * 60)
    print("TEST 1: GPU Detection")
    print("=" * 60)
    
    from utils.gpu_utils import detect_gpu, GPUInfo
    
    gpu_info = detect_gpu()
    
    print(f"  GPU Available: {gpu_info.available}")
    if gpu_info.available:
        print(f"  Device Name: {gpu_info.device_name}")
        print(f"  Device Count: {gpu_info.device_count}")
        print(f"  Memory Total: {gpu_info.memory_total} MB")
        print(f"  Memory Free: {gpu_info.memory_free} MB")
        print(f"  CUDA Version: {gpu_info.cuda_version}")
        print(f"  Compute Capability: {gpu_info.compute_capability}")
    else:
        print("  Running on CPU (no CUDA available)")
    
    print("  ✓ GPU detection test passed\n")
    return True


def test_device_resolution():
    """Test device resolution for different settings."""
    print("=" * 60)
    print("TEST 2: Device Resolution")
    print("=" * 60)
    
    from utils.gpu_utils import resolve_device, detect_gpu
    
    gpu_available = detect_gpu().available
    
    # Test "auto" setting
    auto_device = resolve_device("auto", "test")
    expected_auto = "cuda" if gpu_available else "cpu"
    print(f"  'auto' -> '{auto_device}' (expected: '{expected_auto}')")
    assert auto_device == expected_auto, f"Expected {expected_auto}, got {auto_device}"
    
    # Test "cpu" setting (should always be CPU)
    cpu_device = resolve_device("cpu", "test")
    print(f"  'cpu' -> '{cpu_device}' (expected: 'cpu')")
    assert cpu_device == "cpu", f"Expected cpu, got {cpu_device}"
    
    # Test "cuda" setting (should be cuda if available, else cpu)
    cuda_device = resolve_device("cuda", "test")
    expected_cuda = "cuda" if gpu_available else "cpu"
    print(f"  'cuda' -> '{cuda_device}' (expected: '{expected_cuda}')")
    assert cuda_device == expected_cuda, f"Expected {expected_cuda}, got {cuda_device}"
    
    # Test "cuda:0" setting
    cuda0_device = resolve_device("cuda:0", "test")
    expected_cuda0 = "cuda:0" if gpu_available else "cpu"
    print(f"  'cuda:0' -> '{cuda0_device}' (expected: '{expected_cuda0}')")
    assert cuda0_device == expected_cuda0, f"Expected {expected_cuda0}, got {cuda0_device}"
    
    # Test empty string (should default to auto)
    empty_device = resolve_device("", "test")
    print(f"  '' (empty) -> '{empty_device}' (expected: '{expected_auto}')")
    assert empty_device == expected_auto, f"Expected {expected_auto}, got {empty_device}"
    
    print("  ✓ Device resolution test passed\n")
    return True


def test_whisper_device_config():
    """Test Whisper device configuration."""
    print("=" * 60)
    print("TEST 3: Whisper Device Configuration")
    print("=" * 60)
    
    from utils.gpu_utils import get_device_for_whisper, detect_gpu
    
    device, compute_type = get_device_for_whisper()
    gpu_available = detect_gpu().available
    
    print(f"  Device: {device}")
    print(f"  Compute Type: {compute_type}")
    
    # Verify compute type matches device
    if device == "cpu":
        assert compute_type == "int8", f"CPU should use int8, got {compute_type}"
        print("  ✓ CPU uses int8 (correct)")
    else:
        assert compute_type == "float16", f"GPU should use float16, got {compute_type}"
        print("  ✓ GPU uses float16 (correct)")
    
    print("  ✓ Whisper config test passed\n")
    return True


def test_classifier_device_config():
    """Test classifier device configuration."""
    print("=" * 60)
    print("TEST 4: Classifier Device Configuration")
    print("=" * 60)
    
    from utils.gpu_utils import get_device_for_classifier, detect_gpu
    
    device = get_device_for_classifier()
    gpu_available = detect_gpu().available
    
    print(f"  Device: {device}")
    
    expected = "cuda" if gpu_available else "cpu"
    # Note: actual device may differ based on env vars, just verify it's valid
    assert device in ["cpu", "cuda", "cuda:0", "cuda:1"], f"Invalid device: {device}"
    
    print("  ✓ Classifier config test passed\n")
    return True


def test_local_whisper_initialization():
    """Test LocalWhisper initialization with auto device."""
    print("=" * 60)
    print("TEST 5: LocalWhisper Initialization (no model load)")
    print("=" * 60)
    
    from ai.local_whisper import LocalWhisper
    from utils.gpu_utils import detect_gpu
    
    gpu_available = detect_gpu().available
    
    # Test auto device
    whisper = LocalWhisper(model_size="tiny.en", device="auto", compute_type="auto")
    print(f"  Device (auto): {whisper.device}")
    print(f"  Compute Type (auto): {whisper.compute_type}")
    
    # Verify device was resolved
    if gpu_available:
        assert whisper.device == "cuda", f"Expected cuda on GPU system, got {whisper.device}"
        assert whisper.compute_type == "float16", f"Expected float16 on GPU, got {whisper.compute_type}"
    else:
        assert whisper.device == "cpu", f"Expected cpu, got {whisper.device}"
        assert whisper.compute_type == "int8", f"Expected int8 on CPU, got {whisper.compute_type}"
    
    # Test forced CPU
    whisper_cpu = LocalWhisper(model_size="tiny.en", device="cpu", compute_type="int8")
    print(f"  Device (forced cpu): {whisper_cpu.device}")
    assert whisper_cpu.device == "cpu", f"Expected cpu, got {whisper_cpu.device}"
    
    print("  ✓ LocalWhisper initialization test passed\n")
    return True


def test_distilbert_initialization():
    """Test DistilBERTClassifier initialization with auto device."""
    print("=" * 60)
    print("TEST 6: DistilBERTClassifier Initialization (no model load)")
    print("=" * 60)
    
    from ai.distilbert_classifier import DistilBERTClassifier
    from utils.gpu_utils import detect_gpu
    
    gpu_available = detect_gpu().available
    
    # Test auto device
    classifier = DistilBERTClassifier(device="auto")
    print(f"  Device (auto): {classifier.device}")
    
    if gpu_available:
        assert classifier.device == "cuda", f"Expected cuda on GPU system, got {classifier.device}"
    else:
        assert classifier.device == "cpu", f"Expected cpu, got {classifier.device}"
    
    # Test forced CPU
    classifier_cpu = DistilBERTClassifier(device="cpu")
    print(f"  Device (forced cpu): {classifier_cpu.device}")
    assert classifier_cpu.device == "cpu", f"Expected cpu, got {classifier_cpu.device}"
    
    print("  ✓ DistilBERTClassifier initialization test passed\n")
    return True


def test_env_override():
    """Test environment variable override."""
    print("=" * 60)
    print("TEST 7: Environment Variable Override")
    print("=" * 60)
    
    import importlib
    
    # Set environment variable to force CPU
    original = os.environ.get('PHANTOMKEY_DEVICE', '')
    os.environ['PHANTOMKEY_DEVICE'] = 'cpu'
    
    # Reload config to pick up new env var
    import config
    importlib.reload(config)
    
    print(f"  PHANTOMKEY_DEVICE env var: 'cpu'")
    print(f"  config.PHANTOMKEY_DEVICE: '{config.PHANTOMKEY_DEVICE}'")
    
    assert config.PHANTOMKEY_DEVICE == 'cpu', f"Expected 'cpu', got '{config.PHANTOMKEY_DEVICE}'"
    
    # Restore original
    if original:
        os.environ['PHANTOMKEY_DEVICE'] = original
    else:
        del os.environ['PHANTOMKEY_DEVICE']
    
    # Reload config again
    importlib.reload(config)
    
    print("  ✓ Environment override test passed\n")
    return True


def test_graceful_fallback():
    """Test that invalid CUDA requests fall back to CPU gracefully."""
    print("=" * 60)
    print("TEST 8: Graceful Fallback")
    print("=" * 60)
    
    from utils.gpu_utils import resolve_device, detect_gpu
    
    # Test requesting a non-existent GPU
    device = resolve_device("cuda:99", "test")
    gpu_available = detect_gpu().available
    
    if gpu_available:
        # If GPU is available, cuda:99 might still return cuda:99 
        # (actual failure happens at model load time)
        print(f"  'cuda:99' -> '{device}' (GPU available, may defer error)")
    else:
        # If no GPU, should fall back to CPU
        print(f"  'cuda:99' -> '{device}' (expected: 'cpu' on non-GPU system)")
        assert device == "cpu", f"Expected cpu fallback, got {device}"
    
    print("  ✓ Graceful fallback test passed\n")
    return True


def run_all_tests():
    """Run all GPU utility tests."""
    print("\n" + "=" * 60)
    print("  PhantomKey v6.0 - GPU Utilities Test Suite")
    print("=" * 60 + "\n")
    
    tests = [
        ("GPU Detection", test_gpu_detection),
        ("Device Resolution", test_device_resolution),
        ("Whisper Device Config", test_whisper_device_config),
        ("Classifier Device Config", test_classifier_device_config),
        ("LocalWhisper Init", test_local_whisper_initialization),
        ("DistilBERT Init", test_distilbert_initialization),
        ("Env Override", test_env_override),
        ("Graceful Fallback", test_graceful_fallback),
    ]
    
    passed = 0
    failed = 0
    
    for name, test_func in tests:
        try:
            if test_func():
                passed += 1
            else:
                failed += 1
                print(f"  ✗ {name} FAILED\n")
        except Exception as e:
            failed += 1
            print(f"  ✗ {name} FAILED with exception: {e}\n")
            import traceback
            traceback.print_exc()
    
    print("=" * 60)
    print(f"  RESULTS: {passed} passed, {failed} failed")
    print("=" * 60)
    
    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
