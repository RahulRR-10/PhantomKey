# ============================================================
# PhantomKey v6.0 - Context Brain Module
# ============================================================
# Manages session memory, ghost state tracking, and AI integration.
# Coordinates between screen capture, audio, and code generation.
# ============================================================

import sys
import os
import threading
from typing import Optional, Callable
from datetime import datetime

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ai.api_client import AIClient
from ai.prompt_engine import PromptBuilder
from utils.text_sanitizer import sanitize_code


# ============================================================
# SessionMemory Class
# ============================================================

class SessionMemory:
    """
    Maintains conversation history with the AI for context continuity.
    
    Implements sliding window to prevent token overflow while
    keeping recent context for follow-up questions.
    """
    
    def __init__(self, max_turns: int = 20):
        """
        Initialize session memory.
        
        Args:
            max_turns: Maximum conversation turns to keep (user+assistant pairs)
        """
        self.max_turns = max_turns
        self.history: list[dict] = []
        self.lock = threading.Lock()
        
        # Metadata
        self.session_start = datetime.now()
        self.total_requests = 0
    
    def add_user_turn(self, images: list[str], instruction: Optional[str] = None) -> None:
        """
        Add a user turn (with images) to history.
        
        Args:
            images: List of base64-encoded images
            instruction: Optional text instruction
        """
        with self.lock:
            content = []
            
            for img_b64 in images:
                content.append({
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/png;base64,{img_b64}",
                        "detail": "high"
                    }
                })
            
            if instruction:
                content.append({
                    "type": "text",
                    "text": instruction
                })
            elif not images:
                return
            else:
                content.append({
                    "type": "text",
                    "text": "Continue based on the screenshot."
                })
            
            self.history.append({
                "role": "user",
                "content": content
            })
            
            self._truncate_if_needed()
            self.total_requests += 1
    
    def add_assistant_turn(self, code: str) -> None:
        """
        Add an assistant response to history.
        
        Args:
            code: Generated code response
        """
        with self.lock:
            self.history.append({
                "role": "assistant",
                "content": code
            })
            self._truncate_if_needed()
    
    def add_text_turn(self, role: str, text: str) -> None:
        """
        Add a simple text turn (no images).
        
        Args:
            role: "user" or "assistant"
            text: Message content
        """
        with self.lock:
            self.history.append({
                "role": role,
                "content": text
            })
            self._truncate_if_needed()
    
    def _truncate_if_needed(self) -> None:
        """Truncate history to max_turns if exceeded."""
        max_messages = self.max_turns * 2
        
        if len(self.history) > max_messages:
            excess = len(self.history) - max_messages
            self.history = self.history[excess:]
    
    def get_history(self) -> list[dict]:
        """Get the current conversation history."""
        with self.lock:
            return list(self.history)
    
    def clear(self) -> None:
        """Clear conversation history."""
        with self.lock:
            self.history = []
    
    def get_stats(self) -> dict:
        """Get session statistics."""
        return {
            "session_start": self.session_start.isoformat(),
            "total_requests": self.total_requests,
            "history_length": len(self.history),
            "max_turns": self.max_turns
        }


# ============================================================
# GhostState Class
# ============================================================

