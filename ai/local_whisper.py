# ============================================================
# PhantomKey v6.0 - Local Whisper Transcription
# ============================================================
# Local ASR using faster-whisper for sub-second latency.
# Rolling window transcription with partial transcript support.
# Supports CPU (int8) and GPU (float16) acceleration.
# ============================================================

import numpy as np
import threading
from typing import Optional, Tuple
from collections import deque

# Import GPU utilities for device detection
try:
    from utils.gpu_utils import get_device_for_whisper, detect_gpu
    GPU_UTILS_AVAILABLE = True
except ImportError:
    GPU_UTILS_AVAILABLE = False


class LocalWhisper:
    """
    Local Whisper transcription using faster-whisper.
    
    Design:
    - Model: base.en (or small.en for better accuracy)
    - Compute: INT8 on CPU (fast), FLOAT16 on GPU (faster)
    - Rolling buffer: Last 3-5 seconds of audio
    - Transcription: Every 0.5s window arrival
    - GPU: Auto-detected via gpu_utils, graceful fallback to CPU
    """
    
    def __init__(
        self,
        model_size: str = "base.en",
        device: str = "auto",
        compute_type: str = "auto",
        buffer_duration: float = 4.0,
        sample_rate: int = 16000
    ):
        """
        Initialize LocalWhisper.
        
        Args:
            model_size: Whisper model ("tiny.en", "base.en", "small.en")
            device: "auto" (use gpu_utils), "cpu", or "cuda"
            compute_type: "auto" (based on device), "int8" (CPU), "float16" (GPU)
            buffer_duration: Rolling buffer size in seconds
            sample_rate: Audio sample rate
        """
        self.model_size = model_size
        self.buffer_duration = buffer_duration
        self.sample_rate = sample_rate
        
        # Resolve device and compute type
        if device == "auto" or compute_type == "auto":
            if GPU_UTILS_AVAILABLE:
                resolved_device, resolved_compute = get_device_for_whisper()
                self.device = resolved_device if device == "auto" else device
                self.compute_type = resolved_compute if compute_type == "auto" else compute_type
            else:
                # Fallback to CPU if gpu_utils not available
                self.device = "cpu" if device == "auto" else device
                self.compute_type = "int8" if compute_type == "auto" else compute_type
        else:
            self.device = device
            self.compute_type = compute_type
        
        # Validate compute type matches device
        if self.device == "cpu" and self.compute_type == "float16":
            print("[LocalWhisper] Warning: float16 not optimal for CPU, using int8")
            self.compute_type = "int8"
        elif self.device != "cpu" and self.compute_type == "int8":
            # int8 works on GPU but float16 is faster
            print("[LocalWhisper] Note: Using int8 on GPU, float16 would be faster")
        
        self.buffer_samples = int(buffer_duration * sample_rate)
        
        # Rolling audio buffer
        self._audio_buffer: deque = deque(maxlen=self.buffer_samples)
        self._buffer_lock = threading.Lock()
        
        # Model (lazy loaded)
        self.model = None
        self._model_lock = threading.Lock()
        
        # Transcript state for stabilization
        self._last_transcript = ""
        self._stable_text = ""
        self._processed_stable = ""
    
    def load_model(self) -> bool:
        """Load the Whisper model (call once at startup)."""
        with self._model_lock:
            if self.model is not None:
                return True
            
            try:
                from faster_whisper import WhisperModel
                import os
                
                # Disable symlinks warning on Windows (use copy mode instead)
                os.environ['HF_HUB_DISABLE_SYMLINKS_WARNING'] = '1'
                
                device_info = f"{self.device}" + (f" ({self.compute_type})" if self.compute_type else "")
                print(f"[LocalWhisper] Loading model: {self.model_size} on {device_info}...")
                
                # Try to load model with error handling
                try:
                    self.model = WhisperModel(
                        self.model_size,
                        device=self.device,
                        compute_type=self.compute_type
                    )
                except RuntimeError as cuda_err:
                    # CUDA-specific errors - fallback to CPU
                    error_msg = str(cuda_err).lower()
                    if "cuda" in error_msg or "cublas" in error_msg or "cudnn" in error_msg:
                        print(f"[LocalWhisper] GPU error: {cuda_err}")
                        print("[LocalWhisper] Falling back to CPU...")
                        self.device = "cpu"
                        self.compute_type = "int8"
                        self.model = WhisperModel(
                            self.model_size,
                            device="cpu",
                            compute_type="int8"
                        )
                    else:
                        raise
                except (OSError, PermissionError) as pe:
                    # Windows symlink permission issue - try with local_files_only if model exists
                    print(f"[LocalWhisper] Permission error, attempting local cache reload...")
                    try:
                        self.model = WhisperModel(
                            self.model_size,
                            device=self.device,
                            compute_type=self.compute_type,
                            local_files_only=True
                        )
                        print(f"[LocalWhisper] Loaded from local cache successfully")
                    except RuntimeError as cache_cuda_err:
                        # CUDA error even with cache - fallback to CPU
                        error_msg = str(cache_cuda_err).lower()
                        if "cuda" in error_msg or "cublas" in error_msg:
                            print(f"[LocalWhisper] GPU error on cache load, falling back to CPU")
                            self.device = "cpu"
                            self.compute_type = "int8"
                            self.model = WhisperModel(
                                self.model_size,
                                device="cpu",
                                compute_type="int8",
                                local_files_only=True
                            )
                        else:
                            raise
                    except Exception:
                        # If that fails, suggest running as admin or enabling Developer Mode
                        print(f"[LocalWhisper] Failed to load model: {pe}")
                        print("[LocalWhisper] To fix this on Windows:")
                        print("  1. Run PowerShell as Administrator and execute:")
                        print("     python -m pip install --upgrade --force-reinstall faster-whisper")
                        print("  2. OR enable Developer Mode in Windows Settings")
                        print("  3. OR run Python as Administrator")
                        return False
                
                print(f"[LocalWhisper] ✓ Model loaded on {self.device} ({self.compute_type})")
                return True
                
            except ImportError:
                print("[LocalWhisper] faster-whisper not installed!")
                print("[LocalWhisper] Install with: pip install faster-whisper")
                return False
            except Exception as e:
                print(f"[LocalWhisper] Failed to load model: {e}")
                # Last resort fallback to CPU
                if self.device != "cpu":
                    print("[LocalWhisper] Attempting CPU fallback...")
                    try:
                        from faster_whisper import WhisperModel
                        self.device = "cpu"
                        self.compute_type = "int8"
                        self.model = WhisperModel(
                            self.model_size,
                            device="cpu",
                            compute_type="int8"
                        )
                        print(f"[LocalWhisper] ✓ Fallback successful - running on CPU")
                        return True
                    except Exception as fallback_err:
                        print(f"[LocalWhisper] CPU fallback also failed: {fallback_err}")
                return False
    
    def is_model_loaded(self) -> bool:
        """Check if model is loaded."""
        return self.model is not None
    
    def add_audio(self, audio: np.ndarray) -> None:
        """Add audio window to rolling buffer."""
        with self._buffer_lock:
            for sample in audio:
                self._audio_buffer.append(sample)
    
    def get_buffer_duration(self) -> float:
        """Get current buffer duration in seconds."""
        with self._buffer_lock:
            return len(self._audio_buffer) / self.sample_rate
    
    def transcribe(self) -> str:
        """
        Transcribe current rolling buffer.
        
        Returns:
            Transcribed text (may be partial)
        """
        if self.model is None:
            if not self.load_model():
                return ""
        
        with self._buffer_lock:
            if len(self._audio_buffer) < self.sample_rate * 0.5:
                return ""
            audio = np.array(self._audio_buffer, dtype=np.float32)
        
        try:
            segments, info = self.model.transcribe(
                audio,
                beam_size=1,
                best_of=1,
                temperature=0,
                condition_on_previous_text=False,
                vad_filter=False,
                without_timestamps=True
            )
            
            text = " ".join(seg.text.strip() for seg in segments).strip()
            return text
            
        except Exception as e:
            print(f"[LocalWhisper] Transcription error: {e}")
            return ""
    
    def transcribe_and_stabilize(self) -> Tuple[str, str]:
        """
        Transcribe and detect stable portions.
        
        Returns:
            Tuple of (full_transcript, newly_stable_text)
        """
        current = self.transcribe()
        
        if not current:
            return ("", "")
        
        newly_stable = ""
        last = self._last_transcript
        
        # Find common prefix (stable portion)
        if last:
            # Words that appear in both transcripts are stable
            current_words = current.split()
            last_words = last.split()
            
            common_count = 0
            for i, (cw, lw) in enumerate(zip(current_words, last_words)):
                if cw.lower() == lw.lower():
                    common_count = i + 1
                else:
                    break
            
            if common_count > 0:
                stable_candidate = " ".join(current_words[:common_count])
                if stable_candidate and stable_candidate not in self._processed_stable:
                    newly_stable = stable_candidate
                    self._processed_stable = stable_candidate
        
        self._last_transcript = current
        return (current, newly_stable)
    
    def clear_buffer(self) -> None:
        """Clear the audio buffer and transcript state."""
        with self._buffer_lock:
            self._audio_buffer.clear()
        self._last_transcript = ""
        self._stable_text = ""
        self._processed_stable = ""
    
    def get_last_transcript(self) -> str:
        """Get the last full transcript."""
        return self._last_transcript


class MockLocalWhisper(LocalWhisper):
    """Mock LocalWhisper for testing without model loading."""
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._mock_transcripts = []
        self._transcript_index = 0
    
    def load_model(self) -> bool:
        """Mock model loading - always succeeds."""
        print("[MockLocalWhisper] Using mock model")
        self.model = "mock"
        return True
    
    def set_mock_transcripts(self, transcripts: list):
        """Set transcripts to return."""
        self._mock_transcripts = transcripts
        self._transcript_index = 0
    
    def transcribe(self) -> str:
        """Return mock transcript."""
        if not self._mock_transcripts:
            return ""
        
        if self._transcript_index >= len(self._mock_transcripts):
            return self._mock_transcripts[-1]
        
        result = self._mock_transcripts[self._transcript_index]
        self._transcript_index += 1
        return result
