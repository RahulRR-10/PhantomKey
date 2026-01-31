"""
Writing Mode Context Package

Contains modules for capturing and processing contextual information:
- Screenshot context capture
- Selection context monitoring
- Style summarization
"""

from writing_mode.context.screenshot_context import (
    capture_screenshot_context,
    ScreenshotCapture,
)
from writing_mode.context.selection_context import (
    SelectionContextListener,
)
from writing_mode.context.style_summarizer import (
    StyleSummarizer,
    summarize_writing_style,
)

__all__ = [
    "capture_screenshot_context",
    "ScreenshotCapture",
    "SelectionContextListener", 
    "StyleSummarizer",
    "summarize_writing_style",
]
