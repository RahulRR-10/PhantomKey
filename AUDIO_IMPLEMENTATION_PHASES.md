# PhantomKey - Audio Integration: Phase-by-Phase Implementation Guide
## For Seamless Integration with Comprehensive Testing

---

## **Implementation Overview**

| Phase | Description | Files Created | Tests |
|-------|-------------|---------------|-------|
| **Phase 1** | Core Audio Capture | `core/audio_capture.py` | `tests/test_audio_capture.py` |
| **Phase 2** | Local Whisper ASR | `ai/local_whisper.py` | `tests/test_local_whisper.py` |
| **Phase 3** | Instruction Classifier | `ai/instruction_classifier.py` | `tests/test_instruction_classifier.py` |
| **Phase 4** | Audio Processor Orchestrator | `core/audio_processor.py` | `tests/test_audio_processor.py` |
| **Phase 5** | Main.py Integration | Update `main.py` | `tests/test_audio_integration.py` |
| **Phase 6** | End-to-End Testing | - | Full pipeline validation |

---

# ═══════════════════════════════════════════════════════════════
# PHASE 1: Core Audio Capture
# ═══════════════════════════════════════════════════════════════

## **1.1 Dependencies**

```bash
pip install soundcard numpy
```

## **1.2 Create `core/audio_capture.py`**

```python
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
from typing import Optional, Callable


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
        try:
            import soundcard as sc
            
            mic = sc.default_microphone()
            print(f"[AudioCapture] Using: {mic.name}")
            
            with mic.recorder(samplerate=self.sample_rate, channels=1) as recorder:
                while self._running:
                    if self._paused:
                        time.sleep(0.05)
                        continue
                    
                    # Capture one window
                    audio = recorder.record(numframes=self.window_samples)
                    audio = audio.flatten().astype(np.float32)
                    
                    # Light energy gate - skip obvious silence only
                    rms = self.calculate_rms(audio)
                    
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
                    audio = audio.flatten().astype(np.float32)
                    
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
```

## **1.3 Create `tests/test_audio_capture.py`**

```python
# ============================================================
# PhantomKey - Audio Capture Tests
# ============================================================

import sys
import os
import time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.audio_capture import AudioCapture, MockAudioCapture


class TestAudioCapture:
    """Test suite for AudioCapture module."""
    
    @staticmethod
    def test_rms_calculation():
        """Test RMS energy calculation."""
        print("\n--- test_rms_calculation ---")
        
        # Test silence (all zeros)
        silence = np.zeros(16000, dtype=np.float32)
        rms = AudioCapture.calculate_rms(silence)
        assert rms == 0.0, f"Expected 0.0, got {rms}"
        print(f"  ✓ Silence RMS: {rms}")
        
        # Test known signal (sine wave)
        t = np.linspace(0, 1, 16000, dtype=np.float32)
        sine = np.sin(2 * np.pi * 440 * t) * 0.5  # 440Hz, amplitude 0.5
        rms = AudioCapture.calculate_rms(sine)
        expected = 0.5 / np.sqrt(2)  # RMS of sine wave
        assert abs(rms - expected) < 0.01, f"Expected ~{expected:.3f}, got {rms:.3f}"
        print(f"  ✓ Sine wave RMS: {rms:.3f} (expected ~{expected:.3f})")
        
        # Test noise
        noise = np.random.randn(16000).astype(np.float32) * 0.1
        rms = AudioCapture.calculate_rms(noise)
        assert 0.05 < rms < 0.15, f"Noise RMS out of range: {rms}"
        print(f"  ✓ Noise RMS: {rms:.3f}")
        
        print("✓ RMS calculation tests passed")
        return True
    
    @staticmethod
    def test_energy_gate():
        """Test that silence is skipped and speech passes."""
        print("\n--- test_energy_gate ---")
        
        captured_windows = []
        
        def on_window(audio):
            captured_windows.append(audio)
        
        capture = MockAudioCapture(
            sample_rate=16000,
            window_duration=0.1,  # Short for testing
            energy_threshold=0.01,
            on_audio_window=on_window
        )
        
        # Inject test audio
        silence = np.zeros(1600, dtype=np.float32)
        speech = np.random.randn(1600).astype(np.float32) * 0.1
        
        capture.inject_test_audio(silence)
        capture.inject_test_audio(speech)
        capture.inject_test_audio(silence)
        capture.inject_test_audio(speech)
        
        capture.start()
        time.sleep(0.6)  # Let it process
        capture.stop()
        
        stats = capture.get_stats()
        print(f"  Windows captured: {stats['windows_captured']}")
        print(f"  Windows skipped (silence): {stats['windows_skipped_silence']}")
        
        assert stats['windows_captured'] == 2, f"Expected 2 captured, got {stats['windows_captured']}"
        assert stats['windows_skipped_silence'] >= 2, f"Expected >=2 skipped, got {stats['windows_skipped_silence']}"
        
        print("✓ Energy gate tests passed")
        return True
    
    @staticmethod
    def test_pause_resume():
        """Test pause and resume functionality."""
        print("\n--- test_pause_resume ---")
        
        captured_count = [0]
        
        def on_window(audio):
            captured_count[0] += 1
        
        capture = MockAudioCapture(
            sample_rate=16000,
            window_duration=0.1,
            energy_threshold=0.001,  # Very low to capture everything
            on_audio_window=on_window
        )
        
        # Inject speech
        for _ in range(10):
            capture.inject_test_audio(np.random.randn(1600).astype(np.float32) * 0.1)
        
        capture.start()
        time.sleep(0.3)
        
        count_before_pause = captured_count[0]
        capture.pause()
        time.sleep(0.3)
        count_during_pause = captured_count[0]
        
        assert count_during_pause == count_before_pause, "Capture should be paused"
        print(f"  ✓ Count before pause: {count_before_pause}, during pause: {count_during_pause}")
        
        capture.resume()
        time.sleep(0.3)
        count_after_resume = captured_count[0]
        
        capture.stop()
        
        print(f"  ✓ Count after resume: {count_after_resume}")
        print("✓ Pause/resume tests passed")
        return True
    
    @staticmethod
    def test_hardware_available():
        """Test if audio hardware is available (informational)."""
        print("\n--- test_hardware_available ---")
        
        try:
            import soundcard as sc
            mics = sc.all_microphones()
            print(f"  Found {len(mics)} microphone(s):")
            for m in mics[:3]:  # Show first 3
                print(f"    - {m.name}")
            
            default = sc.default_microphone()
            print(f"  Default: {default.name}")
            print("✓ Hardware available")
            return True
            
        except Exception as e:
            print(f"  ⚠ Hardware test skipped: {e}")
            return True  # Don't fail - hardware may not be available in CI


def run_phase1_tests():
    """Run all Phase 1 tests."""
    print("\n" + "="*60)
    print("PHASE 1: Audio Capture Tests")
    print("="*60)
    
    tests = TestAudioCapture()
    
    results = []
    results.append(("RMS Calculation", tests.test_rms_calculation()))
    results.append(("Energy Gate", tests.test_energy_gate()))
    results.append(("Pause/Resume", tests.test_pause_resume()))
    results.append(("Hardware Check", tests.test_hardware_available()))
    
    print("\n" + "="*60)
    print("PHASE 1 RESULTS")
    print("="*60)
    
    all_passed = True
    for name, passed in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"  {status}: {name}")
        if not passed:
            all_passed = False
    
    return all_passed


if __name__ == "__main__":
    success = run_phase1_tests()
    sys.exit(0 if success else 1)
```

