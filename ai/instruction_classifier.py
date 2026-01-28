# ============================================================
# PhantomKey v6.0 - Coding Instruction Classifier
# ============================================================
# Uses GPT-4o-mini to distinguish coding instructions from chitchat.
# ============================================================

import os
from typing import Tuple, Optional

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


CLASSIFICATION_SYSTEM_PROMPT = """You are a coding instruction classifier for a live pair programming assistant.

Your job: Determine if transcribed speech is a CODING instruction or CHITCHAT.

Respond with ONLY one word: "CODING" or "CHITCHAT"

CODING examples (instructions that should modify code):
- "use hashmap instead of array"
- "try Dijkstra's algorithm here"
- "add error handling for edge cases"
- "change that variable name to count"
- "make it O(n) instead of O(n squared)"
- "use BFS not DFS"
- "add a visited set"
- "that should be a vector of pairs"
- "initialize the result to zero"
- "add a return statement"
- "use dynamic programming"
- "that needs a base case"
- "check for null first"
- "solve this problem"
- "solve this coding problem"
- "give the optimized solution"
- "write an optimized solution"
- "solve this question"
- "solve this coding question"
- "start solving"
- "can you solve this"
- "implement the solution"
- "write the code"
- "code this problem"
- "fix this bug"

CHITCHAT examples (ignore these):
- "how's the weather today"
- "did you see the Arsenal game last night"
- "hello how are you"
- "let me think about this"
- "one second"
- "can you hear me"
- "sounds good"
- "okay"
- "hmm"

Rules:
1. If it mentions code elements (variables, algorithms, data structures) → CODING
2. If it's about solving/writing/optimizing code → CODING
3. If it mentions "problem", "solution", "coding", "algorithm" → CODING
4. If it's social/casual conversation → CHITCHAT
5. Short filler words (hmm, uh, okay) → CHITCHAT
"""


class InstructionClassifier:
    """
    Classifies transcribed speech as coding instruction or chitchat.
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        endpoint: Optional[str] = None,
        deployment: Optional[str] = None,
        api_version: Optional[str] = None
    ):
        self.api_key = api_key or os.getenv("AZURE_OPENAI_API_KEY", "")
        self.endpoint = endpoint or os.getenv("AZURE_OPENAI_ENDPOINT", "")
        self.deployment = deployment or os.getenv(
            "AZURE_OPENAI_DEPLOYMENT_CLASSIFIER",
            os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4o-mini")
        )
        self.api_version = api_version or os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview")
        
        self.client = None
        self._init_client()
    
    def _init_client(self) -> None:
        """Initialize Azure OpenAI client."""
        try:
            from openai import AzureOpenAI
            import httpx
            
            if not self.api_key or not self.endpoint:
                print("[InstructionClassifier] Warning: API credentials not configured")
                return
            
            # Create HTTP client with timeout
            http_client = httpx.Client(timeout=10)
            
            self.client = AzureOpenAI(
                api_key=self.api_key,
                api_version=self.api_version,
                azure_endpoint=self.endpoint,
                http_client=http_client
            )
            print(f"[InstructionClassifier] Initialized (deployment: {self.deployment})")
            
        except ImportError:
            print("[InstructionClassifier] openai and httpx packages not installed")
        except Exception as e:
            print(f"[InstructionClassifier] Init error: {e}")
    
    def classify(self, transcribed_text: str) -> Tuple[str, float]:
        """
        Classify transcribed text as CODING or CHITCHAT.
        
        Returns:
            Tuple of (classification, confidence)
        """
        # Quick rejection for empty/short text
        if not transcribed_text or len(transcribed_text.strip()) < 3:
            return ("CHITCHAT", 1.0)
        
        # Quick rejection for filler words
        text_lower = transcribed_text.strip().lower()
        filler_words = {"hmm", "uh", "um", "okay", "ok", "yeah", "yes", "no", "mhm", "ah", "oh"}
        if text_lower in filler_words:
            return ("CHITCHAT", 1.0)
        
        if not self.client:
            print("[InstructionClassifier] Client not initialized, using heuristic")
            return self._heuristic_classify(transcribed_text)
        
        try:
            response = self.client.chat.completions.create(
                model=self.deployment,
                messages=[
                    {"role": "system", "content": CLASSIFICATION_SYSTEM_PROMPT},
                    {"role": "user", "content": transcribed_text}
                ],
                max_tokens=5,
                temperature=0
            )
            
            result = response.choices[0].message.content.strip().upper()
            
            if "CODING" in result:
                return ("CODING", 0.95)
            else:
                return ("CHITCHAT", 0.95)
                
        except Exception as e:
            print(f"[InstructionClassifier] API error: {e}")
            return self._heuristic_classify(transcribed_text)
    
    def _heuristic_classify(self, text: str) -> Tuple[str, float]:
        """Fallback heuristic classification when API unavailable."""
        text_lower = text.lower()
        
        # Strong coding keywords (high confidence)
        strong_coding_keywords = [
            "solve", "solution", "optimized", "optimize", "algorithm", "code",
            "coding", "problem", "question", "implement", "write", "fix", "debug"
        ]
        
        # Check for strong keywords first
        for keyword in strong_coding_keywords:
            if keyword in text_lower:
                return ("CODING", 0.9)
        
        # Weaker coding keywords
        coding_keywords = [
            "use", "try", "add", "change", "make", "instead",
            "hashmap", "array", "vector", "list", "map", "set", "queue", "stack",
            "function", "method", "variable", "return", "loop", "if", "else",
            "bfs", "dfs", "dijkstra", "dynamic", "programming", "recursive",
            "o(n)", "complexity", "null", "initialize", "declare", "define",
            "sort", "search", "string", "integer", "boolean"
        ]
        
        for keyword in coding_keywords:
            if keyword in text_lower:
                return ("CODING", 0.75)
        
        return ("CHITCHAT", 0.8)
    
    def is_coding_instruction(self, transcribed_text: str) -> bool:
        """Returns True if classified as coding instruction."""
        classification, _ = self.classify(transcribed_text)
        return classification == "CODING"


class MockInstructionClassifier(InstructionClassifier):
    """Mock classifier for testing."""
    
    def __init__(self, **kwargs):
        # Don't call parent init to avoid API setup
        self.client = None
        self._mock_responses = {}
    
    def set_mock_response(self, text: str, classification: str):
        """Set mock response for specific text."""
        self._mock_responses[text.lower()] = classification
    
    def classify(self, transcribed_text: str) -> Tuple[str, float]:
        """Return mock classification."""
        if not transcribed_text or len(transcribed_text.strip()) < 3:
            return ("CHITCHAT", 1.0)
        
        text_lower = transcribed_text.lower().strip()
        
        if text_lower in self._mock_responses:
            return (self._mock_responses[text_lower], 0.95)
        
        # Use heuristic for unmocked text
        return self._heuristic_classify(transcribed_text)
