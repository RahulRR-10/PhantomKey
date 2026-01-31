"""
Writing Mode State Management

Global state for the Writing Mode feature.
Tracks active status, context, and AI-generated text positions.
"""

from dataclasses import dataclass, field
from typing import Optional, Tuple, Dict, Any
from threading import Lock
import time


@dataclass
class TextRange:
    """Represents a range of text positions."""
    start: int
    end: int
    timestamp: float = field(default_factory=time.time)
    
    @property
    def length(self) -> int:
        return self.end - self.start


@dataclass
class ScreenshotContext:
    """Stores screenshot context information."""
    image_path: Optional[str] = None
    extracted_text: Optional[str] = None
    timestamp: float = field(default_factory=time.time)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def is_valid(self, max_age_seconds: float = 300) -> bool:
        """Check if context is still valid (not too old)."""
        return (time.time() - self.timestamp) < max_age_seconds


@dataclass  
class WritingStyleSummary:
    """Stores extracted writing style characteristics."""
    tone: str = "neutral"  # formal, casual, friendly, professional
    avg_sentence_length: float = 15.0
    common_greetings: list = field(default_factory=list)
    common_closings: list = field(default_factory=list)
    vocabulary_level: str = "standard"  # simple, standard, advanced
    use_contractions: bool = True
    use_emojis: bool = False
    signature: Optional[str] = None
    raw_samples: list = field(default_factory=list)


class WritingState:
    """
    Thread-safe global state management for Writing Mode.
    
    Tracks:
    - is_active: Whether writing mode is currently running
    - screenshot_context: Last captured screenshot context
    - writing_style_summary: User's extracted writing style
    - last_ai_text_range: Start/end positions of last AI-generated text
    - current_intent: Current user intent text being composed
    """
    
    _instance = None
    _lock = Lock()
    
    def __new__(cls):
        """Singleton pattern for global state."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialize()
        return cls._instance
    
    def _initialize(self):
        """Initialize all state variables."""
        self._state_lock = Lock()
        self._is_active = False
        self._screenshot_context: Optional[ScreenshotContext] = None
        self._writing_style_summary: Optional[WritingStyleSummary] = None
        self._last_ai_text_range: Optional[TextRange] = None
        self._current_intent: str = ""
        self._intent_start_time: Optional[float] = None
        self._active_window_title: str = ""
        self._dialog_visible: bool = False
    
    # Property: is_active
    @property
    def is_active(self) -> bool:
        with self._state_lock:
            return self._is_active
    
    @is_active.setter
    def is_active(self, value: bool):
        with self._state_lock:
            self._is_active = value
    
    # Property: screenshot_context
    @property
    def screenshot_context(self) -> Optional[ScreenshotContext]:
        with self._state_lock:
            return self._screenshot_context
    
    @screenshot_context.setter
    def screenshot_context(self, value: Optional[ScreenshotContext]):
        with self._state_lock:
            self._screenshot_context = value
    
    # Property: writing_style_summary
    @property
    def writing_style_summary(self) -> Optional[WritingStyleSummary]:
        with self._state_lock:
            return self._writing_style_summary
    
    @writing_style_summary.setter
    def writing_style_summary(self, value: Optional[WritingStyleSummary]):
        with self._state_lock:
            self._writing_style_summary = value
    
    # Property: last_ai_text_range
    @property
    def last_ai_text_range(self) -> Optional[TextRange]:
        with self._state_lock:
            return self._last_ai_text_range
    
    @last_ai_text_range.setter
    def last_ai_text_range(self, value: Optional[TextRange]):
        with self._state_lock:
            self._last_ai_text_range = value
    
    # Property: current_intent
    @property
    def current_intent(self) -> str:
        with self._state_lock:
            return self._current_intent
    
    @current_intent.setter
    def current_intent(self, value: str):
        with self._state_lock:
            self._current_intent = value
            if value and self._intent_start_time is None:
                self._intent_start_time = time.time()
            elif not value:
                self._intent_start_time = None
    
    # Property: dialog_visible
    @property
    def dialog_visible(self) -> bool:
        with self._state_lock:
            return self._dialog_visible
    
    @dialog_visible.setter
    def dialog_visible(self, value: bool):
        with self._state_lock:
            self._dialog_visible = value
    
    # Property: active_window_title
    @property
    def active_window_title(self) -> str:
        with self._state_lock:
            return self._active_window_title
    
    @active_window_title.setter
    def active_window_title(self, value: str):
        with self._state_lock:
            self._active_window_title = value
    
    def clear_intent(self):
        """Clear the current intent and its start time."""
        with self._state_lock:
            self._current_intent = ""
            self._intent_start_time = None
    
    def append_to_intent(self, text: str):
        """Append text to current intent."""
        with self._state_lock:
            if self._intent_start_time is None:
                self._intent_start_time = time.time()
            self._current_intent += text
    
    def get_intent_age(self) -> Optional[float]:
        """Get the age of current intent in seconds."""
        with self._state_lock:
            if self._intent_start_time is None:
                return None
            return time.time() - self._intent_start_time
    
    def reset(self):
        """Reset all state to initial values."""
        self._initialize()
    
    def is_selection_ai_generated(self, selection_start: int, selection_end: int) -> Tuple[bool, bool]:
        """
        Check if a text selection overlaps with AI-generated text.
        
        Returns:
            Tuple[bool, bool]: (is_full_match, is_partial_match)
        """
        with self._state_lock:
            if self._last_ai_text_range is None:
                return (False, False)
            
            ai_start = self._last_ai_text_range.start
            ai_end = self._last_ai_text_range.end
            
            # Check for full match
            if selection_start == ai_start and selection_end == ai_end:
                return (True, False)
            
            # Check for partial overlap
            if selection_start < ai_end and selection_end > ai_start:
                return (False, True)
            
            return (False, False)


# Global state instance
state = WritingState()