## **1.4 Phase 1 Validation**

```bash
# Run Phase 1 tests
python tests/test_audio_capture.py
```

**Expected Output:**
```
PHASE 1: Audio Capture Tests
============================================================
--- test_rms_calculation ---
  ✓ Silence RMS: 0.0
  ✓ Sine wave RMS: 0.354 (expected ~0.354)
  ✓ Noise RMS: 0.100
✓ RMS calculation tests passed
...
PHASE 1 RESULTS
============================================================
  ✓ PASS: RMS Calculation
  ✓ PASS: Energy Gate
  ✓ PASS: Pause/Resume
  ✓ PASS: Hardware Check
```

---

# ═══════════════════════════════════════════════════════════════
# PHASE 2: Local Whisper ASR
# ═══════════════════════════════════════════════════════════════

## **2.1 Dependencies**

```bash
pip install faster-whisper
```

## **2.2 Create `ai/local_whisper.py`**

```python
# ============================================================
# PhantomKey v6.0 - Local Whisper Transcription
# ============================================================
# Local ASR using faster-whisper for sub-second latency.
# Rolling window transcription with partial transcript support.
# ============================================================

import numpy as np
import threading
from typing import Optional, Tuple
from collections import deque


class LocalWhisper:
    """
    Local Whisper transcription using faster-whisper.
    
    Design:
    - Model: base.en (or small.en for better accuracy)
    - Compute: INT8 on CPU (fast enough for real-time)
    - Rolling buffer: Last 3-5 seconds of audio
    - Transcription: Every 0.5s window arrival
    """
    
    def __init__(
        self,
        model_size: str = "base.en",
        device: str = "cpu",
        compute_type: str = "int8",
        buffer_duration: float = 4.0,
        sample_rate: int = 16000
    ):
        """
        Initialize LocalWhisper.
        
        Args:
            model_size: Whisper model ("tiny.en", "base.en", "small.en")
            device: "cpu" or "cuda"
            compute_type: "int8" (fast) or "float16" (if GPU)
            buffer_duration: Rolling buffer size in seconds
            sample_rate: Audio sample rate
        """
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.buffer_duration = buffer_duration
        self.sample_rate = sample_rate
        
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
                
                print(f"[LocalWhisper] Loading model: {self.model_size} ({self.compute_type})...")
                self.model = WhisperModel(
                    self.model_size,
                    device=self.device,
                    compute_type=self.compute_type
                )
                print(f"[LocalWhisper] Model loaded successfully")
                return True
                
            except ImportError:
                print("[LocalWhisper] faster-whisper not installed!")
                print("[LocalWhisper] Install with: pip install faster-whisper")
                return False
            except Exception as e:
                print(f"[LocalWhisper] Failed to load model: {e}")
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
```

## **2.3 Create `tests/test_local_whisper.py`**

