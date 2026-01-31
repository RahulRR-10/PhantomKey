"""
Writing Mode Launcher

Main entry point for Writing Mode.
Uses a queue-based approach to show Tkinter dialogs from the main thread.
"""

import sys
import os
import threading
import time
import queue
from typing import Optional, Callable

# Ensure writing_mode package is importable
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(current_dir)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from writing_mode.state import state, WritingState
from writing_mode.config import config, WritingConfig


class WritingModeLauncher:
    """
    Main launcher for Writing Mode.
    
    Uses a dialog queue to safely show Tkinter dialogs from the main thread
    while hotkey callbacks run in background threads.
    """
    
    def __init__(self):
        self.state = state
        self.config = config
        self._shutdown_event = threading.Event()
        self._threads: list = []
        
        # Dialog queue - main thread polls this to show dialogs
        self._dialog_queue = queue.Queue()
        
        # Component references
        self._intent_tracker = None
        self._selection_context = None
        
    def _print_banner(self):
        """Print startup banner."""
        print()
        print("╔" + "═" * 48 + "╗")
        print("║" + " " * 12 + "PhantomKey Writing Mode" + " " * 13 + "║")
        print("╠" + "═" * 48 + "╣")
        print("║  Hotkeys:                                      ║")
        print("║    Ctrl+Alt+[  - Capture screenshot context    ║")
        print("║    Ctrl+Alt+Q  - Quit Writing Mode             ║")
        print("╚" + "═" * 48 + "╝")
        print()
    
    def _validate_config(self) -> bool:
        """Validate configuration before starting."""
        if not self.config.validate():
            print("⚠️  Warning: Some configuration is missing.")
            print("   Writing Mode will run with limited functionality.")
            return False
        return True
    
    def _show_style_upload_dialog(self):
        """Show optional style upload dialog on startup."""
        try:
            from writing_mode.ui.style_upload import show_style_upload_dialog
            show_style_upload_dialog()
        except ImportError:
            print("ℹ️  Style upload dialog not available yet.")
        except Exception as e:
            print(f"⚠️  Error showing style upload dialog: {e}")
    
    def _setup_hotkeys(self):
        """Register global hotkeys for Writing Mode."""
        try:
            import keyboard
            
            # Screenshot capture hotkey
            keyboard.add_hotkey(
                self.config.SCREENSHOT_HOTKEY,
                self._on_screenshot_hotkey,
                suppress=True
            )
            print(f"✓ Registered hotkey: {self.config.SCREENSHOT_HOTKEY} (Screenshot)")
            
            # Quit hotkey
            keyboard.add_hotkey(
                "ctrl+alt+q",
                self._on_quit_hotkey,
                suppress=True
            )
            print("✓ Registered hotkey: Ctrl+Alt+Q (Quit)")
            
            return True
            
        except ImportError:
            print("⚠️  'keyboard' module not found. Hotkeys disabled.")
            print("   Install with: pip install keyboard")
            return False
        except Exception as e:
            print(f"⚠️  Error setting up hotkeys: {e}")
            return False
    
    def _on_screenshot_hotkey(self):
        """Handle screenshot capture hotkey."""
        if self.state.dialog_visible:
            return
            
        print("📸 Capturing context...")
        try:
            from writing_mode.context.screenshot_context import capture_screenshot_context
            context = capture_screenshot_context()
            if context:
                self.state.screenshot_context = context
                print(f"   ✓ Context captured! ({len(context.image_b64)} chars)")
            else:
                print("   ✗ Failed to capture context")
        except Exception as e:
            print(f"   Error: {e}")
    
    def _on_quit_hotkey(self):
        """Handle quit hotkey."""
        print("\n👋 Shutting down Writing Mode...")
        self._shutdown_event.set()
    
    def _queue_tone_dialog(self, intent_text: str):
        """Queue a tone dialog to be shown on the main thread."""
        self._dialog_queue.put(("tone", intent_text))
    
    def _queue_improve_dialog(self, selected_text: str):
        """Queue an improve dialog to be shown on the main thread."""
        self._dialog_queue.put(("improve", selected_text))
    
    def _process_dialog_queue(self):
        """Process any pending dialog requests (called from main thread)."""
        try:
            dialog_type, data = self._dialog_queue.get_nowait()
            
            if dialog_type == "tone":
                self._show_tone_dialog(data)
            elif dialog_type == "improve":
                self._show_improve_dialog(data)
                
        except queue.Empty:
            pass
        except Exception as e:
            print(f"Dialog error: {e}")
    
    def _show_tone_dialog(self, intent_text: str):
        """Show tone selection dialog (must be called from main thread)."""
        try:
            from writing_mode.ui.tone_dialog import ToneDialog
            
            self.state.dialog_visible = True
            dialog = ToneDialog(self.state, self.config)
            
            result = dialog.show(intent_text)
            
            self.state.dialog_visible = False
            
            if result:
                tone, custom_tone = result
                print(f"   Selected tone: {tone}")
                
                # Generate and insert text
                self._generate_text(intent_text, tone, custom_tone)
                
        except Exception as e:
            print(f"Tone dialog error: {e}")
            self.state.dialog_visible = False
    
    def _show_improve_dialog(self, selected_text: str):
        """Show improvement dialog (must be called from main thread)."""
        try:
            from writing_mode.ui.improve_dialog import ImproveDialog
            
            self.state.dialog_visible = True
            dialog = ImproveDialog(self.state, self.config)
            
            result = dialog.show(selected_text)
            
            self.state.dialog_visible = False
            
            if result:
                improvement, custom = result
                print(f"   Selected improvement: {improvement}")
                # Improve text
                self._improve_text(selected_text, improvement, custom)
                
        except Exception as e:
            print(f"Improve dialog error: {e}")
            self.state.dialog_visible = False
    
    def _generate_text(self, intent: str, tone: str, custom_tone: Optional[str] = None):
        """Generate and insert AI text."""
        try:
            from writing_mode.engine.writer_engine import WriterEngine
            
            print(f"   🤖 Generating text with tone: {tone}...")
            engine = WriterEngine(self.state, self.config)
            success = engine.generate_and_insert(
                intent=intent,
                tone=tone,
                custom_tone=custom_tone
            )
            
            if success:
                print("   ✓ Text generated and inserted!")
            else:
                print("   ✗ Generation failed")
                
        except Exception as e:
            print(f"   Generation error: {e}")
    
    def _improve_text(self, text: str, improvement: str, custom: Optional[str] = None):
        """Improve and replace selected text."""
        try:
            from writing_mode.engine.writer_engine import WriterEngine
            
            print(f"   🤖 Improving text: {improvement}...")
            engine = WriterEngine(self.state, self.config)
            success = engine.improve_and_replace(
                text=text,
                improvement=improvement,
                custom_instruction=custom
            )
            
            if success:
                print("   ✓ Text improved!")
            else:
                print("   ✗ Improvement failed")
                
        except Exception as e:
            print(f"   Improvement error: {e}")
    
    def _on_intent_complete(self, signal):
        """Handle intent completion from tracker thread."""
        print(f"\n🎯 Intent detected: '{signal.intent_text}'")
        # Queue dialog to be shown on main thread
        self._queue_tone_dialog(signal.intent_text)
    
    def _start_intent_tracker(self):
        """Start the intent tracking background thread."""
        try:
            from writing_mode.engine.intent_tracker import IntentTracker
            
            self._intent_tracker = IntentTracker(
                self.state, 
                self.config,
                on_intent_complete=self._on_intent_complete
            )
            
            def run_tracker():
                self._intent_tracker.start()
                while not self._shutdown_event.is_set():
                    time.sleep(0.1)
                self._intent_tracker.stop()
            
            thread = threading.Thread(target=run_tracker, daemon=True)
            thread.start()
            self._threads.append(thread)
            print("✓ Intent tracker started")
            
        except ImportError as e:
            print(f"ℹ️  Intent tracker not available: {e}")
        except Exception as e:
            print(f"⚠️  Error starting intent tracker: {e}")
    
    def _start_selection_listener(self):
        """Start the selection context listener."""
        try:
            from writing_mode.context.selection_context import SelectionContextListener
            self._selection_context = SelectionContextListener(self.state)
            
            def run_listener():
                self._selection_context.start()
                while not self._shutdown_event.is_set():
                    time.sleep(0.1)
                self._selection_context.stop()
            
            thread = threading.Thread(target=run_listener, daemon=True)
            thread.start()
            self._threads.append(thread)
            print("✓ Selection listener started")
            
        except ImportError:
            print("ℹ️  Selection listener not available yet")
        except Exception as e:
            print(f"⚠️  Error starting selection listener: {e}")
    
    def start(self):
        """Start Writing Mode (non-blocking)."""
        self._print_banner()
        
        # Validate configuration
        self._validate_config()
        
        # Mark as active
        self.state.is_active = True
        
        # Setup hotkeys
        if not self._setup_hotkeys():
            print("\n⚠️  Running without hotkey support.")
        
        # Show optional style upload dialog
        self._show_style_upload_dialog()
        
        # Start background services
        self._start_intent_tracker()
        self._start_selection_listener()
        
        print()
        print("✅ Writing Mode is ready!")
        print("   Type your intent and press Enter to see the tone dialog.")
        print("   Press Ctrl+Alt+Q to quit.")
        print()
    
    def run(self):
        """Start Writing Mode and block until shutdown (main loop)."""
        self.start()
        
        try:
            # Main loop - polls dialog queue and processes requests
            while not self._shutdown_event.is_set():
                # Process any pending dialogs (runs on main thread)
                self._process_dialog_queue()
                time.sleep(0.1)
                
        except KeyboardInterrupt:
            print("\n\n⚠️  Interrupted by user")
        finally:
            self.shutdown()
    
    def shutdown(self):
        """Gracefully shutdown Writing Mode."""
        print("Cleaning up...")
        
        # Signal all threads to stop
        self._shutdown_event.set()
        
        # Mark as inactive
        self.state.is_active = False
        
        # Unhook keyboard
        try:
            import keyboard
            keyboard.unhook_all()
        except:
            pass
        
        # Wait for threads
        for thread in self._threads:
            thread.join(timeout=1.0)
        
        print("✅ Writing Mode stopped.")


def launch_writing_mode():
    """
    Launch Writing Mode.
    
    This is the main entry point called from app.py.
    """
    launcher = WritingModeLauncher()
    launcher.run()


# For direct execution
if __name__ == "__main__":
    launch_writing_mode()
