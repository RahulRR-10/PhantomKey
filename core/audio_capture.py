# ============================================================
# PhantomKey v6.0 - Audio Capture Module
# ============================================================
# Continuous audio capture with LIGHT energy gate.
# NO heavy VAD - just skip obvious silence.
# Semantics (classifier) controls actions, not acoustics.
# ============================================================

import threading
import time
import numpy as np
import warnings
from typing import Optional, Callable

# Suppress ALL warnings before soundcard import (it warns from C threads)
warnings.filterwarnings('ignore')
# Specifically suppress soundcard warnings (they bypass normal filters from C extensions)
warnings.filterwarnings('ignore', category=RuntimeWarning, module='soundcard')
warnings.filterwarnings('ignore', message='data discontinuity')

# Also suppress at import time
import sys
import os
# Redirect stderr temporarily during soundcard import to suppress C-level warnings
_original_stderr = sys.stderr
try:
    sys.stderr = open(os.devnull, 'w')
    import soundcard as sc
finally:
    sys.stderr.close() if sys.stderr != _original_stderr else None
    sys.stderr = _original_stderr


class AudioCapture:
    """
    Continuous audio capture with light energy-based silence gate.
    
    Design Philosophy:
    - NO VAD chunking decisions
    - NO speech boundary detection
    - Just continuous capture with silence skipping
    - Let the classifier decide when to act (semantic control)
    
    Audio Settings:
    - Sample Rate: 16kHz (Whisper optimal)
    - Format: float32 mono
    - Window Size: 0.5 seconds (configurable)
    - Energy Threshold: Light gate to skip obvious silence only
    """
    
    def __init__(
        self,
        sample_rate: int = 16000,
        window_duration: float = 0.5,
        energy_threshold: float = 0.01,
        on_audio_window: Optional[Callable[[np.ndarray], None]] = None
    ):
        """
        Initialize AudioCapture.
        
        Args:
            sample_rate: Audio sample rate in Hz (16000 for Whisper)
            window_duration: Window size in seconds (0.5 recommended)
            energy_threshold: RMS threshold for silence gate (0.01 = very light)
            on_audio_window: Callback for each audio window (numpy float32 array)
        """
        self.sample_rate = sample_rate
        self.window_duration = window_duration
        self.energy_threshold = energy_threshold
        self.on_audio_window = on_audio_window
        
        self.window_samples = int(sample_rate * window_duration)
        
        self._running = False
        self._paused = False
        self._thread: Optional[threading.Thread] = None
        
        # Statistics
        self.stats = {
            "windows_captured": 0,
            "windows_skipped_silence": 0
        }
    
    def start(self) -> bool:
        """Start audio capture in background thread."""
        if self._running:
            return False
        
        self._running = True
        self._paused = False
        self._thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._thread.start()
        print("[AudioCapture] Started (continuous, light energy gate)")
        return True
    
    def stop(self) -> None:
        """Stop audio capture."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=2.0)
        
        total = self.stats["windows_captured"] + self.stats["windows_skipped_silence"]
        if total > 0:
            skip_rate = self.stats["windows_skipped_silence"] / total * 100
            print(f"[AudioCapture] Stopped. Silence skip rate: {skip_rate:.1f}%")
    
    def pause(self) -> None:
        """Pause capture (during AI processing)."""
        self._paused = True
    
    def resume(self) -> None:
        """Resume capture."""
        self._paused = False
    
    def is_running(self) -> bool:
        """Check if capture is running."""
        return self._running and not self._paused
    
    def get_stats(self) -> dict:
        """Get capture statistics."""
        return dict(self.stats)
    
    @staticmethod
    def calculate_rms(audio: np.ndarray) -> float:
        """Calculate Root Mean Square energy of audio."""
        return float(np.sqrt(np.mean(audio ** 2)))
    
    def _capture_loop(self) -> None:
        """
        Main capture loop - continuous windows, light energy gate.
        
        NO VAD decisions here. Just:
        1. Capture window
        2. Check if silence (RMS < threshold)
        3. If not silence, send to callback
        """
        # Additional warning suppression in capture thread
        warnings.filterwarnings('ignore')
        
        try:
            mic = sc.default_microphone()
            print(f"[AudioCapture] Using: {mic.name}")
            
            with mic.recorder(samplerate=self.sample_rate, channels=1) as recorder:
                while self._running:
                    if self._paused:
                        time.sleep(0.05)
                        continue
                    
                    # Capture one window
                    audio = recorder.record(numframes=self.window_samples)
                    
                    # Convert to numpy array safely (handle both old and new numpy)
                    if isinstance(audio, np.ndarray):
                        audio = audio.flatten().astype(np.float32)
                    else:
                        # Handle memoryview or buffer objects
                        audio = np.frombuffer(audio, dtype=np.float32).flatten()
                    
                    # Light energy gate - skip obvious silence only
                    rms = self.calculate_rms(audio)
                    
                    # Periodic feedback for debugging
                    if self.stats["windows_captured"] == 0 and (self.stats["windows_captured"] + self.stats["windows_skipped_silence"]) % 20 == 0:
                        total = self.stats["windows_captured"] + self.stats["windows_skipped_silence"]
                        print(f"[AudioCapture] Status: {total} windows processed, {self.stats['windows_captured']} non-silent")
                    
                    if rms < self.energy_threshold:
                        self.stats["windows_skipped_silence"] += 1
                        continue
                    
                    self.stats["windows_captured"] += 1
                    
                    # Send to processor (no chunking decision)
                    if self.on_audio_window:
                        self.on_audio_window(audio)
                        
        except ImportError as e:
            print(f"[AudioCapture] Missing dependency: {e}")
            print("[AudioCapture] Install with: pip install soundcard numpy")
            self._running = False
        except Exception as e:
            print(f"[AudioCapture] Error: {e}")
            self._running = False


class LoopbackAudioCapture(AudioCapture):
    """
    Captures system audio (what you hear) instead of microphone.
    For capturing interviewer's voice during calls.
    """
    
    def _capture_loop(self) -> None:
        """Capture from system loopback."""
        try:
            import soundcard as sc
            
            speaker = sc.default_speaker()
            mic = sc.get_microphone(id=str(speaker.name), include_loopback=True)
            
            if mic is None:
                print("[LoopbackCapture] Loopback unavailable, using microphone")
                mic = sc.default_microphone()
            else:
                print(f"[LoopbackCapture] Using loopback: {speaker.name}")
            
            with mic.recorder(samplerate=self.sample_rate, channels=1) as recorder:
                while self._running:
                    if self._paused:
                        time.sleep(0.05)
                        continue
                    
                    audio = recorder.record(numframes=self.window_samples)
                    
                    # Convert to numpy array safely (handle both old and new numpy)
                    if isinstance(audio, np.ndarray):
                        audio = audio.flatten().astype(np.float32)
                    else:
                        # Handle memoryview or buffer objects
                        audio = np.frombuffer(audio, dtype=np.float32).flatten()
                    
                    rms = self.calculate_rms(audio)
                    if rms < self.energy_threshold:
                        self.stats["windows_skipped_silence"] += 1
                        continue
                    
                    self.stats["windows_captured"] += 1
                    
                    if self.on_audio_window:
                        self.on_audio_window(audio)
                        
        except Exception as e:
            print(f"[LoopbackCapture] Error: {e}")
            self._running = False


class MockAudioCapture(AudioCapture):
    """
    Mock audio capture for testing without hardware.
    Generates synthetic audio windows.
    """
    
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._test_audio_queue = []
    
    def inject_test_audio(self, audio: np.ndarray) -> None:
        """Inject test audio for processing."""
        self._test_audio_queue.append(audio)
    
    def _capture_loop(self) -> None:
        """Generate test audio instead of capturing."""
        while self._running:
            if self._paused:
                time.sleep(0.05)
                continue
            
            if self._test_audio_queue:
                audio = self._test_audio_queue.pop(0)
            else:
                # Generate silence by default
                audio = np.zeros(self.window_samples, dtype=np.float32)
            
            rms = self.calculate_rms(audio)
            
            if rms < self.energy_threshold:
                self.stats["windows_skipped_silence"] += 1
            else:
                self.stats["windows_captured"] += 1
                if self.on_audio_window:
                    self.on_audio_window(audio)
            
            time.sleep(self.window_duration)