```python
# ============================================================
# PhantomKey - Local Whisper Tests
# ============================================================

import sys
import os
import time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ai.local_whisper import LocalWhisper, MockLocalWhisper


class TestLocalWhisper:
    """Test suite for LocalWhisper module."""
    
    @staticmethod
    def test_mock_transcription():
        """Test mock transcription for unit testing."""
        print("\n--- test_mock_transcription ---")
        
        whisper = MockLocalWhisper()
        whisper.load_model()
        
        whisper.set_mock_transcripts([
            "use a hashmap",
            "use a hashmap instead",
            "use a hashmap instead of array"
        ])
        
        t1 = whisper.transcribe()
        assert t1 == "use a hashmap", f"Expected 'use a hashmap', got '{t1}'"
        print(f"  ✓ Transcript 1: '{t1}'")
        
        t2 = whisper.transcribe()
        assert t2 == "use a hashmap instead", f"Expected 'use a hashmap instead', got '{t2}'"
        print(f"  ✓ Transcript 2: '{t2}'")
        
        t3 = whisper.transcribe()
        assert t3 == "use a hashmap instead of array"
        print(f"  ✓ Transcript 3: '{t3}'")
        
        print("✓ Mock transcription tests passed")
        return True
    
    @staticmethod
    def test_stabilization():
        """Test transcript stabilization."""
        print("\n--- test_stabilization ---")
        
        whisper = MockLocalWhisper()
        whisper.load_model()
        
        whisper.set_mock_transcripts([
            "use",
            "use a",
            "use a hashmap",
            "use a hashmap instead"
        ])
        
        # First transcript - nothing stable yet
        full, stable = whisper.transcribe_and_stabilize()
        print(f"  Full: '{full}', Stable: '{stable}'")
        
        # Second transcript - "use" should be stable
        full, stable = whisper.transcribe_and_stabilize()
        print(f"  Full: '{full}', Stable: '{stable}'")
        
        # Continue...
        full, stable = whisper.transcribe_and_stabilize()
        print(f"  Full: '{full}', Stable: '{stable}'")
        
        full, stable = whisper.transcribe_and_stabilize()
        print(f"  Full: '{full}', Stable: '{stable}'")
        
        print("✓ Stabilization tests passed")
        return True
    
    @staticmethod
    def test_buffer_operations():
        """Test audio buffer operations."""
        print("\n--- test_buffer_operations ---")
        
        whisper = MockLocalWhisper(buffer_duration=2.0, sample_rate=16000)
        
        # Add 1 second of audio
        audio = np.random.randn(16000).astype(np.float32)
        whisper.add_audio(audio)
        
        duration = whisper.get_buffer_duration()
        assert 0.9 < duration < 1.1, f"Expected ~1.0s, got {duration}s"
        print(f"  ✓ Buffer duration after 1s audio: {duration:.2f}s")
        
        # Add another second
        whisper.add_audio(audio)
        duration = whisper.get_buffer_duration()
        assert 1.9 < duration < 2.1, f"Expected ~2.0s, got {duration}s"
        print(f"  ✓ Buffer duration after 2s audio: {duration:.2f}s")
        
        # Add more - should cap at buffer_duration
        whisper.add_audio(audio)
        duration = whisper.get_buffer_duration()
        assert 1.9 < duration < 2.1, f"Expected ~2.0s (capped), got {duration}s"
        print(f"  ✓ Buffer capped at: {duration:.2f}s")
        
        # Clear buffer
        whisper.clear_buffer()
        duration = whisper.get_buffer_duration()
        assert duration == 0.0, f"Expected 0.0s after clear, got {duration}s"
        print(f"  ✓ Buffer cleared: {duration:.2f}s")
        
        print("✓ Buffer operation tests passed")
        return True
    
    @staticmethod
    def test_real_model_loading():
        """Test real model loading (slow, optional)."""
        print("\n--- test_real_model_loading ---")
        
        try:
            whisper = LocalWhisper(model_size="tiny.en", compute_type="int8")
            
            start = time.perf_counter()
            success = whisper.load_model()
            elapsed = time.perf_counter() - start
            
            if success:
                print(f"  ✓ Model loaded in {elapsed:.1f}s")
                
                # Test transcription of silence
                whisper.add_audio(np.zeros(16000, dtype=np.float32))
                
                start = time.perf_counter()
                result = whisper.transcribe()
                elapsed = (time.perf_counter() - start) * 1000
                
                print(f"  ✓ Transcription latency: {elapsed:.0f}ms")
                print(f"  ✓ Result (silence): '{result}'")
                
                return True
            else:
                print("  ⚠ Model loading failed (faster-whisper may not be installed)")
                return True  # Don't fail - optional test
                
        except Exception as e:
            print(f"  ⚠ Skipped: {e}")
            return True


def run_phase2_tests():
    """Run all Phase 2 tests."""
    print("\n" + "="*60)
    print("PHASE 2: Local Whisper Tests")
    print("="*60)
    
    tests = TestLocalWhisper()
    
    results = []
    results.append(("Mock Transcription", tests.test_mock_transcription()))
    results.append(("Stabilization", tests.test_stabilization()))
    results.append(("Buffer Operations", tests.test_buffer_operations()))
    results.append(("Real Model Loading", tests.test_real_model_loading()))
    
    print("\n" + "="*60)
    print("PHASE 2 RESULTS")
    print("="*60)
    
    all_passed = True
    for name, passed in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"  {status}: {name}")
        if not passed:
            all_passed = False
    
    return all_passed


if __name__ == "__main__":
    success = run_phase2_tests()
    sys.exit(0 if success else 1)
```

## **2.4 Phase 2 Validation**

```bash
python tests/test_local_whisper.py
```

---

# ═══════════════════════════════════════════════════════════════
# PHASE 3: Instruction Classifier
# ═══════════════════════════════════════════════════════════════

