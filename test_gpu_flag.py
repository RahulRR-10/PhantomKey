import sys
import os

# Simulate --gpu flag
sys.argv = ['test', '--gpu']

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import main to trigger the early GPU flag parsing
import main

# Check what device is set
from config import PHANTOMKEY_DEVICE
print(f"PHANTOMKEY_DEVICE = {PHANTOMKEY_DEVICE}")

# Check GPU detection
try:
    from utils.gpu_utils import detect_gpu, get_device_for_whisper, get_device_for_classifier
    
    gpu_info = detect_gpu()
    print(f"\nGPU Available: {gpu_info.available}")
    if gpu_info.available:
        print(f"GPU Name: {gpu_info.device_name}")
    
    whisper_device, whisper_compute = get_device_for_whisper()
    classifier_device = get_device_for_classifier()
    
    print(f"\nWhisper will use: {whisper_device} ({whisper_compute})")
    print(f"Classifier will use: {classifier_device}")
except Exception as e:
    print(f"Error: {e}")
