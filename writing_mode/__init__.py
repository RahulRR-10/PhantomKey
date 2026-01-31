"""
PhantomKey Writing Mode Package

A fully isolated writing assistant for drafting emails, Slack messages,
and general text with automatic dialog behavior and style personalization.

This package is completely independent from the PhantomKey Coding Mode.
"""

__version__ = "1.0.0"
__author__ = "PhantomKey Team"

from writing_mode.config import WritingConfig
from writing_mode.state import WritingState

__all__ = [
    "WritingConfig",
    "WritingState",
]
