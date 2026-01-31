"""
Writer Engine

Main text generation engine for Writing Mode.
Integrates prompts, API calls, and text insertion.
"""

import os
import time
from typing import Optional, Tuple
from dataclasses import dataclass

from writing_mode.config import config, WritingConfig
from writing_mode.state import state, WritingState, TextRange
from writing_mode.prompts.writing_prompt import (
    build_writing_prompt, 
    build_improve_prompt,
    PromptContext,
    WritingPromptBuilder
)


@dataclass
class GenerationResult:
    """Result of text generation."""
    success: bool
    text: str = ""
    error: Optional[str] = None
    tokens_used: int = 0
    generation_time_ms: float = 0


class WriterEngine:
    """
    Main engine for generating and inserting text.
    
    Features:
    - AI text generation via Azure OpenAI
    - Text insertion via keyboard simulation
    - Clipboard management
    - Text range tracking
    """
    
    def __init__(self, state: WritingState = None, config: WritingConfig = None):
        """
        Initialize writer engine.
        
        Args:
            state: WritingState instance (uses global if not provided)
            config: WritingConfig instance (uses global if not provided)
        """
        self.state = state or globals()['state']
        self.config = config or globals()['config']
        self._client = None
        self._last_generation: Optional[GenerationResult] = None
    
    def _get_client(self):
        """Get or create the Azure OpenAI client."""
        if self._client is None:
            try:
                from openai import AzureOpenAI
                
                self._client = AzureOpenAI(
                    api_key=self.config.AZURE_OPENAI_API_KEY,
                    api_version=self.config.AZURE_API_VERSION,
                    azure_endpoint=self.config.AZURE_OPENAI_ENDPOINT
                )
            except ImportError:
                raise ImportError("openai package required. Install with: pip install openai")
            except Exception as e:
                raise RuntimeError(f"Failed to create Azure OpenAI client: {e}")
        
        return self._client
    
    def _call_api(self, system_prompt: str, user_prompt: str, 
                  max_completion_tokens: int = 500) -> GenerationResult:
        """
        Call Azure OpenAI API.
        
        Args:
            system_prompt: System message
            user_prompt: User message
            max_completion_tokens: Maximum tokens to generate (GPT-5.2 parameter)
            
        Returns:
            GenerationResult with generated text or error
        """
        start_time = time.time()
        
        try:
            client = self._get_client()
            
            response = client.chat.completions.create(
                model=self.config.AZURE_OPENAI_DEPLOYMENT,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_completion_tokens=max_completion_tokens,  # GPT-5.2 uses this instead of max_tokens
                # Note: temperature not supported by GPT-5.2, uses default of 1
            )
            
            text = response.choices[0].message.content.strip()
            tokens = response.usage.total_tokens if response.usage else 0
            
            return GenerationResult(
                success=True,
                text=text,
                tokens_used=tokens,
                generation_time_ms=(time.time() - start_time) * 1000
            )
            
        except Exception as e:
            return GenerationResult(
                success=False,
                error=str(e),
                generation_time_ms=(time.time() - start_time) * 1000
            )
    
    def generate(self, intent: str, tone: str, 
                 custom_tone: Optional[str] = None) -> GenerationResult:
        """
        Generate text based on intent and tone.
        
        Args:
            intent: User's intent/instruction
            tone: Selected tone
            custom_tone: Custom tone description if applicable
            
        Returns:
            GenerationResult with generated text
        """
        # Build prompt context
        builder = WritingPromptBuilder()
        builder.with_intent(intent)
        builder.with_tone(tone, custom_tone)
        
        # Add screenshot context if available
        if self.state.screenshot_context:
            ctx = self.state.screenshot_context
            if hasattr(ctx, 'extracted_text') and ctx.extracted_text:
                builder.with_screenshot_context(ctx.extracted_text[:1000])
        
        # Add style summary if available
        if self.state.writing_style_summary:
            style = self.state.writing_style_summary
            if hasattr(style, 'to_prompt_context'):
                # If it's a WritingStyleProfile
                builder.with_style(style.to_prompt_context())
            elif hasattr(style, 'tone'):
                # If it's a WritingStyleSummary
                style_text = f"Tone: {style.tone}, Contractions: {style.use_contractions}"
                builder.with_style(style_text)
        
        # Build and call
        system, user = builder.build()
        result = self._call_api(system, user)
        
        self._last_generation = result
        return result
    
    def improve(self, text: str, improvement: str,
                custom_instruction: Optional[str] = None) -> GenerationResult:
        """
        Improve existing text.
        
        Args:
            text: Text to improve
            improvement: Type of improvement
            custom_instruction: Custom instruction if applicable
            
        Returns:
            GenerationResult with improved text
        """
        system, user = build_improve_prompt(text, improvement, custom_instruction)
        result = self._call_api(system, user, max_completion_tokens=len(text) + 100)
        
        self._last_generation = result
        return result
    
    def _save_clipboard(self) -> Optional[str]:
        """Save current clipboard content."""
        if not self.config.PRESERVE_CLIPBOARD:
            return None
            
        try:
            import win32clipboard
            
            win32clipboard.OpenClipboard()
            try:
                if win32clipboard.IsClipboardFormatAvailable(win32clipboard.CF_UNICODETEXT):
                    return win32clipboard.GetClipboardData(win32clipboard.CF_UNICODETEXT)
            finally:
                win32clipboard.CloseClipboard()
        except:
            pass
        
        return None
    
    def _restore_clipboard(self, content: Optional[str]):
        """Restore clipboard content."""
        if content is None:
            return
            
        try:
            import win32clipboard
            
            win32clipboard.OpenClipboard()
            try:
                win32clipboard.EmptyClipboard()
                win32clipboard.SetClipboardText(content, win32clipboard.CF_UNICODETEXT)
            finally:
                win32clipboard.CloseClipboard()
        except:
            pass
    
    def _copy_to_clipboard(self, text: str) -> bool:
        """Copy text to clipboard."""
        try:
            import win32clipboard
            
            win32clipboard.OpenClipboard()
            try:
                win32clipboard.EmptyClipboard()
                win32clipboard.SetClipboardText(text, win32clipboard.CF_UNICODETEXT)
                return True
            finally:
                win32clipboard.CloseClipboard()
        except ImportError:
            # Fallback to tkinter
            try:
                import tkinter as tk
                root = tk.Tk()
                root.withdraw()
                root.clipboard_clear()
                root.clipboard_append(text)
                root.update()
                root.destroy()
                return True
            except:
                return False
        except:
            return False
    
    def insert_text(self, text: str, replace_all: bool = True) -> bool:
        """
        Insert text into active window.
        
        Flow:
        1. Save previous clipboard
        2. Copy AI text to clipboard
        3. If replace_all: Ctrl+A → Delete
        4. Ctrl+V to paste
        5. Restore clipboard
        6. Track inserted range
        
        Args:
            text: Text to insert
            replace_all: Whether to replace all existing text
            
        Returns:
            True if insertion succeeded
        """
        import keyboard
        
        # Save clipboard
        old_clipboard = self._save_clipboard()
        
        try:
            # Copy new text
            if not self._copy_to_clipboard(text):
                print("Failed to copy to clipboard")
                return False
            
            time.sleep(0.05)  # Small delay
            
            if replace_all:
                # Select all and delete
                keyboard.press_and_release('ctrl+a')
                time.sleep(0.05)
                keyboard.press_and_release('delete')
                time.sleep(0.05)
            
            # Paste
            keyboard.press_and_release('ctrl+v')
            time.sleep(0.05)
            
            # Track the inserted text range
            self.state.last_ai_text_range = TextRange(
                start=0,
                end=len(text)
            )
            
            # Clear the intent
            self.state.clear_intent()
            
            return True
            
        except Exception as e:
            print(f"Text insertion error: {e}")
            return False
            
        finally:
            # Restore clipboard after a delay
            if old_clipboard:
                time.sleep(0.2)
                self._restore_clipboard(old_clipboard)
    
    def insert_replacement(self, text: str) -> bool:
        """
        Insert text to replace current selection.
        
        Args:
            text: Text to insert
            
        Returns:
            True if insertion succeeded
        """
        import keyboard
        
        old_clipboard = self._save_clipboard()
        
        try:
            if not self._copy_to_clipboard(text):
                return False
            
            time.sleep(0.05)
            
            # Just paste (assumes text is selected)
            keyboard.press_and_release('ctrl+v')
            time.sleep(0.05)
            
            return True
            
        except Exception as e:
            print(f"Replacement error: {e}")
            return False
            
        finally:
            if old_clipboard:
                time.sleep(0.2)
                self._restore_clipboard(old_clipboard)
    
    def generate_and_insert(self, intent: str, tone: str,
                           custom_tone: Optional[str] = None) -> bool:
        """
        Generate text and insert into active window.
        
        Args:
            intent: User's intent
            tone: Selected tone
            custom_tone: Custom tone if applicable
            
        Returns:
            True if generation and insertion succeeded
        """
        print(f"🤖 Generating ({tone})...")
        
        result = self.generate(intent, tone, custom_tone)
        
        if not result.success:
            print(f"❌ Generation failed: {result.error}")
            return False
        
        print(f"✅ Generated {len(result.text)} chars in {result.generation_time_ms:.0f}ms")
        
        return self.insert_text(result.text)
    
    def improve_and_replace(self, text: str, improvement: str,
                           custom_instruction: Optional[str] = None) -> bool:
        """
        Improve text and replace selection.
        
        Args:
            text: Text to improve
            improvement: Type of improvement
            custom_instruction: Custom instruction if applicable
            
        Returns:
            True if improvement and replacement succeeded
        """
        print(f"✨ Improving ({improvement})...")
        
        result = self.improve(text, improvement, custom_instruction)
        
        if not result.success:
            print(f"❌ Improvement failed: {result.error}")
            return False
        
        print(f"✅ Improved in {result.generation_time_ms:.0f}ms")
        
        return self.insert_replacement(result.text)


# Global engine instance
_engine: Optional[WriterEngine] = None


def get_engine() -> WriterEngine:
    """Get or create the global writer engine."""
    global _engine
    if _engine is None:
        _engine = WriterEngine()
    return _engine


def generate_text(intent: str, tone: str, 
                  custom_tone: Optional[str] = None) -> GenerationResult:
    """
    Convenience function to generate text.
    
    Args:
        intent: User's intent
        tone: Selected tone
        custom_tone: Custom tone if applicable
        
    Returns:
        GenerationResult
    """
    return get_engine().generate(intent, tone, custom_tone)


# For testing
if __name__ == "__main__":
    # Test generation (requires valid API credentials)
    engine = WriterEngine()
    
    print("Testing writer engine...")
    print("=" * 50)
    
    result = engine.generate(
        intent="Reply saying I'll send the report by end of day",
        tone="Professional"
    )
    
    if result.success:
        print(f"Generated text:\n{result.text}")
        print(f"\nTokens: {result.tokens_used}")
        print(f"Time: {result.generation_time_ms:.0f}ms")
    else:
        print(f"Error: {result.error}")
