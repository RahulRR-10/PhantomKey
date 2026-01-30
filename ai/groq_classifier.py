# ============================================================
# PhantomKey - Groq Fast Classifier
# ============================================================
# Uses Groq's ultra-fast LLM API for quick classification.
# Only used for final validation and uncertain fallback.
# ============================================================

import os
from typing import Tuple

try:
    from groq import Groq
    GROQ_AVAILABLE = True
except ImportError:
    GROQ_AVAILABLE = False


class GroqClassifier:
    """
    Fast LLM-based classifier using Groq API.
    Used for final validation when DistilBERT is uncertain.
    
    Response time: ~100-200ms (Groq is extremely fast)
    """
    
    def __init__(self, api_key: str = None):
        """Initialize with Groq API key."""
        self.api_key = api_key or os.getenv("GROQ_API_KEY")
        self.client = None
        self.model = "llama-3.1-8b-instant"  # Fast model
        
        if not GROQ_AVAILABLE:
            print("[GroqClassifier] ⚠ groq package not installed. Run: pip install groq")
        elif not self.api_key:
            print("[GroqClassifier] ⚠ No API key provided. Set GROQ_API_KEY or pass api_key.")
    
    def _ensure_client(self):
        """Lazy init the Groq client."""
        if self.client is None and GROQ_AVAILABLE and self.api_key:
            self.client = Groq(api_key=self.api_key)
        return self.client is not None
    
    def classify(self, text: str) -> Tuple[str, float]:
        """
        Classify text as CODING or CHITCHAT using Groq LLM.
        
        Returns:
            (classification, confidence) - e.g., ("CODING", 0.95)
        """
        if not self._ensure_client():
            return ("UNCERTAIN", 0.5)
        
        try:
            prompt = f"""You are a classifier. Determine if the following text is a CODING problem/question or just CHITCHAT/conversation.

TEXT: "{text}"

Rules:
- CODING: Technical problems, algorithm questions, coding tasks, interview problems about programming
- CHITCHAT: Greetings, small talk, non-technical conversation

Respond with ONLY one word: CODING or CHITCHAT"""

            response = self.client.chat.completions.create(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=10,
                temperature=0
            )
            
            result = response.choices[0].message.content.strip().upper()
            
            if "CODING" in result:
                return ("CODING", 0.90)
            elif "CHITCHAT" in result or "CHAT" in result:
                return ("CHITCHAT", 0.90)
            else:
                return ("UNCERTAIN", 0.5)
                
        except Exception as e:
            print(f"[GroqClassifier] Error: {e}")
            return ("UNCERTAIN", 0.5)


# Singleton instance
_groq_classifier = None

def get_groq_classifier(api_key: str = None) -> GroqClassifier:
    """Get or create singleton Groq classifier."""
    global _groq_classifier
    if _groq_classifier is None:
        _groq_classifier = GroqClassifier(api_key=api_key)
    return _groq_classifier