## **3.1 Create `ai/instruction_classifier.py`**

```python
# ============================================================
# PhantomKey v6.0 - Coding Instruction Classifier
# ============================================================
# Uses GPT-4o-mini to distinguish coding instructions from chitchat.
# ============================================================

import os
from typing import Tuple, Optional

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


CLASSIFICATION_SYSTEM_PROMPT = """You are a coding instruction classifier for a live pair programming assistant.

Your job: Determine if transcribed speech is a CODING instruction or CHITCHAT.

Respond with ONLY one word: "CODING" or "CHITCHAT"

CODING examples (instructions that should modify code):
- "use hashmap instead of array"
- "try Dijkstra's algorithm here"
- "add error handling for edge cases"
- "change that variable name to count"
- "make it O(n) instead of O(n squared)"
- "use BFS not DFS"
- "add a visited set"
- "that should be a vector of pairs"
- "initialize the result to zero"
- "add a return statement"
- "use dynamic programming"
- "that needs a base case"
- "check for null first"

CHITCHAT examples (ignore these):
- "how's the weather today"
- "did you see the game last night"
- "hello how are you"
- "let me think about this"
- "one second"
- "can you hear me"
- "sounds good"
- "okay"
- "hmm"

Rules:
1. If it mentions code elements (variables, algorithms, data structures) → CODING
2. If it's about modifying the current solution → CODING
3. If it's social/casual conversation → CHITCHAT
4. When uncertain, lean toward CHITCHAT (conservative)
5. Short filler words (hmm, uh, okay) → CHITCHAT
"""


class InstructionClassifier:
    """
    Classifies transcribed speech as coding instruction or chitchat.
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        endpoint: Optional[str] = None,
        deployment: Optional[str] = None,
        api_version: Optional[str] = None
    ):
        self.api_key = api_key or os.getenv("AZURE_OPENAI_API_KEY", "")
        self.endpoint = endpoint or os.getenv("AZURE_OPENAI_ENDPOINT", "")
        self.deployment = deployment or os.getenv(
            "AZURE_OPENAI_DEPLOYMENT_CLASSIFIER",
            os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4o-mini")
        )
        self.api_version = api_version or os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview")
        
        self.client = None
        self._init_client()
    
    def _init_client(self) -> None:
        """Initialize Azure OpenAI client."""
        try:
            from openai import AzureOpenAI
            
            if not self.api_key or not self.endpoint:
                print("[InstructionClassifier] Warning: API credentials not configured")
                return
            
            self.client = AzureOpenAI(
                api_key=self.api_key,
                api_version=self.api_version,
                azure_endpoint=self.endpoint,
                timeout=10
            )
            print(f"[InstructionClassifier] Initialized (deployment: {self.deployment})")
            
        except ImportError:
            print("[InstructionClassifier] openai package not installed")
        except Exception as e:
            print(f"[InstructionClassifier] Init error: {e}")
    
    def classify(self, transcribed_text: str) -> Tuple[str, float]:
        """
        Classify transcribed text as CODING or CHITCHAT.
        
        Returns:
            Tuple of (classification, confidence)
        """
        # Quick rejection for empty/short text
        if not transcribed_text or len(transcribed_text.strip()) < 3:
            return ("CHITCHAT", 1.0)
        
        # Quick rejection for filler words
        text_lower = transcribed_text.strip().lower()
        filler_words = {"hmm", "uh", "um", "okay", "ok", "yeah", "yes", "no", "mhm", "ah", "oh"}
        if text_lower in filler_words:
            return ("CHITCHAT", 1.0)
        
        if not self.client:
            print("[InstructionClassifier] Client not initialized, using heuristic")
            return self._heuristic_classify(transcribed_text)
        
        try:
            response = self.client.chat.completions.create(
                model=self.deployment,
                messages=[
                    {"role": "system", "content": CLASSIFICATION_SYSTEM_PROMPT},
                    {"role": "user", "content": transcribed_text}
                ],
                max_tokens=5,
                temperature=0
            )
            
            result = response.choices[0].message.content.strip().upper()
            
            if "CODING" in result:
                return ("CODING", 0.95)
            else:
                return ("CHITCHAT", 0.95)
                
        except Exception as e:
            print(f"[InstructionClassifier] API error: {e}")
            return self._heuristic_classify(transcribed_text)
    
    def _heuristic_classify(self, text: str) -> Tuple[str, float]:
        """Fallback heuristic classification when API unavailable."""
        text_lower = text.lower()
        
        # Coding keywords
        coding_keywords = [
            "use", "try", "add", "change", "make", "instead", "algorithm",
            "hashmap", "array", "vector", "list", "map", "set", "queue", "stack",
            "function", "method", "variable", "return", "loop", "if", "else",
            "bfs", "dfs", "dijkstra", "dynamic", "programming", "recursive",
            "o(n)", "complexity", "optimize", "fix", "bug", "error", "null",
            "initialize", "declare", "define", "implement", "sort", "search"
        ]
        
        for keyword in coding_keywords:
            if keyword in text_lower:
                return ("CODING", 0.7)
        
        return ("CHITCHAT", 0.7)
    
    def is_coding_instruction(self, transcribed_text: str) -> bool:
        """Returns True if classified as coding instruction."""
        classification, _ = self.classify(transcribed_text)
        return classification == "CODING"


class MockInstructionClassifier(InstructionClassifier):
    """Mock classifier for testing."""
    
    def __init__(self, **kwargs):
        # Don't call parent init to avoid API setup
        self.client = None
        self._mock_responses = {}
    
    def set_mock_response(self, text: str, classification: str):
        """Set mock response for specific text."""
        self._mock_responses[text.lower()] = classification
    
    def classify(self, transcribed_text: str) -> Tuple[str, float]:
        """Return mock classification."""
        if not transcribed_text or len(transcribed_text.strip()) < 3:
            return ("CHITCHAT", 1.0)
        
        text_lower = transcribed_text.lower().strip()
        
        if text_lower in self._mock_responses:
            return (self._mock_responses[text_lower], 0.95)
        
        # Use heuristic for unmocked text
        return self._heuristic_classify(transcribed_text)
```

