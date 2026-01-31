"""
Intent Tracker

Monitors keyboard input to detect user intent for text generation.
Uses deterministic signals: Enter key, punctuation, and typing pauses.
"""

import time
import threading
from typing import Optional, Callable, List
from dataclasses import dataclass, field
from collections import deque


@dataclass
class IntentSignal:
    """Represents an intent completion signal."""
    signal_type: str  # "enter", "punctuation", "pause", "manual"
    timestamp: float = field(default_factory=time.time)
    intent_text: str = ""


class IntentTracker:
    """
    Monitors keyboard input to detect when user has completed typing an intent.
    
    Detection Signals (deterministic only):
    - Enter key pressed
    - Sentence-ending punctuation (., !, ?)
    - Typing pause of 600-800ms
    
    Behavior:
    1. Monitor keyboard input in active window
    2. Accumulate typed text as current_intent
    3. On intent completion signal → trigger callback
    """
    
    def __init__(self, state, config, on_intent_complete: Optional[Callable] = None):
        """
        Initialize intent tracker.
        
        Args:
            state: WritingState instance
            config: WritingConfig instance
            on_intent_complete: Callback when intent is detected
        """
        self.state = state
        self.config = config
        self.on_intent_complete = on_intent_complete
        
        # Configuration
        self.pause_threshold_ms = config.INTENT_PAUSE_MS
        self.intent_triggers = config.INTENT_TRIGGERS
        
        # Internal state
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._keyboard_hook = None
        self._last_keypress_time: float = 0
        self._text_buffer: deque = deque(maxlen=500)  # Buffer for typed text
        self._pause_check_interval: float = 0.1  # 100ms
        
        # Tracking
        self._intent_started: bool = False
        self._last_intent_signal: Optional[IntentSignal] = None
    
    def _on_key_event(self, event):
        """Handle keyboard events."""
        try:
            # Skip if dialog is visible
            if self.state.dialog_visible:
                return
            
            # Track keypress time for pause detection
            current_time = time.time()
            self._last_keypress_time = current_time
            
            # Handle special keys
            if event.name == 'enter':
                self._handle_enter_signal()
                return
            
            if event.name == 'backspace':
                if self._text_buffer:
                    self._text_buffer.pop()
                    self._update_state_intent()
                return
            
            if event.name == 'space':
                self._text_buffer.append(' ')
                self._update_state_intent()
                return
            
            # Regular character
            if len(event.name) == 1:
                char = event.name
                self._text_buffer.append(char)
                self._update_state_intent()
                
                # Check for punctuation trigger
                if char in self.intent_triggers:
                    self._handle_punctuation_signal(char)
                    
        except Exception as e:
            print(f"Key event error: {e}")
    
    def _update_state_intent(self):
        """Update state with current intent text."""
        intent_text = ''.join(self._text_buffer).strip()
        self.state.current_intent = intent_text
        
        if intent_text and not self._intent_started:
            self._intent_started = True
    
    def _handle_enter_signal(self):
        """Handle Enter key as intent signal."""
        intent_text = self.state.current_intent.strip()
        
        if not intent_text or len(intent_text) < 5:
            # Too short, probably not an intent
            return
        
        signal = IntentSignal(
            signal_type="enter",
            intent_text=intent_text
        )
        self._trigger_intent_complete(signal)
    
    def _handle_punctuation_signal(self, punctuation: str):
        """Handle punctuation as intent signal."""
        intent_text = self.state.current_intent.strip()
        
        if not intent_text or len(intent_text) < 10:
            # Too short after punctuation
            return
        
        signal = IntentSignal(
            signal_type="punctuation",
            intent_text=intent_text
        )
        self._trigger_intent_complete(signal)
    
    def _check_pause(self):
        """Check for typing pause."""
        if not self._intent_started:
            return
        
        if self.state.dialog_visible:
            return
        
        pause_duration = (time.time() - self._last_keypress_time) * 1000
        
        if pause_duration >= self.pause_threshold_ms:
            intent_text = self.state.current_intent.strip()
            
            if intent_text and len(intent_text) >= 10:
                signal = IntentSignal(
                    signal_type="pause",
                    intent_text=intent_text
                )
                self._trigger_intent_complete(signal)
    
    def _trigger_intent_complete(self, signal: IntentSignal):
        """Trigger intent completion callback."""
        # Avoid duplicate triggers
        if self._last_intent_signal:
            if (time.time() - self._last_intent_signal.timestamp) < 1.0:
                return  # Too soon after last trigger
        
        self._last_intent_signal = signal
        self._intent_started = False
        
        print(f"🎯 Intent detected ({signal.signal_type}): {signal.intent_text[:50]}...")
        
        if self.on_intent_complete:
            # Call in separate thread to not block keyboard hook
            threading.Thread(
                target=self._call_intent_callback,
                args=(signal,),
                daemon=True
            ).start()
    
    def _call_intent_callback(self, signal: IntentSignal):
        """Call the intent callback (in separate thread)."""
        try:
            self.on_intent_complete(signal)
        except Exception as e:
            print(f"Intent callback error: {e}")
    
    def _pause_monitor_loop(self):
        """Background loop to check for typing pauses."""
        while self._running:
            try:
                self._check_pause()
            except Exception as e:
                print(f"Pause monitor error: {e}")
            
            time.sleep(self._pause_check_interval)
    
    def set_intent_callback(self, callback: Callable[[IntentSignal], None]):
        """Set the callback for intent completion."""
        self.on_intent_complete = callback
    
    def start(self):
        """Start the intent tracker."""
        if self._running:
            return
        
        self._running = True
        
        # Start keyboard hook
        try:
            import keyboard
            self._keyboard_hook = keyboard.on_press(self._on_key_event)
        except ImportError:
            print("⚠️ 'keyboard' module not available for intent tracking")
            return
        except Exception as e:
            print(f"⚠️ Could not start keyboard hook: {e}")
            return
        
        # Start pause monitor
        self._thread = threading.Thread(target=self._pause_monitor_loop, daemon=True)
        self._thread.start()
    
    def stop(self):
        """Stop the intent tracker."""
        self._running = False
        
        # Remove keyboard hook
        try:
            import keyboard
            if self._keyboard_hook:
                keyboard.unhook(self._keyboard_hook)
                self._keyboard_hook = None
        except:
            pass
        
        # Wait for thread
        if self._thread:
            self._thread.join(timeout=1.0)
            self._thread = None
    
    def clear(self):
        """Clear the current intent buffer."""
        self._text_buffer.clear()
        self._intent_started = False
        self.state.clear_intent()
    
    def get_current_intent(self) -> str:
        """Get the current intent text."""
        return self.state.current_intent
    
    def is_running(self) -> bool:
        """Check if tracker is running."""
        return self._running


# For testing
if __name__ == "__main__":
    from writing_mode.state import state
    from writing_mode.config import config
    
    def on_intent(signal):
        print(f"\n{'='*50}")
        print(f"Intent Complete!")
        print(f"Type: {signal.signal_type}")
        print(f"Text: {signal.intent_text}")
        print(f"{'='*50}\n")
    
    tracker = IntentTracker(state, config, on_intent)
    tracker.start()
    
    print("Intent Tracker started. Start typing...")
    print("Triggers: Enter, '.', '!', '?', or pause")
    print("Press Ctrl+C to stop\n")
    
    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        tracker.stop()
        print("\nStopped")
