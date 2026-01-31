"""
Writing Mode Launcher

Main entry point for Writing Mode.
Initializes all components and starts the writing assistant.
"""

import sys
import os
import threading
import time
from typing import Optional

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
    
    Initializes and coordinates all writing mode components:
    - Screenshot context capture (Ctrl+Alt+[)
    - Intent tracker
    - Selection context listener
    - Style upload dialog
    """
    
    def __init__(self):
        self.state = state
        self.config = config
        self._shutdown_event = threading.Event()
        self._threads: list = []
        
        # Component references (initialized lazily)
        self._screenshot_context = None
        self._selection_context = None
        self._intent_tracker = None
        self._keyboard_listener = None
        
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
            return  # Don't capture while dialog is open
            
        print("📸 Capturing context...")
        try:
            from writing_mode.context.screenshot_context import capture_screenshot_context
            context = capture_screenshot_context()
            if context:
                self.state.screenshot_context = context
                self._show_toast("Context captured!")
            else:
                self._show_toast("Failed to capture context")
        except ImportError:
            print("   Screenshot context module not available yet")
        except Exception as e:
            print(f"   Error: {e}")
    
    def _on_quit_hotkey(self):
        """Handle quit hotkey."""
        print("\n👋 Shutting down Writing Mode...")
        self.shutdown()
    
    def _show_toast(self, message: str):
        """Show a toast notification."""
        try:
            from writing_mode.ui.toast import show_toast
            show_toast(message, duration_ms=self.config.TOAST_DURATION_MS)
        except ImportError:
            print(f"   Toast: {message}")
        except Exception as e:
            print(f"   [{message}]")
    
    def _on_intent_complete(self, signal):
        """Handle intent completion - show tone dialog."""
        try:
            from writing_mode.ui.tone_dialog import ToneDialog
            from writing_mode.engine.writer_engine import WriterEngine
            
            # Show tone dialog
            dialog = ToneDialog(self.state, self.config)
            
            def on_tone_selected(tone: str, custom_tone):
                # Generate and insert text
                try:
                    engine = WriterEngine(self.state, self.config)
                    success = engine.generate_and_insert(
                        intent=signal.intent_text,
                        tone=tone,
                        custom_tone=custom_tone
                    )
                    if success:
                        self._show_toast("Text generated!")
                    else:
                        self._show_toast("Generation failed")
                except Exception as e:
                    print(f"Generation error: {e}")
                    self._show_toast("Error generating text")
            
            dialog.set_on_select(on_tone_selected)
            
            # Show dialog in separate thread to not block
            threading.Thread(
                target=lambda: dialog.show(signal.intent_text),
                daemon=True
            ).start()
            
        except Exception as e:
            print(f"Error showing tone dialog: {e}")
    
    def _on_full_selection(self, selection):
        """Handle full AI text selection - show tone dialog for regeneration."""
        try:
            from writing_mode.ui.tone_dialog import ToneDialog
            
            dialog = ToneDialog(self.state, self.config)
            threading.Thread(
                target=lambda: dialog.show("Regenerate this text"),
                daemon=True
            ).start()
        except Exception as e:
            print(f"Error showing tone dialog: {e}")
    
    def _on_partial_selection(self, selection):
        """Handle partial AI text selection - show improve dialog."""
        try:
            from writing_mode.ui.improve_dialog import ImproveDialog
            from writing_mode.engine.writer_engine import WriterEngine
            
            dialog = ImproveDialog(self.state, self.config)
            
            def on_improve_selected(improvement: str, custom_instruction, selected_text):
                try:
                    engine = WriterEngine(self.state, self.config)
                    success = engine.improve_and_replace(
                        text=selected_text,
                        improvement=improvement,
                        custom_instruction=custom_instruction
                    )
                    if success:
                        self._show_toast("Text improved!")
                    else:
                        self._show_toast("Improvement failed")
                except Exception as e:
                    print(f"Improvement error: {e}")
                    self._show_toast("Error improving text")
            
            dialog.set_on_select(on_improve_selected)
            
            threading.Thread(
                target=lambda: dialog.show(selection.text),
                daemon=True
            ).start()
            
        except Exception as e:
            print(f"Error showing improve dialog: {e}")
    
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
            
        except ImportError:
            print("ℹ️  Intent tracker not available yet")
        except Exception as e:
            print(f"⚠️  Error starting intent tracker: {e}")
    
    def _start_selection_listener(self):
        """Start the selection context listener."""
        try:
            from writing_mode.context.selection_context import SelectionContextListener
            self._selection_context = SelectionContextListener(self.state)
            
            # Wire up callbacks
            self._selection_context.set_full_selection_callback(self._on_full_selection)
            self._selection_context.set_partial_selection_callback(self._on_partial_selection)
            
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
        """Start Writing Mode."""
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
        print("   Start typing in any text field...")
        print("   Press Ctrl+Alt+Q to quit.")
        print()
    
    def run(self):
        """Start Writing Mode and block until shutdown."""
        self.start()
        
        try:
            # Keep running until shutdown
            while not self._shutdown_event.is_set():
                time.sleep(0.5)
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