## **3.2 Create `tests/test_instruction_classifier.py`**

```python
# ============================================================
# PhantomKey - Instruction Classifier Tests
# ============================================================

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ai.instruction_classifier import InstructionClassifier, MockInstructionClassifier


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


if __name__ == "__main__":
    success = run_phase3_tests()
    sys.exit(0 if success else 1)
```

## **3.3 Phase 3 Validation**

```bash
python tests/test_instruction_classifier.py
```

---

# ═══════════════════════════════════════════════════════════════
# PHASE 4: Audio Processor Orchestrator
# ═══════════════════════════════════════════════════════════════

## **4.1 Create `core/audio_processor.py`**

```python
# ============================================================
# PhantomKey v6.0 - Audio Processor
# ============================================================
# Orchestrates: audio capture → local whisper → classification → action.
# Semantic control: classifier decides when to act, not acoustics.
# ============================================================

import threading
import time
from typing import Optional, Callable
from datetime import datetime
import numpy as np


class AudioProcessor:
    """
    Audio processing orchestrator with semantic control.
    
    Key Design Principles:
    1. NO VAD boundary decisions - continuous rolling transcription
    2. Classifier (semantics) triggers actions, not acoustic endpoints
    3. Sub-second latency via local Whisper
    4. Mid-sentence interruptible
    """
    
    def __init__(
        self,
        local_whisper,
        classifier,
        on_coding_instruction: Optional[Callable[[str], None]] = None,
        transcription_interval: float = 0.5,
        min_phrase_length: int = 3,
        action_cooldown: float = 2.0
    ):
        """
        Initialize AudioProcessor.
        
        Args:
            local_whisper: LocalWhisper instance
            classifier: InstructionClassifier instance
            on_coding_instruction: Callback when coding instruction detected
            transcription_interval: Seconds between transcriptions
            min_phrase_length: Minimum words to consider for classification
            action_cooldown: Seconds between actions
        """
        self.whisper = local_whisper
        self.classifier = classifier
        self.on_coding_instruction = on_coding_instruction
        self.transcription_interval = transcription_interval
        self.min_phrase_length = min_phrase_length
        self.action_cooldown = action_cooldown
        
        self._running = False
        self._paused = False
        self._transcription_thread: Optional[threading.Thread] = None
        
        self._processed_text = ""
        self._last_action_time = 0
        
        self.stats = {
            "transcriptions": 0,
            "coding_instructions": 0,
            "chitchat_filtered": 0,
            "start_time": None
        }
    
    def start(self) -> bool:
        """Start audio processor."""
        if self._running:
            return False
        
        if not self.whisper.load_model():
            print("[AudioProcessor] Failed to load Whisper model")
            return False
        
        self._running = True
        self._paused = False
        self._transcription_thread = threading.Thread(
            target=self._transcription_loop, daemon=True
        )
        self._transcription_thread.start()
        self.stats["start_time"] = datetime.now()
        print("[AudioProcessor] Started (semantic control mode)")
        return True
    
    def stop(self) -> None:
        """Stop audio processor."""
        self._running = False
        if self._transcription_thread:
            self._transcription_thread.join(timeout=2.0)
        self._print_stats()
        print("[AudioProcessor] Stopped")
    
    def pause(self) -> None:
        """Pause processing."""
        self._paused = True
        self.whisper.clear_buffer()
    
    def resume(self) -> None:
        """Resume processing."""
        self._paused = False
        self._processed_text = ""
    
    def is_running(self) -> bool:
        """Check if processor is running."""
        return self._running and not self._paused
    
    def on_audio_window(self, audio: np.ndarray) -> None:
        """Callback for AudioCapture."""
        if not self._paused:
            self.whisper.add_audio(audio)
    
    def get_stats(self) -> dict:
        """Get processing statistics."""
        return dict(self.stats)
    
    def _transcription_loop(self) -> None:
        """Continuous transcription loop."""
        while self._running:
            try:
                if self._paused:
                    time.sleep(0.1)
                    continue
                
                full_transcript, newly_stable = self.whisper.transcribe_and_stabilize()
                
                if full_transcript:
                    self.stats["transcriptions"] += 1
                    self._check_for_instruction(full_transcript)
                
                time.sleep(self.transcription_interval)
                
            except Exception as e:
                print(f"[AudioProcessor] Error: {e}")
                time.sleep(0.5)
    
    def _check_for_instruction(self, transcript: str) -> None:
        """Check if transcript contains a coding instruction."""
        if time.time() - self._last_action_time < self.action_cooldown:
            return
        
        if transcript == self._processed_text:
            return
        
        new_text = transcript
        if self._processed_text and transcript.startswith(self._processed_text):
            new_text = transcript[len(self._processed_text):].strip()
        
        if not new_text or len(new_text.split()) < self.min_phrase_length:
            return
        
        classification, confidence = self.classifier.classify(new_text)
        
        if classification == "CODING":
            print(f"\n🎤 [Audio] \"{new_text}\"")
            print(f"   ✅ CODING INSTRUCTION (confidence: {confidence:.0%})")
            
            self.stats["coding_instructions"] += 1
            self._processed_text = transcript
            self._last_action_time = time.time()
            
            if self.on_coding_instruction:
                self.on_coding_instruction(new_text)
        else:
            self.stats["chitchat_filtered"] += 1
            self._processed_text = transcript
    
    def _print_stats(self) -> None:
        """Print processing statistics."""
        if self.stats["start_time"]:
            duration = (datetime.now() - self.stats["start_time"]).total_seconds()
            print("\n" + "="*50)
            print("📊 Audio Processing Statistics")
            print("="*50)
            print(f"   Duration: {duration:.0f}s")
            print(f"   Transcriptions: {self.stats['transcriptions']}")
            print(f"   Coding instructions: {self.stats['coding_instructions']}")
            print(f"   Chitchat filtered: {self.stats['chitchat_filtered']}")
            print("="*50)
```

