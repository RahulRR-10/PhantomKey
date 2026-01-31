# ============================================================
# PhantomKey v6.0 - GPU Utilities Module
# ============================================================
# Centralized GPU detection and device management.
# Provides graceful fallback to CPU when GPU is unavailable.
# ============================================================

import os
from typing import Tuple, Optional
from functools import lru_cache


class GPUInfo:
    """Container for GPU information."""
    def __init__(
        self,
        available: bool = False,
        device_name: str = "N/A",
        device_count: int = 0,
        memory_total: int = 0,
        memory_free: int = 0,
        cuda_version: str = "N/A",
        compute_capability: str = "N/A"
    ):
        self.available = available
        self.device_name = device_name
        self.device_count = device_count
        self.memory_total = memory_total  # In MB
        self.memory_free = memory_free    # In MB
        self.cuda_version = cuda_version
        self.compute_capability = compute_capability
    
    def __str__(self) -> str:
        if not self.available:
            return "GPU: Not available (using CPU)"
        return (
            f"GPU: {self.device_name} "
            f"({self.memory_free}MB/{self.memory_total}MB free) "
            f"CUDA {self.cuda_version}"
        )


@lru_cache(maxsize=1)
def detect_gpu() -> GPUInfo:
    """
    Detect GPU availability and capabilities.
    
    Returns:
        GPUInfo object with GPU details
    """
    try:
        import torch
        
        if not torch.cuda.is_available():
            return GPUInfo(available=False)
        
        device_count = torch.cuda.device_count()
        if device_count == 0:
            return GPUInfo(available=False)
        
        # Get info from first GPU (default device)
        device_name = torch.cuda.get_device_name(0)
        memory_total = torch.cuda.get_device_properties(0).total_memory // (1024 * 1024)
        
        # Get free memory (requires setting device first)
        try:
            memory_free = (torch.cuda.get_device_properties(0).total_memory - 
                          torch.cuda.memory_allocated(0)) // (1024 * 1024)
        except:
            memory_free = memory_total  # Assume full if can't query
        
        # CUDA version
        cuda_version = torch.version.cuda or "Unknown"
        
        # Compute capability
        major, minor = torch.cuda.get_device_capability(0)
        compute_capability = f"{major}.{minor}"
        
        return GPUInfo(
            available=True,
            device_name=device_name,
            device_count=device_count,
            memory_total=memory_total,
            memory_free=memory_free,
            cuda_version=cuda_version,
            compute_capability=compute_capability
        )
        
    except ImportError:
        # PyTorch not installed
        return GPUInfo(available=False)
    except Exception as e:
        print(f"[GPU] Detection error: {e}")
        return GPUInfo(available=False)


def resolve_device(device_setting: str, component: str = "general") -> str:
    """
    Resolve device setting to actual device string.
    
    Args:
        device_setting: "auto", "cpu", "cuda", "cuda:0", etc.
        component: Component name for logging (e.g., "whisper", "classifier")
    
    Returns:
        Resolved device string ("cpu" or "cuda" or "cuda:N")
    """
    device_setting = device_setting.strip().lower() if device_setting else "auto"
    
    # Force CPU
    if device_setting == "cpu":
        return "cpu"
    
    # Force specific CUDA device
    if device_setting.startswith("cuda"):
        gpu_info = detect_gpu()
        if gpu_info.available:
            return device_setting  # Return as-is (cuda, cuda:0, cuda:1)
        else:
            print(f"[GPU] Warning: CUDA requested for {component} but not available, falling back to CPU")
            return "cpu"
    
    # Auto-detect
    if device_setting == "auto":
        gpu_info = detect_gpu()
        if gpu_info.available:
            return "cuda"
        return "cpu"
    
    # Unknown setting, default to CPU
    print(f"[GPU] Unknown device setting '{device_setting}' for {component}, using CPU")
    return "cpu"


def get_device_for_whisper() -> Tuple[str, str]:
    """
    Get optimal device and compute type for Whisper.
    
    Returns:
        Tuple of (device, compute_type)
        - device: "cpu" or "cuda"
        - compute_type: "int8" for CPU, "float16" for GPU
    """
    from config import PHANTOMKEY_DEVICE, PHANTOMKEY_WHISPER_DEVICE
    
    # Use component-specific override if set, otherwise use global
    device_setting = PHANTOMKEY_WHISPER_DEVICE or PHANTOMKEY_DEVICE
    device = resolve_device(device_setting, "whisper")
    
    # Select optimal compute type
    if device == "cpu":
        compute_type = "int8"  # Fastest for CPU
    else:
        compute_type = "float16"  # Fastest for GPU (and lower VRAM)
    
    return device, compute_type


