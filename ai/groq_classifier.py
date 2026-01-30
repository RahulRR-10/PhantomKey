# ============================================================
# PhantomKey - Azure GPT-5.2 Classifier
# ============================================================
# Uses Azure OpenAI's GPT-5.2-chat for accurate classification.
# Only used for final validation and uncertain fallback.
# ============================================================

import os
from typing import Tuple

try:
    from openai import AzureOpenAI
    OPENAI_AVAILABLE = True
except ImportError:
    OPENAI_AVAILABLE = False


class GroqClassifier:
    """
    LLM-based classifier using Azure OpenAI GPT-5.2-chat API.
    Used for final validation when DistilBERT is uncertain.
    
    Response time: ~500-1000ms (accurate classification)
    """
    
    def __init__(self, api_key: str = None):
        """Initialize with Azure OpenAI credentials."""
        # Use ERROR endpoint for GPT-5.2-chat
        self.endpoint = os.getenv("AZURE_OPENAI_ENDPOINT_ERROR")
        self.api_key = os.getenv("AZURE_OPENAI_API_KEY_ERROR")
        self.deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT_ERROR", "gpt-5.2-chat")
        self.api_version = os.getenv("AZURE_OPENAI_API_VERSION_ERROR", "2024-12-01-preview")
        self.client = None
        
        if not OPENAI_AVAILABLE:
            print("[Classifier] ⚠ openai package not installed. Run: pip install openai")
        elif not self.api_key or not self.endpoint:
            print("[Classifier] ⚠ Azure OpenAI credentials not found in .env")
    
    def _ensure_client(self):
        """Lazy init the Azure OpenAI client."""
        if self.client is None and OPENAI_AVAILABLE and self.api_key and self.endpoint:
            self.client = AzureOpenAI(
                azure_endpoint=self.endpoint,
                api_key=self.api_key,
                api_version=self.api_version
            )
        return self.client is not None
    
    def classify(self, text: str) -> Tuple[str, float]:
        """
        Classify text as CODING or CHITCHAT using Azure GPT-5.2-chat.
        
        Returns:
            (classification, confidence) - e.g., ("CODING", 0.95)
        """
        if not self._ensure_client():
            return ("CHITCHAT", 0.90)  # Fail safe - block if Azure OpenAI unavailable
        
        try:
            # Print full text being sent to GPT for debugging
            print(f"\n{'='*60}", flush=True)
            print(f"[Classifier] 📤 SENDING TO GPT-5.2-CHAT ({len(text.split())} tokens):", flush=True)
            print(f"{'='*60}", flush=True)
            print(f"{text}", flush=True)
            print(f"{'='*60}\n", flush=True)
            
            prompt = f"""You are a binary classifier. 

Read this text and respond with ONLY ONE WORD:

- Reply "CODING" if this text describes a coding problem, algorithm, programming task, or technical interview question
- Reply "CHITCHAT" if this is conversation, greetings, or non-coding discussion

TEXT:
{text}

YOUR RESPONSE (one word only):"""

            response = self.client.chat.completions.create(
                model=self.deployment,
                messages=[
                    {"role": "user", "content": prompt}
                ],
                max_completion_tokens=100
            )
            
            # Debug: Print full response object
            print(f"[Classifier] 🔍 Raw response: {response}", flush=True)
            print(f"[Classifier] 🔍 Choices: {response.choices}", flush=True)
            
            if not response.choices:
                print(f"[Classifier] ❌ No choices in response!", flush=True)
                return ("CHITCHAT", 0.90)
            
            message = response.choices[0].message
            print(f"[Classifier] 🔍 Message object: {message}", flush=True)
            print(f"[Classifier] 🔍 Content: '{message.content}'", flush=True)
            print(f"[Classifier] 🔍 Finish reason: {response.choices[0].finish_reason}", flush=True)
            
            # Check if content is None or empty
            if message.content is None:
                print(f"[Classifier] ❌ Content is None! Check if model uses different response format.", flush=True)
                # Try to get from other fields
                if hasattr(message, 'refusal') and message.refusal:
                    print(f"[Classifier] ❌ Model refused: {message.refusal}", flush=True)
                return ("CHITCHAT", 0.90)
            
            result = message.content.strip().upper()
            
            if "CODING" in result:
                return ("CODING", 0.90)
            elif "CHITCHAT" in result or "CHAT" in result:
                return ("CHITCHAT", 0.90)
            else:
                # This should never happen with our strict prompt
                print(f"[Classifier] ⚠️ Unexpected response: '{result}' - defaulting to CHITCHAT")
                return ("CHITCHAT", 0.90)
                
        except Exception as e:
            print(f"[Classifier] Error: {e}")
            return ("CHITCHAT", 0.90)  # Fail safe on error


# Singleton instance
_groq_classifier = None

def get_groq_classifier(api_key: str = None) -> GroqClassifier:
    """Get or create singleton Groq classifier."""
    global _groq_classifier
    if _groq_classifier is None:
        _groq_classifier = GroqClassifier(api_key=api_key)
    return _groq_classifier
