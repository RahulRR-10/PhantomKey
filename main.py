# ============================================================
# PhantomKey v6.0 - Main Entry Point
# ============================================================
# Orchestrates all components for the complete AI-powered
# coding assistant with vision intelligence.
#
# Controls:
#   Ctrl+Alt+[    - Capture screenshot (add to evidence)
#   Ctrl+Alt+]    - Deploy AI solution (send to AI → inject code)
#   Ctrl+Alt+\    - Error correction (extract → analyze → fix)
#   Mouse Click   - Pause for manual typing
#   Ctrl+Shift+K  - Kill switch (emergency stop)
# ============================================================

# CRITICAL: Filter warnings BEFORE any imports (soundcard uses custom warning classes)
import warnings
warnings.filterwarnings('ignore')  # Nuclear option - suppress ALL warnings globally

import sys
import os
import time
import argparse
import threading

# Add current directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# ============================================================
# CRITICAL: Parse GPU flags BEFORE importing config
# This allows --gpu/--cpu flags to set env vars before config loads
# ============================================================
def _parse_gpu_flags_early():
    """Parse only GPU-related flags before config import."""
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--gpu', action='store_true')
    parser.add_argument('--cpu', action='store_true')
    args, _ = parser.parse_known_args()
    
    if args.gpu and args.cpu:
        print("Error: Cannot use both --gpu and --cpu flags")
        sys.exit(1)
    elif args.gpu:
        os.environ['PHANTOMKEY_DEVICE'] = 'cuda'
    elif args.cpu:
        os.environ['PHANTOMKEY_DEVICE'] = 'cpu'

_parse_gpu_flags_early()

# Also suppress TensorFlow/Keras at environment level
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'  # Suppress all TF logs (errors only)

# Suppress soundcard warnings more aggressively (C-level warnings bypass Python filters)
warnings.filterwarnings('ignore', category=RuntimeWarning)
warnings.filterwarnings('ignore', message='data discontinuity')

# Create a custom warning handler that suppresses everything
def _suppress_all_warnings(message, category, filename, lineno, file=None, line=None):
    pass

warnings.showwarning = _suppress_all_warnings

from config import *
from core.ghost_hand import GhostHand
from core.stealth_capture import StealthPerception
from core.context_brain import ContextBrain
from core.control_protocol import ControlProtocol
from core.error_corrector import ErrorCorrector
from ai.api_client import AIClient
from utils.cleanup import Cleanup, get_cleanup

# Audio processing (optional)
AUDIO_AVAILABLE = False
try:
    from core.audio_capture import LoopbackAudioCapture
    from core.audio_processor import AudioProcessor
    from ai.local_whisper import LocalWhisper
    from ai.distilbert_classifier import DistilBERTClassifier
    AUDIO_AVAILABLE = True
except ImportError:
    pass

# GPU utilities (optional)
GPU_UTILS_AVAILABLE = False
try:
    from utils.gpu_utils import (
        detect_gpu, 
        print_gpu_status, 
        log_device_config,
        get_device_for_whisper,
        get_device_for_classifier
    )
    GPU_UTILS_AVAILABLE = True
except ImportError:
    pass


