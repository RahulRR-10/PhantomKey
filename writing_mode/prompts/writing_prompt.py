"""
Writing Prompts

Prompt templates for text generation in Writing Mode.
Designed to sound natural and match user's writing style.
"""

from typing import Optional, Dict, Any
from dataclasses import dataclass


@dataclass
class PromptContext:
    """Context for building prompts."""
    intent: str
    tone: str
    custom_tone: Optional[str] = None
    screenshot_context: Optional[str] = None
    style_summary: Optional[str] = None
    recipient_info: Optional[str] = None
    

TONE_DESCRIPTIONS = {
    "Professional": "Clear, business-appropriate language. Confident but not stiff. Direct and efficient.",
    "Friendly": "Warm and approachable. Personable without being unprofessional. Uses a conversational style.",
    "Casual": "Relaxed, everyday language. Natural and easy-going. May use contractions and informal expressions.",
    "Formal": "Proper, traditional format. Respects conventional structures. Polished and precise language.",
}


SYSTEM_PROMPT = """You are a writing assistant that helps draft text AS THE USER. 
You write in first person, matching the user's personal communication style.

CRITICAL RULES:
1. Write as if you ARE the user - use "I", "my", "me"
2. NEVER mention AI, assistant, or that you're helping
3. NEVER use cliché phrases like:
   - "I hope this email finds you well"
   - "I hope this message finds you in good spirits"
   - "Please don't hesitate to reach out"
   - "I wanted to reach out regarding"
   - "Thank you for your patience"
   - "At your earliest convenience"
4. Be direct and natural - write like a real person
5. Match the specified tone exactly
6. If context is provided, use it to address the right person and topic
7. Keep responses appropriately sized - don't over-elaborate
8. Sound human, not robotic or formal unless specifically requested"""


def build_writing_prompt(context: PromptContext) -> tuple:
    """
    Build a prompt for generating new text.
    
    Args:
        context: PromptContext with intent, tone, and optional context
        
    Returns:
        Tuple of (system_prompt, user_prompt)
    """
    # Build system prompt with style info
    system = SYSTEM_PROMPT
    
    if context.style_summary:
        system += f"\n\nUSER'S WRITING STYLE:\n{context.style_summary}"
    
    # Build user prompt
    user_parts = []
    
    # Tone instruction
    tone_desc = TONE_DESCRIPTIONS.get(context.tone, "")
    if context.custom_tone:
        tone_instruction = f"Write in this tone: {context.custom_tone}"
    elif tone_desc:
        tone_instruction = f"Tone: {context.tone} - {tone_desc}"
    else:
        tone_instruction = f"Tone: {context.tone}"
    
    user_parts.append(tone_instruction)
    
    # Screenshot context
    if context.screenshot_context:
        user_parts.append(f"\nCONTEXT FROM SCREEN:\n{context.screenshot_context}")
    
    # Recipient info
    if context.recipient_info:
        user_parts.append(f"\nRECIPIENT: {context.recipient_info}")
    
    # Main intent
    user_parts.append(f"\nUSER'S INTENT: {context.intent}")
    
    # Final instruction
    user_parts.append("\nWrite the response now. Output ONLY the text to send, nothing else.")
    
    user_prompt = "\n".join(user_parts)
    
    return (system, user_prompt)


IMPROVE_SYSTEM_PROMPT = """You are a writing editor helping improve text.
You will receive text and an improvement instruction.

RULES:
1. Only output the improved text - no explanations
2. Maintain the original meaning and intent
3. Keep the same perspective (first person if it was first person)
4. Apply the improvement while keeping the text natural
5. Don't add AI-sounding phrases
6. Match the length expectation (shorter means actually shorter)"""


