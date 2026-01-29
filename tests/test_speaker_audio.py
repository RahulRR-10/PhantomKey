# ============================================================
# Test Script - Speaker Audio Monitor
# ============================================================
# Prints everything heard from system speakers (loopback audio)
# Shows real-time transcription regardless of classification
# ============================================================

# CRITICAL: Suppress ALL warnings before any imports
import warnings
warnings.filterwarnings('ignore')

import sys
import os

# Suppress stderr during imports
_original_stderr = sys.stderr
sys.stderr = open(os.devnull, 'w')

try:
    import soundcard as sc
    import numpy as np
finally:
    sys.stderr.close() if sys.stderr != _original_stderr else None
    sys.stderr = _original_stderr

# Override showwarning to suppress all warnings
def _suppress_all_warnings(*args, **kwargs):
    pass

warnings.showwarning = _suppress_all_warnings

import time
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from ai.local_whisper import LocalWhisper
from ai.instruction_classifier import InstructionClassifier


class SpeakerMonitor:
    """Monitor and transcribe system speaker audio."""
    
    def __init__(self):
        self.sample_rate = 16000
        self.window_duration = 0.5
        self.energy_threshold = 0.01
        self.running = False
        
        # Initialize Whisper and classifier
        print("Loading Whisper model...")
        self.whisper = LocalWhisper()
        if not self.whisper.load_model():
            print("❌ Failed to load Whisper model")
            sys.exit(1)
        
        print("Loading classifier...")
        self.classifier = InstructionClassifier()
        
        print("✅ Ready to monitor speaker audio")
        print("=" * 70)
    
    def calculate_rms(self, audio: np.ndarray) -> float:
        """Calculate Root Mean Square energy."""
        return float(np.sqrt(np.mean(audio ** 2)))
    
    def start(self):
        """Start monitoring speaker audio."""
        self.running = True
        
        try:
            # List all available audio devices
            print("\n🔍 Available audio devices:")
            print("Speakers:")
            speakers = sc.all_speakers()
            for i, spk in enumerate(speakers):
                print(f"  [{i}] {spk.name}")
            
            print("\nMicrophones:")
            mics = sc.all_microphones(include_loopback=True)
            for i, m in enumerate(mics):
                print(f"  [{i}] {m.name} {'(LOOPBACK)' if 'loopback' in m.name.lower() else ''}")
            
            print("\n" + "=" * 70)
            
            # Try to get loopback device
            speaker = sc.default_speaker()
            print(f"\n🔊 Default speaker: {speaker.name}")
            
            # Try to find loopback microphone
            mic = None
            for m in mics:
                if 'loopback' in m.name.lower() or str(speaker.name).lower() in m.name.lower():
                    mic = m
                    print(f"✅ Found loopback device: {m.name}")
                    break
            
            if mic is None:
                # Try alternative method
                try:
                    mic = sc.get_microphone(id=str(speaker.name), include_loopback=True)
                except:
                    pass
            
            if mic is None:
                print("❌ No loopback device found!")
                print("⚠️ Windows loopback requires 'Stereo Mix' to be enabled in Sound settings")
                print("⚠️ OR use VB-Cable / Virtual Audio Cable")
                print("\n📍 Falling back to default microphone (will capture YOUR voice, not speaker)")
                mic = sc.default_microphone()
            
            print(f"\n🎤 Using: {mic.name}")
            print("=" * 70)
            print("\n▶️ Monitoring started... (speak or play audio)")
            print("📊 Energy levels will be shown below:")
            print()
            
            window_samples = int(self.sample_rate * self.window_duration)
            transcription_counter = 0
            last_rms_print = time.time()
            
            with mic.recorder(samplerate=self.sample_rate, channels=1) as recorder:
                while self.running:
                    # Capture audio window
                    audio = recorder.record(numframes=window_samples)
                    
                    # Convert to numpy array
                    if isinstance(audio, np.ndarray):
                        audio = audio.flatten().astype(np.float32)
                    else:
                        audio = np.frombuffer(audio, dtype=np.float32).flatten()
                    
                    # Check energy level
                    rms = self.calculate_rms(audio)
                    
                    # Print RMS levels periodically for debugging
                    current_time = time.time()
                    if current_time - last_rms_print >= 2.0:
                        bars = int(rms * 1000)  # Scale for visualization
                        bar_display = "█" * min(bars, 50)
                        print(f"🔊 Energy: {rms:.4f} {bar_display}", end='\r')
                        last_rms_print = current_time
                    
                    if rms >= self.energy_threshold:
                        # Add to Whisper buffer
                        self.whisper.add_audio(audio)
                        
                        # Transcribe every 0.2 seconds
                        transcription_counter += 1
                        if transcription_counter >= 1:  # 0.5s * 1 = 0.5s (adjust if needed)
                            transcription_counter = 0
                            
                            # Get transcription
                            transcript = self.whisper.transcribe()
                            
                            if transcript and transcript.strip():
                                tokens = transcript.split()
                                token_count = len(tokens)
                                
                                # Classify
                                classification, confidence = self.classifier.classify(transcript)
                                
                                # Color coding
                                if classification == "CODING":
                                    emoji = "💻"
                                    color = "CODING"
                                else:
                                    emoji = "💬"
                                    color = "CHITCHAT"
                                
                                # Print with full details including RMS
                                print(f"\n{emoji} [{color}] {confidence:.0%} confidence | {token_count} tokens | RMS: {rms:.4f}")
                                print(f"📝 Transcript: \"{transcript}\"")
                                print("-" * 70)
                    else:
                        # Clear Whisper buffer on silence to prevent hallucinations
                        self.whisper.clear_buffer()
                    
                    time.sleep(0.05)  # Small sleep to prevent busy loop
        
        except KeyboardInterrupt:
            print("\n\n⏹️ Stopped by user")
        except Exception as e:
            print(f"\n❌ Error: {e}")
        finally:
            self.running = False
    
    def stop(self):
        """Stop monitoring."""
        self.running = False


if __name__ == "__main__":
    print("=" * 70)
    print("SPEAKER AUDIO MONITOR - DIAGNOSTIC MODE")
    print("=" * 70)
    print("This will show:")
    print("  ✓ All available audio devices")
    print("  ✓ Real-time energy levels (RMS)")
    print("  ✓ Transcription only when audio detected")
    print("  ✓ Token counts and classification")
    print()
    print("⚠️ IMPORTANT:")
    print("  On Windows, you may need to enable 'Stereo Mix' in Sound settings")
    print("  OR install VB-Cable for system audio capture")
    print()
    print("Press Ctrl+C to stop")
    print("=" * 70)
    
    monitor = SpeakerMonitor()
    try:
        monitor.start()
    except KeyboardInterrupt:
        print("\n\n✅ Test completed")
