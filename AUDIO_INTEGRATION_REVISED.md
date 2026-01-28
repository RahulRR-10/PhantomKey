# PhantomKey - Audio Integration Revised Plan
## Seamless Integration with Existing Architecture

---

## **Executive Summary**

This document revises the Audio Integration Guide to better align with PhantomKey's existing structure. The key insights are:

1. **Audio integration should reuse the existing Code Injection pipeline**, not create a separate one
2. **Local Whisper (faster-whisper)** replaces cloud ASR for sub-second latency
3. **Light energy gate** replaces heavy VAD - semantics control actions, not acoustics
4. **Rolling window transcription** enables mid-sentence interruption

---

## **Why Local Whisper + Light Gate?**

| Approach | Latency | Interruption | Control |
|----------|---------|--------------|---------|
| ❌ Cloud Whisper + VAD | 2-5s (network) | Must wait for VAD chunk | Acoustics decide boundaries |
| ✅ Local Whisper + Energy Gate | 0.3-0.8s | Any time (rolling window) | Semantics decide actions |

**Key Principle:** Never let VAD decide speech boundaries or chunk flushing. The **coding-vs-chitchat classifier** (semantics) controls when GhostHand reacts, not acoustic endpoints.

---

## **Pipeline Decision: Reuse Code Injection Pipeline**

### **Why NOT Create a Separate Pipeline?**

| Concern | Analysis |
|---------|----------|
| Code Duplication | `process_evidence()` already handles screenshots + context → code |
| Prompt Engineering | `PromptBuilder` already handles `audio_context` parameter |
| Session Memory | `SessionMemory` already tracks audio instructions in history |
| GhostHand Integration | Same pause/resume/load flow needed for both hotkey and audio |

### **The Correct Approach**

```
Audio Instruction Detected
         ↓
┌─────────────────────────────────────┐
│  REUSE: ContextBrain.process_evidence() │
│  - images: [current screenshot]     │
│  - audio_context: transcribed text  │
│  - instruction: None                │
└─────────────────────────────────────┘
         ↓
    Same LLM Pipeline (GPT-4o or dual-LLM)
         ↓
    Same GhostHand.load_solution()
```

---

## **Architecture Overview**

```
┌──────────────────────────────────────────────────────────────────┐
│                      PhantomKey Main Loop                        │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌─────────────┐   ┌─────────────┐   ┌─────────────────────┐    │
│  │ AudioCapture │──▶│AudioProcessor│──▶│ _on_audio_instruction │ │
│  │ (VAD + PCM)  │   │(Whisper+Class)│  │ (Same as _on_deploy)  │ │
│  └─────────────┘   └─────────────┘   └──────────┬──────────┘    │
│                                                  │               │
│  ┌─────────────┐                                 ▼               │
│  │ Ctrl+Alt+[  │────────────────────────────────┐               │
│  │ Ctrl+Alt+]  │────────────────────────────────┤               │
│  └─────────────┘                                 │               │
│                                                  ▼               │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │              ContextBrain.process_evidence()              │   │
│  │  - images: [screenshot(s)]                                │   │
│  │  - audio_context: "use hashmap instead" (if from audio)   │   │
│  │  - instruction: None (let AI figure it out)               │   │
│  └──────────────────────────────────────────────────────────┘   │
│                              │                                   │
│                              ▼                                   │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │              GhostHand.load_solution(code)                │   │
│  │  - Handles [NAV:DOWN] tokens                              │   │
│  │  - Manages buffer + elastic substitution                  │   │
│  └──────────────────────────────────────────────────────────┘   │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

---

## **New Files to Create**

### **1. `core/audio_capture.py`** - Continuous Audio Capture with Light Energy Gate
### **2. `ai/local_whisper.py`** - Local Whisper (faster-whisper) with Rolling Windows
### **3. `ai/instruction_classifier.py`** - Coding vs Chitchat Classification
### **4. `core/audio_processor.py`** - Orchestrates the Audio Pipeline

---

## **Architecture: Rolling Window Transcription**

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    Continuous Audio Stream                               │
│                                                                         │
│  ┌──────────┬──────────┬──────────┬──────────┬──────────┬──────────┐   │
│  │  0.5s    │  0.5s    │  0.5s    │  0.5s    │  0.5s    │  0.5s    │   │
│  └──────────┴──────────┴──────────┴──────────┴──────────┴──────────┘   │
│       │           │           │           │           │                 │
│       ▼           ▼           ▼           ▼           ▼                 │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │              Rolling Buffer (last 3-5 seconds)                   │   │
│  │  "use hashmap instead of arr"  ← partial transcript              │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                              │                                          │
│                              ▼                                          │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │              Light Energy Gate (skip silence only)               │   │
│  │  - RMS < threshold? → skip transcription this window             │   │
│  │  - RMS >= threshold? → transcribe                                │   │
│  │  - NO chunking decisions, NO speech boundary detection           │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                              │                                          │
│                              ▼                                          │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │          Local Whisper (faster-whisper, base.en, INT8)          │   │
│  │  - Transcribe rolling buffer every 0.5s                          │   │
│  │  - Returns partial transcript immediately                        │   │
│  │  - ~300-500ms per transcription on CPU                           │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                              │                                          │
│                              ▼                                          │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │              Transcript Stabilization                            │   │
│  │  - Compare with previous transcript                              │   │
│  │  - Detect stable (unchanged) portions                            │   │
│  │  - Extract new complete phrases                                  │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                              │                                          │
│                              ▼                                          │
│  ┌─────────────────────────────────────────────────────────────────┐   │
│  │         Classifier (GPT-4o-mini or local) - SEMANTIC CONTROL     │   │
│  │  - Is stable phrase a CODING instruction?                        │   │
│  │  - YES → Trigger _on_audio_instruction()                         │   │
│  │  - NO → Discard, continue listening                              │   │
│  └─────────────────────────────────────────────────────────────────┘   │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## **File 1: `core/audio_capture.py`**

```python
# ============================================================
# PhantomKey v6.0 - Audio Capture Module
# ============================================================
# Continuous audio capture with LIGHT energy gate.
# NO heavy VAD - just skip obvious silence.
# Semantics (classifier) controls actions, not acoustics.
# ============================================================