class GhostState:
    """
    Tracks the current state of typed code from GhostHand.
    
    This allows the AI to know what has already been typed,
    so it can continue from the correct position without repeating.
    """
    
    def __init__(self):
        self.current_code: str = ""
        self.cursor_position: int = 0
        self.lock = threading.Lock()
        
        # Track what was in the last solution buffer
        self.last_solution: str = ""
        self.last_solution_completed: bool = False
    
    def update(self, typed_code: str) -> None:
        """
        Update the current typed code state.
        
        Args:
            typed_code: Full code that has been typed so far
        """
        with self.lock:
            self.current_code = typed_code
            self.cursor_position = len(typed_code)
    
    def append(self, char: str) -> None:
        """
        Append a character to the current code.
        
        Args:
            char: Character that was typed
        """
        with self.lock:
            self.current_code += char
            self.cursor_position += 1
    
    def backspace(self, count: int = 1) -> None:
        """
        Handle backspace(s) in the code.
        
        Args:
            count: Number of characters deleted
        """
        with self.lock:
            self.current_code = self.current_code[:-count] if count <= len(self.current_code) else ""
            self.cursor_position = max(0, self.cursor_position - count)
    
    def get_state(self) -> str:
        """Get the current typed code."""
        with self.lock:
            return self.current_code
    
    def get_context_snippet(self, max_chars: int = 500) -> str:
        """
        Get a snippet of recent code for context.
        
        Args:
            max_chars: Maximum characters to return
            
        Returns:
            Recent code snippet
        """
        with self.lock:
            if len(self.current_code) <= max_chars:
                return self.current_code
            return "..." + self.current_code[-max_chars:]
    
    def set_solution(self, solution: str) -> None:
        """Record the solution that was loaded into GhostHand."""
        with self.lock:
            self.last_solution = solution
            self.last_solution_completed = False
    
    def mark_solution_complete(self) -> None:
        """Mark that the current solution was fully typed."""
        with self.lock:
            self.last_solution_completed = True
    
    def clear(self) -> None:
        """Clear all state."""
        with self.lock:
            self.current_code = ""
            self.cursor_position = 0
            self.last_solution = ""
            self.last_solution_completed = False


# ============================================================
# ContextBrain Class
# ============================================================