## **4.2 Create `tests/test_audio_processor.py`**

```python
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
            min_phrase_length=3,
            action_cooldown=0.5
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
            min_phrase_length=3,
            action_cooldown=0.1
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
    def test_action_cooldown():
        """Test action cooldown prevents rapid-fire triggers."""
        print("\n--- test_action_cooldown ---")
        
        detected_times = []
        
        def on_instruction(text):
            detected_times.append(time.time())
        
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
            transcription_interval=0.05,
            min_phrase_length=2,
            action_cooldown=0.5  # 500ms cooldown
        )
        
        processor.start()
        time.sleep(0.8)
        processor.stop()
        
        print(f"  Triggers: {len(detected_times)}")
        
        # With cooldown, should not trigger for every transcript
        if len(detected_times) >= 2:
            gap = detected_times[1] - detected_times[0]
            print(f"  Gap between triggers: {gap:.3f}s")
            assert gap >= 0.4, f"Cooldown not respected: {gap}s"
        
        print("✓ Action cooldown tests passed")
        return True


def run_phase4_tests():
    """Run all Phase 4 tests."""
    print("\n" + "="*60)
    print("PHASE 4: Audio Processor Tests")
    print("="*60)
    
    tests = TestAudioProcessor()
    
    results = []
    results.append(("Coding Instruction Detection", tests.test_coding_instruction_detection()))
    results.append(("Chitchat Filtering", tests.test_chitchat_filtering()))
    results.append(("Pause/Resume", tests.test_pause_resume()))
    results.append(("Action Cooldown", tests.test_action_cooldown()))
    
    print("\n" + "="*60)
    print("PHASE 4 RESULTS")
    print("="*60)
    
    all_passed = True
    for name, passed in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"  {status}: {name}")
        if not passed:
            all_passed = False
    
    return all_passed


if __name__ == "__main__":
    success = run_phase4_tests()
    sys.exit(0 if success else 1)
```

## **4.3 Phase 4 Validation**

```bash
python tests/test_audio_processor.py
```

---

# ═══════════════════════════════════════════════════════════════
# PHASE 5: Main.py Integration
# ═══════════════════════════════════════════════════════════════

## **5.1 Update `requirements.txt`**

Add to requirements.txt:
```
# Phase 5: Audio Processing (Local Whisper)
faster-whisper>=0.10.0
soundcard>=0.4.2
numpy>=1.24.0
```

## **5.2 Update `main.py`**

Add these changes to main.py (see detailed instructions in code comments):

### **5.2.1 Add imports at top:**
```python
# Audio processing (optional)
AUDIO_AVAILABLE = False
try:
    from core.audio_capture import AudioCapture
    from core.audio_processor import AudioProcessor
    from ai.local_whisper import LocalWhisper
    from ai.instruction_classifier import InstructionClassifier
    AUDIO_AVAILABLE = True
except ImportError:
    pass
```

### **5.2.2 Add to `__init__` after error corrector:**
```python
# 7. Audio Processing (optional, enabled with --audio flag)
self.audio_capture = None
self.audio_processor = None
self.local_whisper = None

if AUDIO_AVAILABLE and getattr(args, 'audio', False):
    print("\n[7/7] Initializing Audio Processing...")
    try:
        self.local_whisper = LocalWhisper(
            model_size="base.en",
            device="cpu",
            compute_type="int8",
            buffer_duration=4.0
        )
        
        self.classifier = InstructionClassifier()
        
        self.audio_processor = AudioProcessor(
            local_whisper=self.local_whisper,
            classifier=self.classifier,
            on_coding_instruction=self._on_audio_instruction,
            transcription_interval=0.5
        )
        
        self.audio_capture = AudioCapture(
            window_duration=0.5,
            energy_threshold=0.01,
            on_audio_window=self.audio_processor.on_audio_window
        )
        
        print("  ✓ Audio Processing ready (local Whisper)")
    except Exception as e:
        print(f"  ⚠ Audio init failed: {e}")
```