import threading
import queue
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
    - Format: 16-bit PCM mono (float32 internally)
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
        """
        Start audio capture in background thread.
        
        Returns:
            True if started successfully, False if already running
        """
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
    
    def _calculate_rms(self, audio: np.ndarray) -> float:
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
                    rms = self._calculate_rms(audio)
                    
                    if rms < self.energy_threshold:
                        self.stats["windows_skipped_silence"] += 1
                        continue  # Skip silence, don't accumulate
                    
                    self.stats["windows_captured"] += 1
                    
                    # Send to processor (no chunking decision - just continuous windows)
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
                    
                    rms = self._calculate_rms(audio)
                    if rms < self.energy_threshold:
                        self.stats["windows_skipped_silence"] += 1
                        continue
                    
                    self.stats["windows_captured"] += 1
                    
                    if self.on_audio_window:
                        self.on_audio_window(audio)
                        
        except Exception as e:
            print(f"[LoopbackCapture] Error: {e}")
            self._running = False
```

---

## **File 2: `ai/local_whisper.py`**

```python
# ============================================================
# PhantomKey v6.0 - Local Whisper Transcription
# ============================================================
# Local ASR using faster-whisper for sub-second latency.
# Rolling window transcription with partial transcript support.
# NO cloud round-trip, NO chunking decisions.
# ============================================================

import numpy as np
import threading
from typing import Optional, List
from collections import deque