class ContextBrain:
    """
    Main controller for AI integration and context management.
    
    Coordinates:
    - Session memory (conversation history)
    - Ghost state (what's been typed)
    - Screen captures (evidence)
    - Audio transcriptions
    - API calls to Azure OpenAI
    """
    
    def __init__(self, ai_client: Optional[AIClient] = None):
        """
        Initialize the Context Brain.
        
        Args:
            ai_client: AIClient instance (creates new one if None)
        """
        self.ai_client = ai_client or AIClient()
        self.prompt_builder = PromptBuilder()
        self.session_memory = SessionMemory()
        self.ghost_state = GhostState()
        
        # Processing state
        self.is_processing = False
        self.processing_lock = threading.Lock()
        
        # Callbacks
        self.on_code_ready: Optional[Callable[[str], None]] = None
        self.on_error: Optional[Callable[[str], None]] = None
    
    def process_evidence(
        self,
        images: list[str],
        audio_context: Optional[str] = None,
        instruction: Optional[str] = None
    ) -> str:
        """
        Process evidence (images + audio) and generate code.
        
        This is the SYNCHRONOUS version - blocks until code is ready.
        
        Args:
            images: List of base64-encoded screenshots
            audio_context: Transcribed audio instruction
            instruction: Explicit text instruction
            
        Returns:
            Generated code string
        """
        with self.processing_lock:
            if self.is_processing:
                print("[ContextBrain] Already processing, please wait...")
                return ""
            self.is_processing = True
        
        try:
            # Get current ghost state
            ghost_state = self.ghost_state.get_context_snippet()
            
            # Build prompt
            messages = self.prompt_builder.build_vision_request(
                images_base64=images,
                user_instruction=instruction,
                ghost_state=ghost_state if ghost_state else None,
                audio_context=audio_context
            )
            
            # Call Azure OpenAI
            print("[ContextBrain] Sending request to Azure OpenAI...")
            code = self.ai_client.generate_sync(messages)
            
            # Update session memory
            combined_instruction = ""
            if audio_context:
                combined_instruction += f"[Audio]: {audio_context} "
            if instruction:
                combined_instruction += instruction
            
            self.session_memory.add_user_turn(images, combined_instruction or None)
            self.session_memory.add_assistant_turn(code)
            
            # Notify callback if set
            if self.on_code_ready:
                self.on_code_ready(code)
            
            print(f"[ContextBrain] Generated {len(code)} characters of code")
            return code
            
        except Exception as e:
            error_msg = f"AI processing error: {e}"
            print(f"[ContextBrain] {error_msg}")
            
            if self.on_error:
                self.on_error(error_msg)
            
            return ""
            
        finally:
            with self.processing_lock:
                self.is_processing = False
    
    async def process_evidence_async(
        self,
        images: list[str],
        audio_context: Optional[str] = None,
        instruction: Optional[str] = None
    ) -> str:
        """
        Process evidence asynchronously.
        
        Args:
            images: List of base64-encoded screenshots
            audio_context: Transcribed audio instruction
            instruction: Explicit text instruction
            
        Returns:
            Generated code string
        """
        with self.processing_lock:
            if self.is_processing:
                print("[ContextBrain] Already processing, please wait...")
                return ""
            self.is_processing = True
        
        try:
            # Get current ghost state
            ghost_state = self.ghost_state.get_context_snippet()
            
            # Build prompt
            messages = self.prompt_builder.build_vision_request(
                images_base64=images,
                user_instruction=instruction,
                ghost_state=ghost_state if ghost_state else None,
                audio_context=audio_context
            )
            
            # Call Azure OpenAI asynchronously
            print("[ContextBrain] Sending async request to Azure OpenAI...")
            code = await self.ai_client.generate(messages)
            
            # Update session memory
            combined_instruction = ""
            if audio_context:
                combined_instruction += f"[Audio]: {audio_context} "
            if instruction:
                combined_instruction += instruction
            
            self.session_memory.add_user_turn(images, combined_instruction or None)
            self.session_memory.add_assistant_turn(code)
            
            # Notify callback if set
            if self.on_code_ready:
                self.on_code_ready(code)
            
            print(f"[ContextBrain] Generated {len(code)} characters of code")
            return code
            
        except Exception as e:
            error_msg = f"AI processing error: {e}"
            print(f"[ContextBrain] {error_msg}")
            
            if self.on_error:
                self.on_error(error_msg)
            
            return ""
            
        finally:
            with self.processing_lock:
                self.is_processing = False
    
    def process_with_history(
        self,
        images: list[str],
        instruction: Optional[str] = None
    ) -> str:
        """
        Process with full conversation history for context.
        
        Use this for follow-up questions/refinements.
        
        Args:
            images: New screenshot(s)
            instruction: Follow-up instruction
            
        Returns:
            Generated code string
        """
        with self.processing_lock:
            if self.is_processing:
                return ""
            self.is_processing = True
        
        try:
            # Get existing history
            history = self.session_memory.get_history()
            
            # Add system prompt if history is empty
            if not history:
                messages = self.prompt_builder.build_vision_request(
                    images_base64=images,
                    user_instruction=instruction
                )
            else:
                # Build continuation with history
                messages = [{"role": "system", "content": self.prompt_builder.system_prompt}]
                messages.extend(history)
                
                # Add new user turn
                messages = self.prompt_builder.build_continuation_request(
                    images_base64=images,
                    conversation_history=messages,
                    new_instruction=instruction,
                    ghost_state=self.ghost_state.get_context_snippet()
                )
            
            # Call Azure OpenAI
            code = self.ai_client.generate_sync(messages)
            
            # Update history
            self.session_memory.add_user_turn(images, instruction)
            self.session_memory.add_assistant_turn(code)
            
            return code
            
        except Exception as e:
            print(f"[ContextBrain] Error: {e}")
            return ""
            
        finally:
            with self.processing_lock:
                self.is_processing = False
    
    def quick_fix(self, error_message: str, images: Optional[list[str]] = None) -> str:
        """
        Quick fix for an error - sends error message with optional screenshot.
        
        Args:
            error_message: The error/exception text
            images: Optional screenshot(s) showing the error
            
        Returns:
            Fixed code string
        """
        instruction = f"Fix this error:\n{error_message}"
        
        if images:
            return self.process_evidence(images, instruction=instruction)
        else:
            # Text-only request
            messages = self.prompt_builder.build_text_request(
                user_instruction=instruction,
                ghost_state=self.ghost_state.get_context_snippet()
            )
            return self.ai_client.generate_sync(messages)
    
    def update_ghost_state(self, code: str) -> None:
        """Update the ghost state with current typed code."""
        self.ghost_state.update(code)
    
    def clear_session(self) -> None:
        """Clear all session state (memory + ghost state)."""
        self.session_memory.clear()
        self.ghost_state.clear()
        print("[ContextBrain] Session cleared")
    
    def get_stats(self) -> dict:
        """Get current brain statistics."""
        return {
            "session": self.session_memory.get_stats(),
            "ghost_state_length": len(self.ghost_state.get_state()),
            "is_processing": self.is_processing
        }
