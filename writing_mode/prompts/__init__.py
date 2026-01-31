"""
Writing Mode Prompts Package

Contains prompt templates for text generation.
"""

from writing_mode.prompts.writing_prompt import (
    WritingPromptBuilder,
    build_writing_prompt,
    build_improve_prompt,
)

__all__ = [
    "WritingPromptBuilder",
    "build_writing_prompt",
    "build_improve_prompt",
]