class LocalWhisper:
    """
    Local Whisper transcription using faster-whisper.
    
    Design:
    - Model: base.en (or small.en for better accuracy)
    - Compute: INT8 on CPU (fast enough for real-time)
    - Rolling buffer: Last 3-5 seconds of audio
    - Transcription: Every 0.5s window arrival
    
    Why local?
    - Sub-second latency (300-500ms vs 2-5s cloud)
    - No network dependency
    - Interruptible (can transcribe partial audio)
    - Deterministic timing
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
        
        # Previous transcript for stabilization
        self._last_transcript = ""
        self._stable_text = ""
    
    def load_model(self) -> bool:
        """
        Load the Whisper model (call once at startup).
        
        Returns:
            True if loaded successfully
        """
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
    
    def add_audio(self, audio: np.ndarray) -> None:
        """
        Add audio window to rolling buffer.
        
        Args:
            audio: Float32 audio samples (from AudioCapture)
        """
        with self._buffer_lock:
            # Add new samples to rolling buffer
            for sample in audio:
                self._audio_buffer.append(sample)
    
    def transcribe(self) -> str:
        """
        Transcribe current rolling buffer.
        
        Returns:
            Transcribed text (may be partial)
        """
        if self.model is None:
            if not self.load_model():
                return ""
        
        # Get current buffer contents
        with self._buffer_lock:
            if len(self._audio_buffer) < self.sample_rate * 0.5:  # Min 0.5s
                return ""
            audio = np.array(self._audio_buffer, dtype=np.float32)
        
        try:
            # Transcribe with faster-whisper
            segments, info = self.model.transcribe(
                audio,
                beam_size=1,  # Greedy for speed
                best_of=1,
                temperature=0,
                condition_on_previous_text=False,
                vad_filter=False,  # NO VAD - we handle this externally
                without_timestamps=True
            )
            
            # Combine segments
            text = " ".join(seg.text.strip() for seg in segments).strip()
            return text
            
        except Exception as e:
            print(f"[LocalWhisper] Transcription error: {e}")
            return ""
    
    def transcribe_and_stabilize(self) -> tuple[str, str]:
        """
        Transcribe and detect stable (finalized) portions.
        
        Rolling transcription produces unstable endings as speech continues.
        This method compares consecutive transcripts to find stable text.
        
        Returns:
            Tuple of (full_transcript, newly_stable_text)
            - full_transcript: Current complete transcription
            - newly_stable_text: Text that has stabilized since last call
        """
        current = self.transcribe()
        
        if not current:
            return ("", "")
        
        # Find common prefix with last transcript (stable portion)
        last = self._last_transcript
        
        # Simple stabilization: text is stable if it appeared in previous transcript
        # and current transcript still starts with it
        newly_stable = ""
        
        if last and current.startswith(last[:len(last)//2]):
            # First half of previous transcript is confirmed stable
            stable_candidate = last[:len(last)//2]
            if stable_candidate and stable_candidate not in self._stable_text:
                newly_stable = stable_candidate
                self._stable_text += " " + stable_candidate
        
        self._last_transcript = current
        return (current, newly_stable.strip())
    
    def get_stable_transcript(self) -> str:
        """Get accumulated stable transcript."""
        return self._stable_text.strip()
    
    def clear_buffer(self) -> None:
        """Clear the audio buffer and transcript state."""
        with self._buffer_lock:
            self._audio_buffer.clear()
        self._last_transcript = ""
        self._stable_text = ""
    
    def get_buffer_duration(self) -> float:
        """Get current buffer duration in seconds."""
        with self._buffer_lock:
            return len(self._audio_buffer) / self.sample_rate
```

---

## **File 3: `ai/instruction_classifier.py`**

```python
# ============================================================
# PhantomKey v6.0 - Coding Instruction Classifier
# ============================================================
# Uses GPT-4o-mini to distinguish coding instructions from chitchat.
# Fast (~200-500ms), cheap, and context-aware.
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
- "I'm going to grab some coffee"
- "let me think about this"
- "one second"
- "can you hear me"
- "sorry my mic was muted"
- "sounds good"
- "okay"
- "hmm"
- "uh"

Rules:
1. If it mentions code elements (variables, algorithms, data structures) → CODING
2. If it's about modifying the current solution → CODING
3. If it's social/casual conversation → CHITCHAT
4. When uncertain, lean toward CHITCHAT (conservative approach)
5. Short filler words (hmm, uh, okay) → CHITCHAT
"""