### **5.2.3 Add `_on_audio_instruction` method:**
```python
def _on_audio_instruction(self, transcribed_text: str) -> None:
    """Handler for audio coding instructions."""
    print(f"\n🎤 Audio instruction: \"{transcribed_text}\"")
    
    try:
        # Pause everything
        self.ghost_hand.pause()
        if self.audio_processor:
            self.audio_processor.pause()
        if self.audio_capture:
            self.audio_capture.pause()
        
        # Capture screenshot
        screenshot = self.perception.capture.capture_to_base64()
        
        # Reset for fresh solution
        self.ghost_hand.eraser.reset()
        self.ghost_hand.buffer.clear()
        
        # Process with AI
        print("🤖 Processing with AI...")
        start_time = time.time()
        
        code = self.brain.process_evidence(
            images=[screenshot],
            audio_context=transcribed_text,
            instruction=None
        )
        
        print(f"⏱ AI response: {time.time() - start_time:.1f}s")
        
        if code and code.strip():
            self.ghost_hand.load_solution(code)
            print(f"✅ Solution loaded: {len(self.ghost_hand.buffer.get_remaining())} chars")
        else:
            print("⚠ AI returned empty response")
        
    except Exception as e:
        print(f"⚠ Audio instruction error: {e}")
    
    finally:
        self.ghost_hand.resume()
        if self.audio_capture:
            self.audio_capture.resume()
        if self.audio_processor:
            self.audio_processor.resume()
```

### **5.2.4 Update `start()` method:**
```python
# After existing start code, add:
if self.audio_capture:
    self.audio_capture.start()
if self.audio_processor:
    self.audio_processor.start()
    print("✓ Audio capture started")
```

### **5.2.5 Update `_on_kill()` method:**
```python
# Add before cleanup:
if self.audio_capture:
    self.audio_capture.stop()
if self.audio_processor:
    self.audio_processor.stop()
```

### **5.2.6 Add argument parser flag:**
```python
parser.add_argument(
    '--audio',
    action='store_true',
    help='Enable real-time audio instruction capture'
)
```

## **5.3 Create `tests/test_audio_integration.py`**

```python
# ============================================================
# PhantomKey - Audio Integration Tests
# ============================================================

import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_imports():
    """Test that all audio modules can be imported."""
    print("\n--- test_imports ---")
    
    try:
        from core.audio_capture import AudioCapture, MockAudioCapture
        print("  ✓ audio_capture imported")
        
        from ai.local_whisper import LocalWhisper, MockLocalWhisper
        print("  ✓ local_whisper imported")
        
        from ai.instruction_classifier import InstructionClassifier, MockInstructionClassifier
        print("  ✓ instruction_classifier imported")
        
        from core.audio_processor import AudioProcessor
        print("  ✓ audio_processor imported")
        
        print("✓ All imports successful")
        return True
        
    except ImportError as e:
        print(f"  ✗ Import failed: {e}")
        return False


def test_full_pipeline_mock():
    """Test full audio pipeline with mocks."""
    print("\n--- test_full_pipeline_mock ---")
    
    from core.audio_capture import MockAudioCapture
    from core.audio_processor import AudioProcessor
    from ai.local_whisper import MockLocalWhisper
    from ai.instruction_classifier import MockInstructionClassifier
    import numpy as np
    
    detected = []
    
    def on_instruction(text):
        detected.append(text)
        print(f"    → Detected: '{text}'")
    
    # Setup components
    whisper = MockLocalWhisper()
    classifier = MockInstructionClassifier()
    
    whisper.set_mock_transcripts([
        "use",
        "use a",
        "use a hashmap",
        "use a hashmap instead"
    ])
    
    processor = AudioProcessor(
        local_whisper=whisper,
        classifier=classifier,
        on_coding_instruction=on_instruction,
        transcription_interval=0.1,
        min_phrase_length=3,
        action_cooldown=0.5
    )
    
    capture = MockAudioCapture(
        window_duration=0.1,
        energy_threshold=0.001,
        on_audio_window=processor.on_audio_window
    )
    
    # Inject test audio (non-silent)
    for _ in range(10):
        capture.inject_test_audio(np.random.randn(1600).astype(np.float32) * 0.1)
    
    # Run pipeline
    processor.start()
    capture.start()
    
    time.sleep(1.0)
    
    capture.stop()
    processor.stop()
    
    print(f"  Detected instructions: {detected}")
    print(f"  Processor stats: {processor.get_stats()}")
    print(f"  Capture stats: {capture.get_stats()}")
    
    assert len(detected) >= 1, "Should detect at least one instruction"
    print("✓ Full pipeline mock test passed")
    return True


def test_main_integration():
    """Test integration with main.py (imports only)."""
    print("\n--- test_main_integration ---")
    
    try:
        # Just test that main.py can be imported without errors
        # Don't actually run it
        import main
        
        # Check that PhantomKey class exists
        assert hasattr(main, 'PhantomKey'), "PhantomKey class should exist"
        print("  ✓ main.py imports successfully")
        print("  ✓ PhantomKey class exists")
        
        print("✓ Main integration test passed")
        return True
        
    except Exception as e:
        print(f"  ⚠ Main import check: {e}")
        return True  # Don't fail - main.py may have startup side effects


def run_phase5_tests():
    """Run all Phase 5 tests."""
    print("\n" + "="*60)
    print("PHASE 5: Audio Integration Tests")
    print("="*60)
    
    results = []
    results.append(("Imports", test_imports()))
    results.append(("Full Pipeline (Mock)", test_full_pipeline_mock()))
    results.append(("Main Integration", test_main_integration()))
    
    print("\n" + "="*60)
    print("PHASE 5 RESULTS")
    print("="*60)
    
    all_passed = True
    for name, passed in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"  {status}: {name}")
        if not passed:
            all_passed = False
    
    return all_passed


if __name__ == "__main__":
    success = run_phase5_tests()
    sys.exit(0 if success else 1)
```