class PhantomKey:
    """
    Main orchestrator for PhantomKey v6.0.
    
    Wires together:
    - GhostHand: Keyboard interception and elastic substitution
    - StealthPerception: Screen capture and evidence management
    - ContextBrain: AI integration and context management
    - ControlProtocol: Hotkeys and mouse interrupt handling
    - ErrorCorrector: Error detection and correction pipeline
    
    Workflow:
    1. User presses Ctrl+Alt+[ to capture screenshots (evidence)
    2. User presses Ctrl+Alt+] to deploy:
       - GhostHand pauses
       - Screenshots sent to Azure OpenAI with vision
       - AI generates code
       - Code loaded into GhostHand buffer
       - GhostHand resumes
    3. User types any keys → buffer content appears instead
    4. Mouse click pauses GhostHand for manual typing
    5. Ctrl+Alt+] resumes with new/continued solution
    6. Ctrl+Alt+\\ extracts code, analyzes errors, and applies fixes
    7. Ctrl+Shift+K kills everything
    """
    
    def __init__(self, debug: bool = False, selenium_driver=None, use_dual_llm: bool = False, audio: bool = False):
        """
        Initialize PhantomKey.
        
        Args:
            debug: Enable debug mode (verbose logging)
            selenium_driver: Optional Selenium WebDriver for web IDE cursor extraction
            use_dual_llm: If True, use dual-LLM architecture (4o vision + 5.2-chat coding)
            audio: Enable real-time audio instruction capture
        """
        self.debug = debug
        self._running = False
        self._shutdown_event = threading.Event()
        self.selenium_driver = selenium_driver
        self.use_dual_llm = use_dual_llm
        
        # Timestamp of first screenshot capture (for audio context)
        # Used to get the last 20 seconds of audio when deploying
        self._first_capture_timestamp: float = None
        
        # Initialize components
        print("\n" + "="*50)
        print("🔧 Initializing PhantomKey v6.0")
        print("="*50)
        
        # 1. AI Client (from environment)
        print("\n[1/6] Initializing AI Client...")
        try:
            self.ai_client = AIClient()
            print("  ✓ Azure OpenAI client ready")
        except Exception as e:
            print(f"  ✗ Failed to initialize AI client: {e}")
            print("\n⚠ Make sure your .env file is configured correctly:")
            print("   AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/")
            print("   AZURE_OPENAI_API_KEY=your-api-key")
            print("   AZURE_OPENAI_DEPLOYMENT=your-deployment-name")
            raise
        
        # 2. Ghost Hand (keyboard interception)
        print("\n[2/6] Initializing Ghost Hand...")
        self.ghost_hand = GhostHand()
        print("  ✓ Ghost Hand ready")
        
        # 3. Stealth Perception (screen capture)
        print("\n[3/6] Initializing Stealth Perception...")
        self.perception = StealthPerception()
        print("  ✓ Stealth Perception ready")
        
        # 4. Context Brain (AI integration)
        print("\n[4/6] Initializing Context Brain...")
        self.brain = ContextBrain(
            ai_client=self.ai_client if not self.use_dual_llm else None,
            selenium_driver=self.selenium_driver,
            use_dual_llm=self.use_dual_llm,
            debug=self.debug
        )
        if self.use_dual_llm:
            print("  ✓ Context Brain ready (DUAL-LLM mode: 4o + 5.2-chat)")
        else:
            print("  ✓ Context Brain ready (Single-LLM mode)")
        
        if self.selenium_driver:
            print("  ✓ Web IDE cursor extraction enabled (Selenium active)")
        else:
            print("  ℹ Web IDE cursor extraction disabled (no Selenium driver)")
        
        # 5. Control Protocol (hotkeys + mouse)
        print("\n[5/6] Initializing Control Protocol...")
        self.control = ControlProtocol()
        self._wire_control_handlers()
        print("  ✓ Control Protocol ready")
        
        # 6. Error Corrector (error correction pipeline)
        print("\n[6/6] Initializing Error Corrector...")
        # Create separate AI client for error correction with GPT-5.2 Chat model
        error_endpoint = os.getenv("AZURE_OPENAI_ENDPOINT_ERROR")
        error_key = os.getenv("AZURE_OPENAI_API_KEY_ERROR")
        error_deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT_ERROR")
        error_api_version = os.getenv("AZURE_OPENAI_API_VERSION_ERROR", "2024-12-01-preview")
        
        if error_endpoint and error_key and error_deployment:
            error_ai_client = AIClient(
                endpoint=error_endpoint,
                api_key=error_key,
                deployment_name=error_deployment,
                api_version=error_api_version
            )
            print("  ✓ Using dedicated GPT-5.2 Chat model for error correction")
        else:
            # Fallback to main AI client if error-specific env vars not set
            error_ai_client = self.ai_client
            print("  ℹ Using main AI client for error correction")
        
        self.error_corrector = ErrorCorrector(
            ai_client=error_ai_client,
            port=9222,
            countdown=3,
            ghost_hand=self.ghost_hand,
            selenium_driver=self.selenium_driver,
            debug=self.debug
        )
        print("  ✓ Error Corrector ready")
        if self.selenium_driver:
            print("  ✓ Cursor teleportation enabled (Selenium active)")
        else:
            print("  ℹ Cursor teleportation disabled (using key navigation fallback)")
        
        # 7. Audio Processing (optional, enabled with --audio flag)
        self.audio_capture = None
        self.audio_processor = None
        self.local_whisper = None
        self.classifier = None
        
        if AUDIO_AVAILABLE and audio:
            print("\n[7/7] Initializing Audio Processing...")
            
            # Get device configuration
            if GPU_UTILS_AVAILABLE:
                whisper_device, whisper_compute = get_device_for_whisper()
                classifier_device = get_device_for_classifier()
                print_gpu_status(show_details=True)
            else:
                whisper_device = "cpu"
                whisper_compute = "int8"
                classifier_device = "cpu"
                print("  ℹ GPU utilities not loaded, using CPU")
            
            try:
                self.local_whisper = LocalWhisper(
                    model_size=AUDIO_WHISPER_MODEL,
                    device=whisper_device,
                    compute_type=whisper_compute,
                    buffer_duration=AUDIO_WHISPER_BUFFER
                )
                print(f"  ✓ Whisper: {AUDIO_WHISPER_MODEL} on {whisper_device} ({whisper_compute})")
                
                # Use DistilBERT classifier (auto device detection)
                self.classifier = DistilBERTClassifier(device=classifier_device)
                print(f"  📦 Preloading DistilBERT classifier (target: {classifier_device})...")
                self.classifier.load_model()  # Preload at startup
                
                self.audio_processor = AudioProcessor(
                    local_whisper=self.local_whisper,
                    classifier=self.classifier,
                    on_coding_instruction=self._on_audio_instruction,
                    transcription_interval=AUDIO_TRANSCRIPTION_INTERVAL,
                    grace_timer=AUDIO_GRACE_TIMER,
                    pause_threshold=AUDIO_PAUSE_THRESHOLD,
                    debug=self.debug,
                    groq_api_key=os.getenv("GROQ_API_KEY")  # Fast final validation
                )
                
                self.audio_capture = LoopbackAudioCapture(
                    window_duration=AUDIO_CHUNK_DURATION,
                    energy_threshold=AUDIO_ENERGY_THRESHOLD,
                    on_audio_window=self.audio_processor.on_audio_window
                )
                
                print("  ✓ Audio Processing ready (heuristics + Groq final check)")
            except Exception as e:
                print(f"  ⚠ Audio init failed: {e}")
                self.audio_capture = None
                self.audio_processor = None
        elif audio and not AUDIO_AVAILABLE:
            print("\n[7/7] Audio Processing")
            print("  ⚠ Audio dependencies not installed")
            print("  Install with: pip install faster-whisper soundcard numpy")
        
        # Setup cleanup
        self.cleanup = get_cleanup()
        self.cleanup.register_component(self.control)
        self.cleanup.register_component(self.ghost_hand)
        
        print("\n" + "="*50)
        print("✓ PhantomKey initialization complete")
        print("="*50)
    
    def _wire_control_handlers(self) -> None:
        """Wire up control protocol handlers."""
        self.control.set_capture_handler(self._on_capture)
        self.control.set_deploy_handler(self._on_deploy)
        self.control.set_kill_handler(self._on_kill)
        self.control.set_interrupt_handler(self._on_interrupt)
        self.control.set_error_correct_handler(self._handle_error_correct)
        
        # Register screenshot and deploy as PRIORITY hotkeys in GhostHand
        # This ensures they're detected at the low-level keyboard hook,
        # bypassing any potential delays from RegisterHotKey or audio processing
        from config import VK_OEM_4, VK_OEM_6
        
        # VK_OEM_4 = 0xDB = '[' key (screenshot)
        self.ghost_hand.register_priority_hotkey(
            ctrl=True, alt=True, shift=False,
            vk_code=VK_OEM_4,
            callback=self._on_capture
        )
        
        # VK_OEM_6 = 0xDD = ']' key (deploy)
        self.ghost_hand.register_priority_hotkey(
            ctrl=True, alt=True, shift=False,
            vk_code=VK_OEM_6,
            callback=self._on_deploy
        )
        
        print("  ✓ Priority hotkeys registered (Ctrl+Alt+[ and Ctrl+Alt+])")
    
    def _on_capture(self) -> None:
        """Handler for Ctrl+Alt+[: Capture screenshot."""
        try:
            # CRITICAL: Pause audio processing IMMEDIATELY to prevent classification
            # from blocking or interfering with the screenshot hotkey
            # This ensures Ctrl+Alt+[ always takes priority over audio classification
            audio_was_running = False
            if self.audio_processor and self.audio_processor.is_running():
                audio_was_running = True
                self.audio_processor.pause()
                if self.debug:
                    print("  ⏸ Audio paused for capture")
            
            # Record timestamp of first screenshot (for audio context)
            # We capture audio from 20 seconds before the first screenshot
            if self.perception.get_evidence_count() == 0:
                self._first_capture_timestamp = time.time()
                if self.debug:
                    print(f"  ⏱ First capture timestamp recorded")
            
            self.perception.add_evidence()
            count = self.perception.get_evidence_count()
            print(f"📸 Screenshot captured! Evidence stack: {count}")
            
            # Resume audio processing after capture (but keep audio history intact)
            if audio_was_running and self.audio_processor:
                self.audio_processor.resume()
                if self.debug:
                    print("  ▶ Audio resumed after capture")
        except Exception as e:
            print(f"⚠ Capture error: {e}")
            # Ensure audio is resumed even on error
            if self.audio_processor:
                try:
                    self.audio_processor.resume()
                except:
                    pass
    
    def _on_deploy(self) -> None:
        """
        Handler for Ctrl+Alt+]: Deploy AI solution with context-aware logic.
        
        CASE A (Resume Only): If evidence stack is EMPTY:
            - User has NOT requested a new solution (didn't press Ctrl+Alt+[)
            - Simply resume GhostHand to continue typing existing solution
            
        CASE B (Regenerate): If evidence stack HAS ITEMS:
            - User manually added new context (pressed Ctrl+Alt+[) while paused
            - Pause hand, grab evidence, call AI, load NEW solution, resume
            - Also retrieves last 20 seconds of audio context (if available)
        """
        # Check if evidence stack has new screenshots
        has_new_evidence = self.perception.has_evidence()
        
        # CASE A: No new evidence - just resume typing existing solution
        if not has_new_evidence:
            print("▶ Ctrl+Alt+]: Resuming existing solution (no new evidence)")
            self.ghost_hand.resume()
            
            # Resume audio detection
            if self.audio_processor:
                self.audio_processor.resume()
            if self.audio_capture:
                self.audio_capture.resume()
            
            print("▶ Ghost Hand resumed")
            print("▶ Audio detection re-enabled")
            return
        
        # CASE B: New evidence exists - regenerate solution with AI
        print("🔄 Ctrl+Alt+]: New evidence detected - regenerating solution...")
        
        try:
            # 1. Pause GhostHand during AI processing
            self.ghost_hand.pause()
            print("⏸ Ghost Hand paused for deployment")
            
            # 2. Reset the eraser state - we're getting a FRESH solution
            # This prevents the SmartEraser from trying to diff against old code
            self.ghost_hand.eraser.reset()
            self.ghost_hand.buffer.clear()
            
            # 3. Get evidence images (flushes the stack)
            images = self.perception.deploy_evidence(capture_on_deploy=False)
            print(f"📷 Deploying with {len(images)} screenshot(s)")
            
            # 4. Get current ghost state (what's been typed) - for logging only now
            ghost_state = self.ghost_hand.eraser.current_code
            if ghost_state:
                print(f"📝 Current code context: {len(ghost_state)} chars")
            
            # 5. Get audio context from last 20 seconds (if audio is enabled)
            # This captures any verbal hints the user may have said before/during screenshots
            audio_hint_context = None
            if self.audio_processor and self._first_capture_timestamp:
                # Get transcript from 20 seconds before the first screenshot
                since_time = self._first_capture_timestamp - 20.0  # 20 seconds before first SS
                audio_hint_context = self.audio_processor.get_recent_transcript(since_timestamp=since_time)
                if audio_hint_context:
                    print(f"🎤 Audio context captured: \"{audio_hint_context[:80]}{'...' if len(audio_hint_context) > 80 else ''}\"")
            
            # Reset the first capture timestamp for next deployment cycle
            self._first_capture_timestamp = None
            
            # 6. Process with AI
            print("🤖 Sending to Azure OpenAI...")
            start_time = time.time()
            
            code = self.brain.process_evidence(
                images=images,
                audio_context=audio_hint_context,  # Pass audio context for hints
                instruction=None     # Let AI figure it out from screenshots
            )
            
            elapsed = time.time() - start_time
            print(f"⏱ AI response received in {elapsed:.1f}s")
            
            # 7. Load solution if we got code
            if code and code.strip():
                self.ghost_hand.load_solution(code)
                
                # Get buffer info
                remaining = len(self.ghost_hand.buffer.get_remaining())
                print(f"✅ Solution loaded: {remaining} chars to type")
                print("   Start typing any keys to inject the code!")
            else:
                print("⚠ AI returned empty response")
            
        except Exception as e:
            print(f"⚠ Deployment error: {e}")
            if self.debug:
                import traceback
                traceback.print_exc()
        
        finally:
            # 8. Resume GhostHand
            self.ghost_hand.resume()
            print("▶ Ghost Hand resumed")
            
            # 8. Resume audio detection
            if self.audio_processor:
                self.audio_processor.resume()
            if self.audio_capture:
                self.audio_capture.resume()
                print("▶ Audio detection re-enabled")
    
    def _on_interrupt(self) -> None:
        """Handler for mouse click: Pause for manual typing and disable audio."""
        self.ghost_hand.pause()
        
        # Pause audio detection
        if self.audio_processor:
            self.audio_processor.pause()
        if self.audio_capture:
            self.audio_capture.pause()
        
        print("🖱 Mouse click detected - Ghost Hand paused")
        print("   🎤 Audio detection disabled")
        print("   Type manually, then press Ctrl+Alt+] to resume with AI")
    
    def _handle_error_correct(self) -> None:
        """Handle Ctrl+Alt+\\ - Run error correction pipeline."""
        print("\n🔧 Error correction triggered!")
        try:
            result = self.error_corrector.run()
            print(f"\n{'✓' if result.success else '✗'} {result.message}")
        except Exception as e:
            print(f"\n✗ Error correction failed: {e}")
            if self.debug:
                import traceback
                traceback.print_exc()
    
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
            
            # Reset for fresh solution
            self.ghost_hand.eraser.reset()
            self.ghost_hand.buffer.clear()
            
            # ========================================
            # AUDIO-ONLY: Skip Stage 1, go directly to Stage 2
            # ========================================
            print("🤖 Processing with AI (Audio-Only Mode)...")
            start_time = time.time()
            
            # Use brain.process_audio_only() - skips vision, goes straight to Stage 2
            code = self.brain.process_audio_only(transcribed_text)
            
            print(f"⏱ AI response: {time.time() - start_time:.1f}s")
            
            if code and code.strip():
                self.ghost_hand.load_solution(code)
                print(f"✅ Solution loaded: {len(self.ghost_hand.buffer.get_remaining())} chars")
            else:
                print("⚠ AI returned empty response")
        
        except Exception as e:
            print(f"⚠ Audio instruction error: {e}")
            if self.debug:
                import traceback
                traceback.print_exc()
        
        finally:
            self.ghost_hand.resume()
            if self.audio_capture:
                self.audio_capture.resume()
            if self.audio_processor:
                self.audio_processor.resume()
    
    def _on_kill(self) -> None:
        """Handler for Ctrl+Shift+K: Kill switch."""
        print("\n💀 KILL SWITCH ACTIVATED!")
        self._running = False
        self._shutdown_event.set()
        
        # Stop audio components
        if self.audio_capture:
            self.audio_capture.stop()
        if self.audio_processor:
            self.audio_processor.stop()
        
        # Execute cleanup
        self.cleanup.execute_no_exit()
    
    def start(self) -> None:
        """Start PhantomKey."""
        if self._running:
            return
        
        self._running = True
        self._shutdown_event.clear()
        
        print("\n" + "="*50)
        print("🚀 STARTING PHANTOMKEY")
        print("="*50)
        
        # Start Ghost Hand (keyboard hook)
        # Start it PAUSED so it doesn't interfere until Ctrl+Alt+] is pressed
        self.ghost_hand.pause()  # Start paused
        self.ghost_hand.start()
        print("✓ Ghost Hand started (paused until first Ctrl+Alt+])")
        
        # Start Control Protocol (hotkeys + mouse)
        if self.control.start():
            print("✓ Control Protocol started")
        else:
            print("⚠ Control Protocol failed to start")
            return
        
        # Start Audio Processing (if enabled)
        if self.audio_capture:
            self.audio_capture.start()
        if self.audio_processor:
            self.audio_processor.start()
            print("✓ Audio capture started")
        
        print("\n" + "="*50)
        print("✅ PHANTOMKEY IS NOW ACTIVE")
        print("="*50)
        print("\nControls:")
        print("  Ctrl+Alt+[    → Capture screenshot")
        print("  Ctrl+Alt+]    → Deploy AI solution (resumes audio)")
        print("  Ctrl+Alt+\\    → Error correction (extract → analyze → fix)")
        print("  Mouse Click   → Pause for manual typing (disables audio)")
        if self.audio_capture and self.audio_processor:
            print("  🎤 Voice       → Say coding commands (continuous)")
        print("  Ctrl+Shift+K  → Kill switch (exit)")
        print("\n" + "="*50)
        print("Waiting for commands... (Press Ctrl+Shift+K to exit)")
        print("="*50 + "\n")
    
    def wait(self) -> None:
        """Wait for shutdown signal."""
        try:
            while self._running and not self._shutdown_event.is_set():
                self._shutdown_event.wait(timeout=0.5)
        except KeyboardInterrupt:
            print("\n\n⚠ Keyboard interrupt detected")
            self._on_kill()
    
    def stop(self) -> None:
        """Stop PhantomKey gracefully."""
        if not self._running:
            return
        
        self._running = False
        self._shutdown_event.set()
        
        print("\n[PhantomKey] Stopping...")
        
        # Stop control protocol
        self.control.stop()
        
        # Stop ghost hand
        self.ghost_hand.stop()
        
        print("[PhantomKey] Stopped")