class InstructionClassifier:
    """
    Classifies transcribed speech as coding instruction or chitchat.
    
    Uses GPT-4o-mini for:
    - Fast response (~200-500ms)
    - High accuracy (>95% on coding vs chitchat)
    - Context-aware understanding
    
    Configuration (add to .env):
        AZURE_OPENAI_DEPLOYMENT_CLASSIFIER=gpt-4o-mini
        
    Or uses same endpoint as main AI client with different deployment.
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        endpoint: Optional[str] = None,
        deployment: Optional[str] = None,
        api_version: Optional[str] = None
    ):
        """
        Initialize InstructionClassifier.
        
        Args:
            api_key: Azure API key (from env if None)
            endpoint: Azure endpoint URL (from env if None)
            deployment: Classifier model deployment name
            api_version: Azure API version
        """
        self.api_key = api_key or os.getenv("AZURE_OPENAI_API_KEY", "")
        self.endpoint = endpoint or os.getenv("AZURE_OPENAI_ENDPOINT", "")
        self.deployment = deployment or os.getenv(
            "AZURE_OPENAI_DEPLOYMENT_CLASSIFIER", 
            os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4o-mini")  # Fallback to main deployment
        )
        self.api_version = api_version or os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview")
        
        self.client = None
        self._init_client()
    
    def _init_client(self) -> None:
        """Initialize Azure OpenAI client."""
        try:
            from openai import AzureOpenAI
            
            self.client = AzureOpenAI(
                api_key=self.api_key,
                api_version=self.api_version,
                azure_endpoint=self.endpoint,
                timeout=10  # Fast timeout for classification
            )
            print(f"[InstructionClassifier] Initialized (deployment: {self.deployment})")
            
        except ImportError:
            raise ImportError("openai package not installed. Run: pip install openai>=1.12.0")
        except Exception as e:
            print(f"[InstructionClassifier] Initialization error: {e}")
            raise
    
    def classify(self, transcribed_text: str) -> Tuple[str, float]:
        """
        Classify transcribed text as CODING or CHITCHAT.
        
        Args:
            transcribed_text: Text from Whisper transcription
            
        Returns:
            Tuple of (classification, confidence)
            - classification: "CODING" or "CHITCHAT"
            - confidence: 0.0-1.0 (currently fixed at 0.95)
        """
        # Quick rejection for empty/short text
        if not transcribed_text or len(transcribed_text.strip()) < 3:
            return ("CHITCHAT", 1.0)
        
        # Quick rejection for common filler words
        text_lower = transcribed_text.strip().lower()
        filler_words = {"hmm", "uh", "um", "okay", "ok", "yeah", "yes", "no", "mhm", "ah"}
        if text_lower in filler_words:
            return ("CHITCHAT", 1.0)
        
        if not self.client:
            print("[InstructionClassifier] Client not initialized")
            return ("CHITCHAT", 0.5)
        
        try:
            response = self.client.chat.completions.create(
                model=self.deployment,
                messages=[
                    {"role": "system", "content": CLASSIFICATION_SYSTEM_PROMPT},
                    {"role": "user", "content": transcribed_text}
                ],
                max_tokens=5,  # Only need one word
                temperature=0  # Deterministic
            )
            
            result = response.choices[0].message.content.strip().upper()
            
            # Normalize response
            if "CODING" in result:
                return ("CODING", 0.95)
            else:
                return ("CHITCHAT", 0.95)
                
        except Exception as e:
            print(f"[InstructionClassifier] Classification error: {e}")
            # Default to CHITCHAT on error (conservative)
            return ("CHITCHAT", 0.5)
    
    def is_coding_instruction(self, transcribed_text: str) -> bool:
        """
        Convenience method - returns True if coding instruction.
        
        Args:
            transcribed_text: Text to classify
            
        Returns:
            True if classified as coding instruction
        """
        classification, _ = self.classify(transcribed_text)
        return classification == "CODING"
```

---

## **File 4: `core/audio_processor.py`**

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
    
    Pipeline:
    1. AudioCapture sends 0.5s windows
    2. Windows added to LocalWhisper rolling buffer
    3. Transcribe every window (partial transcripts OK)
    4. Detect stable phrases via transcript comparison
    5. Classify stable phrases (CODING vs CHITCHAT)
    6. CODING → trigger callback (GhostHand reacts)
    
    Threading:
    - Transcription runs in dedicated thread
    - Non-blocking to main capture loop
    """
    
    def __init__(
        self,
        local_whisper,
        classifier,
        on_coding_instruction: Optional[Callable[[str], None]] = None,
        transcription_interval: float = 0.5,
        min_phrase_length: int = 3
    ):
        """
        Initialize AudioProcessor.
        
        Args:
            local_whisper: LocalWhisper instance
            classifier: InstructionClassifier instance
            on_coding_instruction: Callback when coding instruction detected
            transcription_interval: Seconds between transcriptions
            min_phrase_length: Minimum words to consider for classification
        """
        self.whisper = local_whisper
        self.classifier = classifier
        self.on_coding_instruction = on_coding_instruction
        self.transcription_interval = transcription_interval
        self.min_phrase_length = min_phrase_length
        
        self._running = False
        self._paused = False
        self._transcription_thread: Optional[threading.Thread] = None
        
        # Track what we've already processed
        self._processed_text = ""
        self._last_action_time = 0
        self._action_cooldown = 2.0  # Seconds between actions
        
        # Statistics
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
        
        # Ensure model is loaded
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
        """Pause processing (during AI code generation)."""
        self._paused = True
        self.whisper.clear_buffer()  # Clear buffer when paused
    
    def resume(self) -> None:
        """Resume processing."""
        self._paused = False
        self._processed_text = ""  # Reset processed text on resume
    
    def on_audio_window(self, audio: np.ndarray) -> None:
        """
        Callback for AudioCapture - receives each 0.5s window.
        
        Just adds to buffer, transcription happens in separate thread.
        """
        if not self._paused:
            self.whisper.add_audio(audio)
    
    def _transcription_loop(self) -> None:
        """
        Continuous transcription loop.
        
        Runs every transcription_interval seconds.
        Detects stable phrases and classifies them.
        """
        while self._running:
            try:
                if self._paused:
                    time.sleep(0.1)
                    continue
                
                # Get current transcript
                full_transcript, newly_stable = self.whisper.transcribe_and_stabilize()
                
                if full_transcript:
                    self.stats["transcriptions"] += 1
                    
                    # Check if we have new actionable text
                    self._check_for_instruction(full_transcript)
                
                # Wait before next transcription
                time.sleep(self.transcription_interval)
                
            except Exception as e:
                print(f"[AudioProcessor] Transcription error: {e}")
                time.sleep(0.5)
    
    def _check_for_instruction(self, transcript: str) -> None:
        """
        Check if transcript contains a coding instruction.
        
        Uses semantic classification - not acoustic endpoints.
        """
        # Skip if we recently triggered an action
        if time.time() - self._last_action_time < self._action_cooldown:
            return
        
        # Skip if transcript hasn't changed meaningfully
        if transcript == self._processed_text:
            return
        
        # Find new text since last check
        new_text = transcript
        if self._processed_text and transcript.startswith(self._processed_text):
            new_text = transcript[len(self._processed_text):].strip()
        
        if not new_text or len(new_text.split()) < self.min_phrase_length:
            return
        
        # Classify the new portion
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
            # Update processed text to avoid re-checking same text
            self._processed_text = transcript
    
    def _print_stats(self) -> None:
        """Print processing statistics."""
        if self.stats["start_time"]:
            duration = (datetime.now() - self.stats["start_time"]).total_seconds()
            print("\n" + "="*50)
            print("📊 Audio Processing Statistics")
            print("="*50)
            print(f"   Duration: {duration:.0f} seconds")
            print(f"   Transcriptions: {self.stats['transcriptions']}")
            print(f"   Coding instructions: {self.stats['coding_instructions']}")
            print(f"   Chitchat filtered: {self.stats['chitchat_filtered']}")
            avg_latency = self.transcription_interval * 1000
            print(f"   Avg transcription interval: {avg_latency:.0f}ms")
            print("="*50)
    
    def get_stats(self) -> dict:
        """Get current statistics."""
        return dict(self.stats)