def get_device_for_classifier() -> str:
    """
    Get optimal device for DistilBERT classifier.
    
    Returns:
        Device string: "cpu" or "cuda" or "cuda:N"
    """
    from config import PHANTOMKEY_DEVICE, PHANTOMKEY_CLASSIFIER_DEVICE
    
    # Use component-specific override if set, otherwise use global
    device_setting = PHANTOMKEY_CLASSIFIER_DEVICE or PHANTOMKEY_DEVICE
    return resolve_device(device_setting, "classifier")


def get_torch_device(device_str: str):
    """
    Convert device string to torch.device object.
    
    Args:
        device_str: "cpu", "cuda", "cuda:0", etc.
    
    Returns:
        torch.device object, or None if torch not available
    """
    try:
        import torch
        return torch.device(device_str)
    except ImportError:
        return None
    except Exception as e:
        print(f"[GPU] Error creating torch device: {e}")
        return None


def move_model_to_device(model, device_str: str, component: str = "model"):
    """
    Safely move a PyTorch model to the specified device.
    Handles OOM and other CUDA errors with graceful fallback to CPU.
    
    Args:
        model: PyTorch model to move
        device_str: Target device ("cpu", "cuda", etc.)
        component: Component name for logging
    
    Returns:
        Tuple of (model, actual_device_str)
    """
    if device_str == "cpu":
        return model, "cpu"
    
    try:
        import torch
        device = torch.device(device_str)
        model = model.to(device)
        return model, device_str
        
    except RuntimeError as e:
        error_msg = str(e).lower()
        if "cuda" in error_msg or "out of memory" in error_msg or "device" in error_msg:
            print(f"[GPU] Warning: Failed to move {component} to {device_str}: {e}")
            print(f"[GPU] Falling back to CPU for {component}")
            try:
                model = model.to("cpu")
            except:
                pass  # Already on CPU or failed
            return model, "cpu"
        raise  # Re-raise non-CUDA errors
        
    except Exception as e:
        print(f"[GPU] Unexpected error moving {component} to {device_str}: {e}")
        print(f"[GPU] Falling back to CPU for {component}")
        return model, "cpu"


def print_gpu_status(show_details: bool = True) -> None:
    """
    Print GPU status information.
    
    Args:
        show_details: Whether to show detailed GPU info
    """
    gpu_info = detect_gpu()
    
    if not gpu_info.available:
        print("  ℹ GPU: Not available (using CPU)")
        return
    
    print(f"  ✓ GPU detected: {gpu_info.device_name}")
    if show_details:
        print(f"    Memory: {gpu_info.memory_free}MB / {gpu_info.memory_total}MB available")
        print(f"    CUDA: {gpu_info.cuda_version}")
        print(f"    Compute Capability: {gpu_info.compute_capability}")
        if gpu_info.device_count > 1:
            print(f"    Multi-GPU: {gpu_info.device_count} devices available")


def get_gpu_memory_usage() -> Tuple[int, int]:
    """
    Get current GPU memory usage.
    
    Returns:
        Tuple of (used_mb, total_mb), or (0, 0) if GPU not available
    """
    try:
        import torch
        if not torch.cuda.is_available():
            return (0, 0)
        
        used = torch.cuda.memory_allocated(0) // (1024 * 1024)
        total = torch.cuda.get_device_properties(0).total_memory // (1024 * 1024)
        return (used, total)
    except:
        return (0, 0)


def clear_gpu_cache() -> None:
    """Clear GPU memory cache (useful after model loading)."""
    try:
        import torch
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
    except:
        pass


# ============================================================
# Convenience function for startup logging
# ============================================================

def log_device_config() -> dict:
    """
    Log and return the resolved device configuration.
    
    Returns:
        Dict with resolved device settings
    """
    from config import PHANTOMKEY_DEVICE, PHANTOMKEY_WHISPER_DEVICE, PHANTOMKEY_CLASSIFIER_DEVICE
    
    whisper_device, whisper_compute = get_device_for_whisper()
    classifier_device = get_device_for_classifier()
    
    config = {
        "global_setting": PHANTOMKEY_DEVICE,
        "whisper_device": whisper_device,
        "whisper_compute": whisper_compute,
        "classifier_device": classifier_device,
        "gpu_available": detect_gpu().available
    }
    
    return config
