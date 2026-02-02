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
            return ("CODING", 0.90)  # Default to CODING if Azure OpenAI unavailable
        
        # Retry logic for intermittent empty responses
        max_retries = 2
        
        for attempt in range(max_retries + 1):
            try:
                # Print full text being sent to GPT for debugging (only on first attempt)
                if attempt == 0:
                    print(f"\n{'='*60}", flush=True)
                    print(f"[Classifier] 📤 SENDING TO GPT-5.2-CHAT ({len(text.split())} tokens):", flush=True)
                    print(f"{'='*60}", flush=True)
                    print(f"{text}", flush=True)
                    print(f"{'='*60}\n", flush=True)
                
                # Simplified prompt - very direct to avoid ambiguity
                prompt = f"""Classify this text. Reply with exactly one word: CODING or CHITCHAT

CODING = A request that can be answered with ONLY executable code (no explanations needed).
Examples of CODING:
- "reverse a string"
- "write a function to find duplicates in array"
- "implement binary search"
- "solve this leetcode problem"
- "give me the code for merge sort"

CHITCHAT = EVERYTHING ELSE, including:
- Conceptual questions: "explain how quicksort works", "what is Big O notation"
- Approach questions: "tell me your approach", "how would you solve this", "walk me through the logic"
- Best practices: "what are good variable naming conventions", "how to write clean code"
- Comparisons: "when to use BFS vs DFS", "difference between stack and queue"
- General conversation: greetings, filler words, non-technical talk

KEY RULE: If the answer requires explanation, discussion, or cannot be purely code → CHITCHAT

Text: {text}

Classification:"""

                response = self.client.chat.completions.create(
                    model=self.deployment,
                    messages=[
                        {"role": "system", "content": "You are a classifier. Classify if text can be answered with ONLY executable code (CODING) or requires explanation/discussion (CHITCHAT). Respond with exactly one word: CODING or CHITCHAT."},
                        {"role": "user", "content": prompt}
                    ],
                    max_completion_tokens=150,  # Increased for reasoning overhead
                    timeout=10.0  # Add explicit timeout
                )
                
                if not response.choices:
                    print(f"[Classifier] ❌ No choices in response! (attempt {attempt + 1})", flush=True)
                    if attempt < max_retries:
                        continue  # Retry
                    return ("CODING", 0.90)  # Default to CODING on empty
                
                message = response.choices[0].message
                
                # Check if content is None or empty
                if message.content is None or message.content.strip() == "":
                    print(f"[Classifier] ⚠️ Empty response (attempt {attempt + 1}/{max_retries + 1})", flush=True)
                    
                    # Check for refusal
                    if hasattr(message, 'refusal') and message.refusal:
                        print(f"[Classifier] ❌ Model refused: {message.refusal}", flush=True)
                        return ("CODING", 0.90)  # Default to CODING on empty
                    
                    # Check finish reason - might indicate content filter
                    finish_reason = response.choices[0].finish_reason
                    if finish_reason == "content_filter":
                        print(f"[Classifier] ⚠️ Content filtered by Azure", flush=True)
                        return ("CODING", 0.90)  # Default to CODING on empty
                    
                    if attempt < max_retries:
                        continue  # Retry on empty
                    return ("CODING", 0.90)  # Default to CODING on empty
                
                result = message.content.strip().upper()
                
                # More flexible matching
                if "CODING" in result:
                    return ("CODING", 0.90)
                elif "CHITCHAT" in result or "CHAT" in result or "CHIT" in result:
                    return ("CHITCHAT", 0.90)
                else:
                    # Unexpected response - retry if possible
                    print(f"[Classifier] ⚠️ Unexpected response: '{result}' (attempt {attempt + 1})")
                    if attempt < max_retries:
                        continue  # Retry
                    return ("CODING", 0.90)  # Default to CODING on unexpected response
                    
            except Exception as e:
                print(f"[Classifier] Error (attempt {attempt + 1}): {e}")
                if attempt < max_retries:
                    continue  # Retry on error
                return ("CODING", 0.90)  # Default to CODING on error
        
        return ("CODING", 0.90)  # Default to CODING (should never reach here)


# Singleton instance
_groq_classifier = None

def get_groq_classifier(api_key: str = None) -> GroqClassifier:
    """Get or create singleton Groq classifier."""
    global _groq_classifier
    if _groq_classifier is None:
        _groq_classifier = GroqClassifier(api_key=api_key)
    return _groq_classifier