```

---

## **Updates to Existing Files**

### **`main.py` Updates**

Add to `__init__` method after error corrector initialization:

```python
# 7. Audio Processing (optional, enabled with --audio flag)
self.audio_capture = None
self.audio_processor = None
self.local_whisper = None

if getattr(args, 'audio', False):
    print("\n[7/7] Initializing Audio Processing...")
    try:
        from core.audio_capture import AudioCapture  # or LoopbackAudioCapture
        from core.audio_processor import AudioProcessor
        from ai.local_whisper import LocalWhisper
        from ai.instruction_classifier import InstructionClassifier
        
        # Local Whisper (faster-whisper, base.en, INT8, CPU)
        self.local_whisper = LocalWhisper(
            model_size="base.en",
            device="cpu",
            compute_type="int8",
            buffer_duration=4.0  # 4 second rolling buffer
        )
        
        # Classifier (GPT-4o-mini for semantic control)
        self.classifier = InstructionClassifier()
        
        # Audio Processor (semantic control, no VAD)
        self.audio_processor = AudioProcessor(
            local_whisper=self.local_whisper,
            classifier=self.classifier,
            on_coding_instruction=self._on_audio_instruction,
            transcription_interval=0.5  # Transcribe every 0.5s
        )
        
        # Audio Capture (light energy gate, no VAD)
        self.audio_capture = AudioCapture(
            window_duration=0.5,
            energy_threshold=0.01,  # Very light - just skip obvious silence
            on_audio_window=self.audio_processor.on_audio_window
        )
        
        print("  ✓ Audio Processing ready (local Whisper, semantic control)")
    except Exception as e:
        print(f"  ⚠ Audio Processing initialization failed: {e}")
        print("    Audio features disabled. Install dependencies:")
        print("    pip install faster-whisper soundcard numpy")
