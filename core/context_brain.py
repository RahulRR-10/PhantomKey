# ============================================================
# PhantomKey v6.0 - Context Brain Module
# ============================================================
# Manages session memory, ghost state tracking, and AI integration.
# Coordinates between screen capture, audio, and code generation.
# ============================================================

import sys
import os
import threading
import winsound
from typing import Optional, Callable
from datetime import datetime

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ai.api_client import AIClient
from ai.prompt_engine import PromptBuilder
from ai.vision_prompt import build_vision_messages, parse_vision_response
from ai.coding_prompt import build_coding_messages
from utils.text_sanitizer import sanitize_code
from utils.cursor_extractor import WebIDECursorExtractor
from utils.structure_parser import CodeStructureParser
from utils.navigation_calculator import NavigationCalculator
from utils.brace_converter import convert_braces_to_navigation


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
    
    def __init__(self, ai_client: Optional[AIClient] = None, selenium_driver=None, use_dual_llm: bool = False, debug: bool = False):
        """
        Initialize the Context Brain.
        
        Args:
            ai_client: AIClient instance (creates new one if None)
            selenium_driver: Selenium WebDriver for cursor extraction (optional)
            use_dual_llm: If True, use dual-LLM architecture (4o + 4.1)
            debug: If True, enable debug mode with audio beeps
        """
        self.use_dual_llm = use_dual_llm
        self.debug = debug
        
        if use_dual_llm:
            # Import and create dual client
            from ai.api_client import AIClientDual
            self.ai_client_dual = AIClientDual()
            self.ai_client = None  # Not used in dual mode
            print("[ContextBrain] Using DUAL-LLM mode (4o vision + 5.2 coding)")
        else:
            # Traditional single-model mode
            self.ai_client = ai_client or AIClient()
            self.ai_client_dual = None
            print("[ContextBrain] Using SINGLE-LLM mode")
        
        self.prompt_builder = PromptBuilder()
        self.session_memory = SessionMemory()
        self.ghost_state = GhostState()
        
        # Web IDE cursor extraction (optional)
        self.cursor_extractor = WebIDECursorExtractor(selenium_driver)
        
        # Code structure parser (Phase 2)
        self.structure_parser = CodeStructureParser()
        
        # Navigation calculator (Phase 3)
        self.nav_calculator = NavigationCalculator()
        
        # Processing state
        self.is_processing = False
        self.processing_lock = threading.Lock()
        
        # Callbacks
        self.on_code_ready: Optional[Callable[[str], None]] = None
        self.on_error: Optional[Callable[[str], None]] = None
    
    def _extract_and_print_analysis(self, code: str) -> str:
        """
        Extract [ANALYSIS]...[END ANALYSIS] section from LLM response,
        print it to terminal for debugging, and remove it from the code.
        
        Args:
            code: Raw LLM response
            
        Returns:
            Code with analysis section removed
        """
        import re
        
        # Debug: Print first 300 chars of raw response to see what we got
        print("\n[DEBUG] Raw LLM response preview (first 300 chars):")
        print(code[:300])
        print("\n")
        
        # Look for [ANALYSIS]...[END ANALYSIS] section
        pattern = r'\[ANALYSIS\](.*?)\[END ANALYSIS\]'
        match = re.search(pattern, code, re.DOTALL | re.IGNORECASE)
        
        if match:
            analysis_content = match.group(1).strip()
            
            # Print to terminal for debugging
            print("\n" + "="*60)
            print("🔍 LLM CURSOR ANALYSIS DEBUG")
            print("="*60)
            print(analysis_content)
            print("="*60 + "\n")
            
            # Remove the analysis section from code
            code = re.sub(pattern, '', code, flags=re.DOTALL | re.IGNORECASE)
            
            # Clean up any extra newlines left behind
            code = re.sub(r'\n{3,}', '\n\n', code)
        else:
            print("[DEBUG] No [ANALYSIS] section found in LLM response")
        
        return code.strip()
    
    def _build_programmatic_analysis(self) -> Optional[str]:
        """
        Build programmatic cursor analysis if selenium driver is available.
        Includes cursor position AND code structure analysis (Phase 1 + 2).
        
        Returns:
            Formatted analysis string or None if extraction unavailable
        """
        if not self.cursor_extractor.enabled:
            return None
        
        try:
            # Phase 1: Extract cursor position from web IDE
            cursor_data = self.cursor_extractor.get_cursor_position()
            
            if not cursor_data:
                return None
            
            # Phase 2: Parse code structure from extracted code
            full_code = cursor_data.get('fullCode', '')
            if not full_code:
                print("[ContextBrain] Warning: No code content from cursor extraction")
                return None
            
            structure = self.structure_parser.parse_file(full_code)
            
            # Get scope info for current cursor position
            scope_info = self.structure_parser.get_scope_at_line(cursor_data['line'], structure)
            
            # Phase 3: Calculate navigation plan
            file_lines = full_code.split('\n')
            nav_plan = self.nav_calculator.calculate_navigation(
                cursor_data['line'],
                structure,
                file_lines
            )
            
            # Build comprehensive analysis
            indent_style = structure['indent_style']
            char_name = 'TAB' if indent_style['char'] == '\t' else 'SPACE'
            
            analysis = f"""
🔍 PROGRAMMATIC CURSOR ANALYSIS (100% ACCURATE - JavaScript Extracted):

**CURSOR POSITION:**
- Editor Type: {cursor_data.get('editorType', 'unknown')}
- Cursor is at line: {cursor_data['line']}
- Cursor is at column: {cursor_data['column']}
- Line content: "{cursor_data['lineContent']}"
- Total lines in file: {cursor_data['totalLines']}

**SCOPE ANALYSIS:**
- Current scope type: {scope_info['type']}"""
            
            if scope_info['type'] == 'inside_method':
                analysis += f"""
- Inside method: '{scope_info['method_name']}' (lines {scope_info['method_start_line']}-{scope_info['method_end_line']})
- Inside class: '{scope_info['class_name']}'
- Method closing brace at line: {scope_info['method_end_line']}
- Class closing brace at line: {scope_info['class_end_line']}"""
            elif scope_info['type'] == 'class_level':
                analysis += f"""
- At class level (between methods)
- Class: '{scope_info['class_name']}' (lines {scope_info['class_start_line']}-{scope_info['class_end_line']})"""
            else:
                analysis += f"""
- Global scope (outside all classes)"""
            
            analysis += f"""

**CODE STRUCTURE:**
- Classes found: {len(structure['class_boundaries'])} {[c['name'] for c in structure['class_boundaries']]}
- Methods found: {len(structure['method_boundaries'])} {[m['name'] for m in structure['method_boundaries']]}
- Indentation style: {char_name} × {indent_style['size']}
  ⚠️ CRITICAL: You MUST preserve this exact indentation style

**NAVIGATION PLAN (Phase 3):**
- Current line: {nav_plan['current_line']}
- Target insertion line: {nav_plan['target_line']}
- Navigation needed: {nav_plan['navigation_needed']} steps
- Commands: {' '.join(nav_plan['navigation_commands']) if nav_plan['navigation_commands'] else 'None (already at target)'}
- Action: {nav_plan['action']}"""

            if nav_plan.get('safety_checks'):
                analysis += f"""
- ⚠️ Safety Checks: {len(nav_plan['safety_checks'])} warning(s)"""
                for check in nav_plan['safety_checks']:
                    if 'warning' in check:
                        analysis += f"""
  - WARNING: {check['warning']}
    Risk: {check['risk']}
    Mitigation: {check['mitigation']}"""
                    elif 'info' in check:
                        analysis += f"""
  - INFO: {check['info']}"""

            analysis += f"""

**INSTRUCTIONS:**
- Use the cursor line number above (NOT the red box in screenshot)
- The screenshot is for CODE CONTENT reference only
- Follow the NAVIGATION PLAN above exactly
- Target line is AFTER method closing brace (method_end + 1), not AT the brace
"""
            
            # Print to terminal for debugging
            print("\n" + "="*60)
            print("🔍 PROGRAMMATIC ANALYSIS (Phase 1+2+3)")
            print("="*60)
            print(f"📍 Cursor: Line {cursor_data['line']}, Column {cursor_data['column']}")
            print(f"📍 Editor: {cursor_data.get('editorType', 'unknown')}")
            print(f"📍 Content: '{cursor_data['lineContent']}'")
            print(f"🏗️ Scope: {scope_info['type']}")
            if scope_info['type'] == 'inside_method':
                print(f"   → Method: {scope_info['method_name']} (ends at line {scope_info['method_end_line']})")
            elif scope_info['type'] == 'class_level':
                print(f"   → Class: {scope_info['class_name']}")
            print(f"📐 Indent: {char_name} × {indent_style['size']}")
            print(f"🏛️ Structure: {len(structure['class_boundaries'])} classes, {len(structure['method_boundaries'])} methods")
            print(f"🧭 Navigation: {nav_plan['navigation_needed']} steps → Line {nav_plan['target_line']}")
            print(f"⚡ Action: {nav_plan['action']}")
            if nav_plan.get('safety_checks'):
                print(f"⚠️  Safety: {len(nav_plan['safety_checks'])} check(s)")
                for check in nav_plan['safety_checks']:
                    if 'warning' in check:
                        print(f"   - {check['warning']}")
            print("="*60 + "\n")
            
            return analysis
            
        except Exception as e:
            print(f"[ContextBrain] Warning: Could not extract cursor programmatically: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    def process_evidence(
        self,
        images: list[str],
        audio_context: Optional[str] = None,
        instruction: Optional[str] = None
    ) -> str:
        """
        Process evidence (images + audio) and generate code.
        
        Routes to either single-LLM or dual-LLM processing based on configuration.
        
        Args:
            images: List of base64-encoded screenshots
            audio_context: Transcribed audio instruction
            instruction: Explicit text instruction
            
        Returns:
            Generated code string
        """
        # Route to appropriate processing method
        if self.use_dual_llm:
            return self.process_evidence_dual(images, audio_context, instruction)
        
        # Original single-LLM processing
        with self.processing_lock:
            if self.is_processing:
                print("[ContextBrain] Already processing, please wait...")
                return ""
            self.is_processing = True
        
        try:
            # Try to get programmatic cursor analysis (Phase 1+2+3)
            programmatic_analysis = self._build_programmatic_analysis()
            
            # Get current ghost state
            ghost_state = self.ghost_state.get_context_snippet()
            
            # Build prompt
            messages = self.prompt_builder.build_vision_request(
                images_base64=images,
                user_instruction=instruction,
                ghost_state=ghost_state if ghost_state else None,
                audio_context=audio_context,
                programmatic_analysis=programmatic_analysis
            )
            
            # Call Azure OpenAI (don't sanitize yet - we need raw response for analysis)
            print("[ContextBrain] Sending request to Azure OpenAI...")
            code = self.ai_client.generate_sync(messages, sanitize=False)
            
            # Extract and print debug analysis if present (before sanitization)
            code = self._extract_and_print_analysis(code)
            
            # Now sanitize the code after extracting analysis
            code = sanitize_code(code)
            
            # Convert closing braces to [NAV:DOWN] for smart IDE compatibility
            code = convert_braces_to_navigation(code)
            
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
    
    def process_evidence_dual(
        self,
        images: list[str],
        audio_context: Optional[str] = None,
        instruction: Optional[str] = None
    ) -> str:
        """
        Process evidence using dual-LLM architecture (4o vision + 5.2 coding).
        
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
            # ========================================
            # STAGE 1: Vision Extraction (GPT-4o)
            # ========================================
            if self.debug:
                winsound.Beep(800, 150)  # High beep for vision stage
            
            print("\n" + "="*60)
            print("🔍 STAGE 1: Vision Analysis (GPT-4o)")
            print("="*60)
            
            # Build vision messages
            vision_messages = build_vision_messages(images, instruction)
            
            # Extract structured context
            vision_context = self.ai_client_dual.extract_vision(vision_messages)
            
            # Validate and parse
            vision_context = parse_vision_response(vision_context)
            
            print(f"  Platform: {vision_context['ide']['platform']}")
            print(f"  Mode: {vision_context['ide']['mode']}")
            print(f"  Cursor: Line {vision_context['cursor']['line']}, Col {vision_context['cursor']['column']}")
            print(f"  Next line: '{vision_context['next_line_content']}'")
            
            # ========================================
            # STAGE 1.5: Merge with Programmatic Analysis (if available)
            # ========================================
            programmatic_context = None
            if self.cursor_extractor.enabled:
                print("\n📊 Merging with programmatic analysis (Selenium)...")
                programmatic_context = self._build_programmatic_analysis()
                
                # Programmatic data overrides vision data (it's more accurate)
                if programmatic_context:
                    print("  ✓ Programmatic analysis will take precedence")
            
            # ========================================
            # STAGE 2: Code Generation (GPT-4.1)
            # ========================================
            if self.debug:
                winsound.Beep(600, 150)  # Lower beep for coding stage
            
            print("\n" + "="*60)
            print("🤖 STAGE 2: Code Generation (GPT-5.2)")
            print("="*60)
            
            # Build coding messages with context
            # Note: audio_context here is the hint from recent audio (last 20 seconds)
            # This is different from a direct audio command - it's just contextual hints
            coding_messages = build_coding_messages(
                vision_context,
                instruction=instruction,  # User's explicit instruction (if any)
                programmatic_context=programmatic_context,
                audio_hint=audio_context  # Audio hint from last 20 seconds (optional)
            )
            
            # Generate code (don't sanitize yet - need raw for analysis)
            code = self.ai_client_dual.generate_code(coding_messages, sanitize=False)
            
            # Extract and print debug analysis if present
            code = self._extract_and_print_analysis(code)
            
            # Sanitize code
            code = sanitize_code(code)
            
            # Convert closing braces to navigation tokens (handled by ghost_hand.load_solution)
            # No need to call convert_braces_to_navigation here - it's done in load_solution
            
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
            
            if self.debug:
                winsound.Beep(1000, 200)  # Success beep (high, longer)
            
            print(f"\n✅ Dual-LLM processing complete ({len(code)} chars generated)")
            print("="*60 + "\n")
            
            return code
            
        except Exception as e:
            error_msg = f"Dual-LLM processing error: {e}"
            print(f"[ContextBrain] {error_msg}")
            
            if self.on_error:
                self.on_error(error_msg)
            
            # Print stack trace for debugging
            import traceback
            traceback.print_exc()
            
            return ""
            
        finally:
            with self.processing_lock:
                self.is_processing = False
    
    def process_audio_only(self, audio_instruction: str) -> str:
        """
        Process audio instruction directly to Stage 2 (skip vision analysis).
        
        This bypasses Stage 1 (screenshot + GPT-4o vision) and sends the
        audio instruction directly to Stage 2 (GPT-5.2 code generation).
        
        Args:
            audio_instruction: Transcribed audio instruction
            
        Returns:
            Generated code string
        """
        with self.processing_lock:
            if self.is_processing:
                print("[ContextBrain] Already processing, please wait...")
                return ""
            self.is_processing = True
        
        try:
            # ========================================
            # SKIP STAGE 1: No vision analysis
            # ========================================
            print("\n" + "="*60)
            print("🎤 AUDIO-ONLY MODE: Skipping Stage 1 Vision")
            print("="*60)
            
            # Create minimal vision context (empty/placeholder)
            vision_context = {
                "ide": {"platform": "unknown", "mode": "unknown"},
                "cursor": {"line": 1, "column": 1},
                "next_line_content": "",
                "task": {"problem_visible": True, "problem_summary": audio_instruction}
            }
            
            # ========================================
            # STAGE 2: Code Generation (GPT-4.1)
            # ========================================
            if self.debug:
                winsound.Beep(600, 150)  # Beep for coding stage
            
            print("\n" + "="*60)
            print("🤖 STAGE 2: Code Generation (GPT-5.2)")
            print("="*60)
            
            # Build coding messages with audio instruction
            coding_messages = build_coding_messages(
                vision_context,
                instruction=audio_instruction,
                programmatic_context=None
            )
            
            # Generate code
            code = self.ai_client_dual.generate_code(coding_messages, sanitize=False)
            
            # Extract and print debug analysis if present
            code = self._extract_and_print_analysis(code)
            
            # Sanitize code
            code = sanitize_code(code)
            
            # Update session memory
            self.session_memory.add_user_turn([], f"[Audio]: {audio_instruction}")
            self.session_memory.add_assistant_turn(code)
            
            # Notify callback if set
            if self.on_code_ready:
                self.on_code_ready(code)
            
            if self.debug:
                winsound.Beep(1000, 200)  # Success beep
            
            print(f"\n✅ Audio-only processing complete ({len(code)} chars generated)")
            print("="*60 + "\n")
            
            return code
            
        except Exception as e:
            error_msg = f"Audio-only processing error: {e}"
            print(f"[ContextBrain] {error_msg}")
            
            if self.on_error:
                self.on_error(error_msg)
            
            import traceback
            traceback.print_exc()
            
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
            # Try to get programmatic cursor analysis (Phase 1+2+3)
            programmatic_analysis = self._build_programmatic_analysis()
            
            # Get current ghost state
            ghost_state = self.ghost_state.get_context_snippet()
            
            # Build prompt
            messages = self.prompt_builder.build_vision_request(
                images_base64=images,
                user_instruction=instruction,
                ghost_state=ghost_state if ghost_state else None,
                audio_context=audio_context,
                programmatic_analysis=programmatic_analysis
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
            
            # Try to get programmatic cursor analysis
            programmatic_analysis = self._build_programmatic_analysis()
            
            # Add system prompt if history is empty
            if not history:
                messages = self.prompt_builder.build_vision_request(
                    images_base64=images,
                    user_instruction=instruction,
                    programmatic_analysis=programmatic_analysis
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