def main():
    """Main entry point."""
    # Parse command line arguments
    parser = argparse.ArgumentParser(
        description="PhantomKey v6.0 - AI-powered coding assistant"
    )
    parser.add_argument(
        '--debug',
        action='store_true',
        help='Enable debug mode (verbose logging)'
    )
    parser.add_argument(
        '--test-api',
        action='store_true',
        help='Test Azure OpenAI API connection and exit'
    )
    parser.add_argument(
        '--selenium',
        action='store_true',
        help='Enable web IDE cursor extraction (requires Chrome with --remote-debugging-port=9222)'
    )
    parser.add_argument(
        '--selenium-port',
        type=int,
        default=9222,
        help='Chrome remote debugging port (default: 9222)'
    )
    parser.add_argument(
        '--dual-llm',
        action='store_true',
        help='Use dual LLM setup (4o for vision, 5.2-chat for coding)'
    )
    parser.add_argument(
        '--audio',
        action='store_true',
        help='Enable real-time audio instruction capture'
    )
    parser.add_argument(
        '--gpu',
        action='store_true',
        help='Force GPU acceleration for audio models (requires CUDA)'
    )
    parser.add_argument(
        '--cpu',
        action='store_true',
        help='Force CPU mode for audio models (disable GPU)'
    )
    
    args = parser.parse_args()
    
    # Note: --gpu and --cpu flags are handled early (before config import)
    # See _parse_gpu_flags_early() at top of file
    
    # Test API mode
    if args.test_api:
        print("Testing Azure OpenAI API connection...")
        try:
            client = AIClient()
            if client.test_connection():
                print("✓ API connection successful!")
                sys.exit(0)
            else:
                print("✗ API connection failed!")
                sys.exit(1)
        except Exception as e:
            print(f"✗ Error: {e}")
            sys.exit(1)
    
    # Normal startup
    print("\n" + "="*60)
    print("  ██████╗ ██╗  ██╗ █████╗ ███╗   ██╗████████╗ ██████╗ ███╗   ███╗")
    print("  ██╔══██╗██║  ██║██╔══██╗████╗  ██║╚══██╔══╝██╔═══██╗████╗ ████║")
    print("  ██████╔╝███████║███████║██╔██╗ ██║   ██║   ██║   ██║██╔████╔██║")
    print("  ██╔═══╝ ██╔══██║██╔══██║██║╚██╗██║   ██║   ██║   ██║██║╚██╔╝██║")
    print("  ██║     ██║  ██║██║  ██║██║ ╚████║   ██║   ╚██████╔╝██║ ╚═╝ ██║")
    print("  ╚═╝     ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝  ╚═══╝   ╚═╝    ╚═════╝ ╚═╝     ╚═╝")
    print("                         ██╗  ██╗███████╗██╗   ██╗")
    print("                         ██║ ██╔╝██╔════╝╚██╗ ██╔╝")
    print("                         █████╔╝ █████╗   ╚████╔╝ ")
    print("                         ██╔═██╗ ██╔══╝    ╚██╔╝  ")
    print("                         ██║  ██╗███████╗   ██║   ")
    print("                         ╚═╝  ╚═╝╚══════╝   ╚═╝   ")
    print("                              v6.0 MVP")
    print("="*60 + "\n")
    
    # Setup Selenium driver if requested
    selenium_driver = None
    if args.selenium:
        try:
            from utils.cursor_extractor import create_selenium_driver
            print("🌐 Setting up Selenium for web IDE cursor extraction...")
            print(f"   Connecting to Chrome on port {args.selenium_port}")
            print("   Make sure Chrome is running with: chrome.exe --remote-debugging-port=9222")
            selenium_driver = create_selenium_driver(attach_to_existing=True, debug_port=args.selenium_port)
            if selenium_driver:
                print("   ✓ Selenium driver connected")
            else:
                print("   ⚠ Could not connect to Chrome - continuing without cursor extraction")
        except Exception as e:
            print(f"   ⚠ Selenium setup failed: {e}")
            print("   Continuing without web IDE cursor extraction...")
    
    try:
        # Create and start PhantomKey
        phantom = PhantomKey(
            debug=args.debug,
            selenium_driver=selenium_driver,
            use_dual_llm=args.dual_llm,
            audio=args.audio
        )
        phantom.start()
        phantom.wait()
        
    except KeyboardInterrupt:
        print("\n\n⚠ Interrupted by user")
    
    except Exception as e:
        print(f"\n✗ Fatal error: {e}")
        if args.debug:
            import traceback
            traceback.print_exc()
        sys.exit(1)
    
    finally:
        # Cleanup Selenium if it was used
        if selenium_driver:
            try:
                print("\n[Cleanup] Closing Selenium driver...")
                selenium_driver.quit()
            except:
                pass
        
        print("\n👋 PhantomKey exited")


if __name__ == "__main__":
    main()