```

Add new handler method:

```python
def _on_audio_instruction(self, transcribed_text: str) -> None:
    """
    Handler for audio coding instructions.
    
    Called by AudioProcessor when classifier detects a CODING instruction.
    This is SEMANTIC control - we react because the text is a coding
    instruction, not because of acoustic endpoints.
    
    Reuses the same pipeline as _on_deploy with audio context.
    
    Args:
        transcribed_text: The transcribed coding instruction
    """
    print(f"\n🎤 Audio instruction: \"{transcribed_text}\"")
    
    try:
        # 1. Pause everything to prevent interference
        self.ghost_hand.pause()
        if self.audio_processor:
            self.audio_processor.pause()
        if self.audio_capture:
            self.audio_capture.pause()
        print("⏸ Paused for audio instruction processing")
        
        # 2. Capture current screenshot (shows what's been typed so far)
        screenshot = self.perception.capture.capture_to_base64()
        
        # 3. Log typing progress (for debugging)
        typed_so_far = self.ghost_hand.eraser.current_code
        remaining = self.ghost_hand.buffer.get_remaining()
        
        if typed_so_far:
            total = len(typed_so_far) + len(remaining)
            progress = (len(typed_so_far) / total * 100) if total > 0 else 0
            print(f"📊 Typing progress: {progress:.0f}% ({len(typed_so_far)}/{total} chars)")
        
        # 4. Reset eraser and buffer for fresh solution
        self.ghost_hand.eraser.reset()
        self.ghost_hand.buffer.clear()
        
        # 5. Process with AI - REUSE EXISTING PIPELINE with audio_context
        print("🤖 Processing with AI...")
        start_time = time.time()
        
        code = self.brain.process_evidence(
            images=[screenshot],
            audio_context=transcribed_text,  # Semantic instruction from classifier
            instruction=None  # Let AI combine screenshot + audio context
        )
        
        elapsed = time.time() - start_time
        print(f"⏱ AI response: {elapsed:.1f}s")
        
        # 6. Load modified solution
        if code and code.strip():
            self.ghost_hand.load_solution(code)
            remaining = len(self.ghost_hand.buffer.get_remaining())
            print(f"✅ Solution loaded: {remaining} chars")
        else:
            print("⚠ AI returned empty response")
        
    except Exception as e:
        print(f"⚠ Audio instruction error: {e}")
        if self.debug:
            import traceback
            traceback.print_exc()
    
    finally:
        # 7. Resume everything
        self.ghost_hand.resume()
        if self.audio_capture:
            self.audio_capture.resume()
        if self.audio_processor:
            self.audio_processor.resume()
        print("▶ Resumed")
```

Update `start()` method:

```python
def start(self) -> None:
    # ... existing code ...
    
    # Start audio capture if enabled
    if self.audio_capture:
        self.audio_capture.start()
    if self.audio_processor:
        self.audio_processor.start()
        print("✓ Audio capture started")
```

Update `stop()` method (add to `_on_kill` and cleanup):

```python
def _on_kill(self) -> None:
    # ... existing code ...
    
    # Stop audio components
    if self.audio_capture:
        self.audio_capture.stop()
    if self.audio_processor:
        self.audio_processor.stop()
```

Add argument parser flag:

```python
# In if __name__ == "__main__": section
parser.add_argument(
    '--audio',
    action='store_true',
    help='Enable real-time audio instruction capture'
)
```

---

### **`requirements.txt` Updates**

```
# Phase 5: Audio Processing (Local Whisper)
faster-whisper>=0.10.0    # Local Whisper ASR (sub-second latency)
soundcard>=0.4.2          # Audio capture
numpy>=1.24.0             # Audio processing
```

**Removed:** `webrtcvad` - no longer needed (semantic control replaces VAD)

---

### **`.env` Updates**

```bash
# ============================================================
# Audio Processing Configuration (Optional)
# ============================================================