IMPROVEMENT_INSTRUCTIONS = {
    "Shorter": "Make this text more concise. Remove unnecessary words and phrases while keeping the core message. Aim for at least 30% reduction.",
    "Clearer": "Improve the clarity of this text. Use simpler words, shorter sentences, and better structure. Make it easier to understand.",
    "More formal": "Make this text more formal and professional. Use proper grammar, avoid contractions, and adopt a more traditional business tone.",
    "Softer": "Make this text gentler and more diplomatic. Soften any harsh or direct language. Add warmth while maintaining the message.",
}


def build_improve_prompt(text: str, improvement: str, 
                         custom_instruction: Optional[str] = None) -> tuple:
    """
    Build a prompt for improving existing text.
    
    Args:
        text: The text to improve
        improvement: Type of improvement (Shorter, Clearer, etc.)
        custom_instruction: Custom improvement instruction if applicable
        
    Returns:
        Tuple of (system_prompt, user_prompt)
    """
    system = IMPROVE_SYSTEM_PROMPT
    
    # Get instruction
    if custom_instruction:
        instruction = custom_instruction
    else:
        instruction = IMPROVEMENT_INSTRUCTIONS.get(
            improvement, 
            f"Improve this text to make it {improvement.lower()}."
        )
    
    user_prompt = f"""INSTRUCTION: {instruction}

TEXT TO IMPROVE:
{text}

OUTPUT THE IMPROVED TEXT ONLY:"""
    
    return (system, user_prompt)


class WritingPromptBuilder:
    """
    Builder class for constructing writing prompts.
    
    Provides fluent interface for building complex prompts.
    """
    
    def __init__(self):
        self._intent: str = ""
        self._tone: str = "Professional"
        self._custom_tone: Optional[str] = None
        self._screenshot_context: Optional[str] = None
        self._style_summary: Optional[str] = None
        self._recipient: Optional[str] = None
    
    def with_intent(self, intent: str) -> "WritingPromptBuilder":
        """Set the user's intent."""
        self._intent = intent
        return self
    
    def with_tone(self, tone: str, custom: Optional[str] = None) -> "WritingPromptBuilder":
        """Set the desired tone."""
        self._tone = tone
        self._custom_tone = custom
        return self
    
    def with_screenshot_context(self, context: str) -> "WritingPromptBuilder":
        """Add screenshot context."""
        self._screenshot_context = context
        return self
    
    def with_style(self, style_summary: str) -> "WritingPromptBuilder":
        """Add user's writing style summary."""
        self._style_summary = style_summary
        return self
    
    def with_recipient(self, recipient: str) -> "WritingPromptBuilder":
        """Set recipient information."""
        self._recipient = recipient
        return self
    
    def build(self) -> tuple:
        """Build the prompt."""
        context = PromptContext(
            intent=self._intent,
            tone=self._tone,
            custom_tone=self._custom_tone,
            screenshot_context=self._screenshot_context,
            style_summary=self._style_summary,
            recipient_info=self._recipient
        )
        return build_writing_prompt(context)
    
    def build_context(self) -> PromptContext:
        """Build and return the context object."""
        return PromptContext(
            intent=self._intent,
            tone=self._tone,
            custom_tone=self._custom_tone,
            screenshot_context=self._screenshot_context,
            style_summary=self._style_summary,
            recipient_info=self._recipient
        )


# For testing
if __name__ == "__main__":
    # Test writing prompt
    context = PromptContext(
        intent="Reply saying I'll join the meeting tomorrow at 3pm",
        tone="Professional",
        screenshot_context="Email from John Smith about project update meeting"
    )
    
    system, user = build_writing_prompt(context)
    print("=" * 50)
    print("WRITING PROMPT")
    print("=" * 50)
    print("\nSYSTEM:")
    print(system[:500] + "...")
    print("\nUSER:")
    print(user)
    
    # Test improve prompt
    print("\n" + "=" * 50)
    print("IMPROVE PROMPT")
    print("=" * 50)
    
    text = "I would be absolutely delighted to have the opportunity to meet with you at your earliest convenience to discuss this matter further."
    system, user = build_improve_prompt(text, "Shorter")
    print("\nSYSTEM:")
    print(system)
    print("\nUSER:")
    print(user)