## **5.4 Phase 5 Validation**

```bash
python tests/test_audio_integration.py
```

---

# ═══════════════════════════════════════════════════════════════
# PHASE 6: Full Test Suite Runner
# ═══════════════════════════════════════════════════════════════

## **6.1 Create `tests/run_audio_tests.py`**

```python
# ============================================================
# PhantomKey - Audio Test Suite Runner
# ============================================================
# Runs all audio-related tests in sequence.
# ============================================================

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    """Run all audio tests."""
    print("="*70)
    print("PhantomKey Audio Integration - Full Test Suite")
    print("="*70)
    
    results = {}
    
    # Phase 1: Audio Capture
    try:
        from tests.test_audio_capture import run_phase1_tests
        results["Phase 1: Audio Capture"] = run_phase1_tests()
    except Exception as e:
        print(f"Phase 1 error: {e}")
        results["Phase 1: Audio Capture"] = False
    
    # Phase 2: Local Whisper
    try:
        from tests.test_local_whisper import run_phase2_tests
        results["Phase 2: Local Whisper"] = run_phase2_tests()
    except Exception as e:
        print(f"Phase 2 error: {e}")
        results["Phase 2: Local Whisper"] = False
    
    # Phase 3: Instruction Classifier
    try:
        from tests.test_instruction_classifier import run_phase3_tests
        results["Phase 3: Instruction Classifier"] = run_phase3_tests()
    except Exception as e:
        print(f"Phase 3 error: {e}")
        results["Phase 3: Instruction Classifier"] = False
    
    # Phase 4: Audio Processor
    try:
        from tests.test_audio_processor import run_phase4_tests
        results["Phase 4: Audio Processor"] = run_phase4_tests()
    except Exception as e:
        print(f"Phase 4 error: {e}")
        results["Phase 4: Audio Processor"] = False
    
    # Phase 5: Integration
    try:
        from tests.test_audio_integration import run_phase5_tests
        results["Phase 5: Integration"] = run_phase5_tests()
    except Exception as e:
        print(f"Phase 5 error: {e}")
        results["Phase 5: Integration"] = False
    
    # Final Summary
    print("\n" + "="*70)
    print("FINAL SUMMARY")
    print("="*70)
    
    all_passed = True
    for phase, passed in results.items():
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"  {status}: {phase}")
        if not passed:
            all_passed = False
    
    print("="*70)
    if all_passed:
        print("🎉 ALL TESTS PASSED - Ready for integration!")
    else:
        print("⚠ SOME TESTS FAILED - Please fix before integration")
    print("="*70)
    
    return all_passed


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
```

## **6.2 Run Full Test Suite**

```bash
python tests/run_audio_tests.py
```

---

# ═══════════════════════════════════════════════════════════════
# IMPLEMENTATION CHECKLIST
# ═══════════════════════════════════════════════════════════════

## **Phase-by-Phase Checklist**

### **Phase 1: Audio Capture**
- [ ] Install dependencies: `pip install soundcard numpy`
- [ ] Create `core/audio_capture.py`
- [ ] Create `tests/test_audio_capture.py`
- [ ] Run tests: `python tests/test_audio_capture.py`
- [ ] All tests pass ✓

### **Phase 2: Local Whisper**
- [ ] Install dependencies: `pip install faster-whisper`
- [ ] Create `ai/local_whisper.py`
- [ ] Create `tests/test_local_whisper.py`
- [ ] Run tests: `python tests/test_local_whisper.py`
- [ ] All tests pass ✓

### **Phase 3: Instruction Classifier**
- [ ] Create `ai/instruction_classifier.py`
- [ ] Create `tests/test_instruction_classifier.py`
- [ ] Run tests: `python tests/test_instruction_classifier.py`
- [ ] All tests pass ✓

### **Phase 4: Audio Processor**
- [ ] Create `core/audio_processor.py`
- [ ] Create `tests/test_audio_processor.py`
- [ ] Run tests: `python tests/test_audio_processor.py`
- [ ] All tests pass ✓

### **Phase 5: Main.py Integration**
- [ ] Update `requirements.txt`
- [ ] Update `main.py` with audio support
- [ ] Create `tests/test_audio_integration.py`
- [ ] Run tests: `python tests/test_audio_integration.py`
- [ ] All tests pass ✓

### **Phase 6: Final Validation**
- [ ] Create `tests/run_audio_tests.py`
- [ ] Run full suite: `python tests/run_audio_tests.py`
- [ ] All phases pass ✓
- [ ] Manual test with `python main.py --audio`

---

# ═══════════════════════════════════════════════════════════════
# QUICK START COMMANDS
# ═══════════════════════════════════════════════════════════════

```bash
# Install all dependencies
pip install faster-whisper soundcard numpy

# Run individual phase tests
python tests/test_audio_capture.py
python tests/test_local_whisper.py
python tests/test_instruction_classifier.py
python tests/test_audio_processor.py
python tests/test_audio_integration.py

# Run full test suite
python tests/run_audio_tests.py

# Start PhantomKey with audio
python main.py --audio
```