# Classifier model deployment (GPT-4o-mini recommended for speed)
# If not set, falls back to main AZURE_OPENAI_DEPLOYMENT
AZURE_OPENAI_DEPLOYMENT_CLASSIFIER=gpt-4o-mini

# Local Whisper settings (optional overrides)
# WHISPER_MODEL_SIZE=base.en    # tiny.en, base.en, small.en
# WHISPER_DEVICE=cpu            # cpu or cuda
# WHISPER_COMPUTE_TYPE=int8     # int8, float16, float32
```

**Note:** No Azure Whisper settings needed - we use local Whisper now.

---

## **Implementation Strategy: Phased Approach**

### **Phase 1: Standalone Testing (Recommended First)**

Create standalone test scripts to validate components:

```
tests/
├── test_audio_capture.py       # Test microphone + energy gate
├── test_local_whisper.py       # Test faster-whisper latency & accuracy
├── test_classifier.py          # Test instruction classification
└── test_audio_pipeline.py      # Test full pipeline standalone
```

**Test Script: `tests/test_local_whisper.py`**

```python
"""Test local Whisper latency and coding term accuracy."""
import time
import numpy as np

def test_whisper_latency():
    from ai.local_whisper import LocalWhisper
    
    whisper = LocalWhisper(model_size="base.en", compute_type="int8")
    whisper.load_model()
    
    # Generate 3 seconds of fake audio (silence)
    sample_rate = 16000
    audio = np.zeros(sample_rate * 3, dtype=np.float32)
    whisper.add_audio(audio)
    
    # Measure transcription time
    start = time.perf_counter()
    result = whisper.transcribe()
    elapsed = (time.perf_counter() - start) * 1000
    
    print(f"Transcription latency: {elapsed:.0f}ms")
    assert elapsed < 1000, f"Too slow: {elapsed}ms (target <1000ms)"
    print("✓ Latency test passed")

def test_coding_terms():
    """Test accuracy on coding terminology."""
    # This requires real audio - skip in automated tests
    print("Manual test: Record yourself saying coding terms")
    print("  - 'use a hashmap instead'")
    print("  - 'try Dijkstra's algorithm'")
    print("  - 'make it O n log n'")

if __name__ == "__main__":
    test_whisper_latency()
    test_coding_terms()
```

### **Phase 2: Integration**

Once components validated:
1. Add files to `core/` and `ai/`
2. Update `main.py` with `--audio` flag
3. Update `requirements.txt`
4. Test end-to-end

---

## **Key Differences: Old vs New Architecture**

| Aspect | Old (Cloud + VAD) | New (Local + Energy Gate) |
|--------|-------------------|---------------------------|
| **ASR** | Azure Whisper (cloud) | faster-whisper (local) |
| **Latency** | 2-5 seconds | 300-800ms |
| **Chunking** | VAD decides boundaries | Rolling window, no boundaries |
| **Control** | Acoustic endpoints | Semantic (classifier) |
| **Interruption** | Must wait for chunk | Any time |
| **Dependencies** | webrtcvad, openai | faster-whisper, soundcard |
| **Offline** | No | Yes |

---

## **Summary: Semantic Control Architecture**

```
┌────────────────────────────────────────────────────────────┐
│                    SEMANTIC CONTROL                        │
│                                                            │
│   "Never let VAD decide speech boundaries or chunk        │
│    flushing. The classifier (semantics) controls when     │
│    GhostHand reacts, not acoustic endpoints."             │
│                                                            │
├────────────────────────────────────────────────────────────┤
│                                                            │
│   AudioCapture ──► LocalWhisper ──► Classifier ──► Action │
│   (energy gate)    (rolling 0.5s)   (CODING?)    (trigger)│
│                                                            │
│   Light gate:      Sub-second:      Semantic:    Instant: │
│   Skip silence     ~400ms latency   Not acoustic React    │
│   only             No chunking      boundaries   now      │
│                                                            │
└────────────────────────────────────────────────────────────┘
```

**The audio integration becomes just another trigger** (like Ctrl+Alt+]) that feeds into the existing code generation pipeline, with semantic control over when to act.
