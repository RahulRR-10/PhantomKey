"""
Writing Mode Configuration

Contains all configuration settings for the Writing Mode feature.
Completely isolated from PhantomKey Coding Mode configuration.
"""

import os
from dataclasses import dataclass, field
from typing import Optional, List
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


@dataclass
class WritingConfig:
    """Configuration settings for Writing Mode."""
    
    # Hotkey Configuration
    SCREENSHOT_HOTKEY: str = "ctrl+alt+["
    
    # Intent Detection Settings
    INTENT_PAUSE_MS: int = 700  # Pause duration in ms to trigger intent detection
    INTENT_TRIGGERS: List[str] = field(default_factory=lambda: [".", "!", "?"])
    
    # Tone Options
    TONE_OPTIONS: List[str] = field(default_factory=lambda: [
        "Professional",
        "Friendly", 
        "Casual",
        "Formal",
        "Custom"
    ])
    
    # Improve Options
    IMPROVE_OPTIONS: List[str] = field(default_factory=lambda: [
        "Shorter",
        "Clearer",
        "More formal",
        "Softer",
        "Custom"
    ])
    
    # AI API Configuration - Using GPT-5.2 for Writing Mode
    # Uses the ERROR model settings from .env (gpt-5.2-chat)
    AZURE_OPENAI_API_KEY: Optional[str] = field(
        default_factory=lambda: os.getenv("AZURE_OPENAI_API_KEY_ERROR", os.getenv("AZURE_OPENAI_API_KEY"))
    )
    AZURE_OPENAI_ENDPOINT: Optional[str] = field(
        default_factory=lambda: os.getenv("AZURE_OPENAI_ENDPOINT_ERROR", os.getenv("AZURE_OPENAI_ENDPOINT"))
    )
    AZURE_OPENAI_DEPLOYMENT: str = field(
        default_factory=lambda: os.getenv("AZURE_OPENAI_DEPLOYMENT_ERROR", "gpt-5.2-chat")
    )
    AZURE_API_VERSION: str = field(
        default_factory=lambda: os.getenv("AZURE_OPENAI_API_VERSION_ERROR", "2024-12-01-preview")
    )
    
    # UI Settings
    DIALOG_OPACITY: float = 0.95
    DIALOG_FONT_SIZE: int = 12
    DIALOG_PADDING: int = 10
    TOAST_DURATION_MS: int = 2000
    
    # Style Analysis Settings
    MAX_STYLE_SAMPLES: int = 10  # Max number of sample documents for style learning
    MIN_SAMPLE_LENGTH: int = 100  # Minimum characters per sample
    
    # Text Insertion Settings
    INSERTION_DELAY_MS: int = 50  # Delay between keystrokes for insertion
    PRESERVE_CLIPBOARD: bool = True  # Whether to restore clipboard after insertion
    
    def validate(self) -> bool:
        """Validate that required configuration is present."""
        if not self.AZURE_OPENAI_API_KEY:
            print("Warning: AZURE_OPENAI_API_KEY not set")
            return False
        if not self.AZURE_OPENAI_ENDPOINT:
            print("Warning: AZURE_OPENAI_ENDPOINT not set")
            return False
        return True
    
    @classmethod
    def from_env(cls) -> "WritingConfig":
        """Create configuration from environment variables."""
        return cls()


# Global configuration instance
config = WritingConfig.from_env()
