# ============================================================
# PhantomKey v6.0 - Coding Instruction Classifier
# ============================================================
# Hybrid classifier: RoBERTa MNLI (local, fast) + GPT-4.1 (fallback)
# 
# Decision flow:
#   1. RoBERTa classifies (local, ~50ms)
#   2. If confidence >= 0.6 → CODING
#   3. If confidence 0.3-0.6 → GPT-4.1 fallback
#   4. If confidence <= 0.3 → CHITCHAT
# ============================================================

import os
from typing import Tuple, Optional
import threading

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Import RoBERTa classifier
try:
    from ai.roberta_classifier import RoBERTaClassifier
    ROBERTA_AVAILABLE = True
except ImportError:
    ROBERTA_AVAILABLE = False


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
- "do this problem"
- "do this question"
- "do the question"
- "complete this"
- "finish this"
- "handle this"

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
    Hybrid classifier: RoBERTa (local, fast) + GPT-4.1 (fallback for uncertain cases).
    
    Decision flow:
    1. Quick rejection for empty/filler text
    2. RoBERTa MNLI zero-shot classification (local, ~50ms)
    3. If high confidence (>=0.6) → return result
    4. If uncertain (0.3-0.6) → GPT-4.1 API fallback
    5. If low confidence (<=0.3) → CHITCHAT
    """
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        endpoint: Optional[str] = None,
        deployment: Optional[str] = None,
        api_version: Optional[str] = None,
        use_roberta: bool = True
    ):
        # Azure OpenAI setup (for GPT fallback)
        self.api_key = api_key or os.getenv("AZURE_OPENAI_API_KEY", "")
        self.endpoint = endpoint or os.getenv("AZURE_OPENAI_ENDPOINT", "")
        self.deployment = deployment or os.getenv(
            "AZURE_OPENAI_DEPLOYMENT_CLASSIFIER",
            os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4o-mini")
        )
        self.api_version = api_version or os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview")
        
        self.client = None
        self._init_client()
        
        # Classification cache to avoid repeated API calls for same text
        self._cache = {}
        self._cache_lock = threading.Lock()
        self._max_cache_size = 100
        
        # RoBERTa classifier (primary)
        self.roberta = None
        self.use_roberta = use_roberta and ROBERTA_AVAILABLE
        
        print(f"[InstructionClassifier] Debug - use_roberta={use_roberta}, ROBERTA_AVAILABLE={ROBERTA_AVAILABLE}")
        
        if self.use_roberta:
            try:
                self.roberta = RoBERTaClassifier()
                print("[InstructionClassifier] ✓ RoBERTa classifier initialized (will load model on first use)")
            except Exception as e:
                print(f"[InstructionClassifier] ✗ RoBERTa init failed: {e}, using GPT-only mode")
                self.use_roberta = False
        else:
            if not ROBERTA_AVAILABLE:
                print("[InstructionClassifier] ✗ RoBERTa not available (missing dependencies)")
            else:
                print("[InstructionClassifier] RoBERTa disabled by configuration")
            print("[InstructionClassifier] Using GPT-only mode")
        
        # Stats
        self.stats = {
            "roberta_classifications": 0,
            "gpt_fallbacks": 0,
            "heuristic_fallbacks": 0
        }
    
    def _init_client(self) -> None:
        """Initialize Azure OpenAI client for GPT fallback."""
        try:
            from openai import AzureOpenAI
            import httpx
            
            if not self.api_key or not self.endpoint:
                print("[InstructionClassifier] Warning: API credentials not configured (GPT fallback unavailable)")
                return
            
            # Create HTTP client with timeout
            http_client = httpx.Client(timeout=10)
            
            self.client = AzureOpenAI(
                api_key=self.api_key,
                api_version=self.api_version,
                azure_endpoint=self.endpoint,
                http_client=http_client
            )
            print(f"[InstructionClassifier] GPT fallback initialized (deployment: {self.deployment})")
            
        except ImportError:
            print("[InstructionClassifier] openai and httpx packages not installed")
        except Exception as e:
            print(f"[InstructionClassifier] GPT init error: {e}")
    
    def classify(self, transcribed_text: str) -> Tuple[str, float]:
        """
        Classify transcribed text as CODING or CHITCHAT.
        
        Uses RoBERTa as primary classifier with GPT-4.1 fallback for uncertain cases.
        
        Returns:
            Tuple of (classification, confidence)
        """
        # Quick rejection for empty/short text
        if not transcribed_text or len(transcribed_text.strip()) < 3:
            return ("CHITCHAT", 1.0)        
        # Check cache first to avoid repeated classifications
        cache_key = transcribed_text.lower().strip()
        with self._cache_lock:
            if cache_key in self._cache:
                return self._cache[cache_key]        
        # Quick rejection for filler words
        text_lower = transcribed_text.strip().lower()
        filler_words = {"hmm", "uh", "um", "okay", "ok", "yeah", "yes", "no", "mhm", "ah", "oh"}
        if text_lower in filler_words:
            return ("CHITCHAT", 1.0)
        
        # Try RoBERTa first (fast, local)
        if self.use_roberta and self.roberta:
            roberta_result, roberta_confidence = self.roberta.classify(transcribed_text)
            
            if roberta_result == "CODING":
                # High confidence CODING - use RoBERTa result
                self.stats["roberta_classifications"] += 1
                print(f"[InstructionClassifier] RoBERTa: CODING ({roberta_confidence:.0%})")
                result = ("CODING", roberta_confidence)
                # Cache the result
                with self._cache_lock:
                    if len(self._cache) >= self._max_cache_size:
                        # Remove oldest entry
                        self._cache.pop(next(iter(self._cache)))
                    self._cache[cache_key] = result
                return result
            
            elif roberta_result == "UNCERTAIN":
                # Uncertain - fall back to GPT
                print(f"[InstructionClassifier] RoBERTa uncertain ({roberta_confidence:.0%}), trying GPT fallback...")
                return self._gpt_classify(transcribed_text)
            
            else:
                # CHITCHAT
                self.stats["roberta_classifications"] += 1
                print(f"[InstructionClassifier] RoBERTa: CHITCHAT ({roberta_confidence:.0%})")
                result = ("CHITCHAT", roberta_confidence)
                # Cache the result
                with self._cache_lock:
                    if len(self._cache) >= self._max_cache_size:
                        self._cache.pop(next(iter(self._cache)))
                    self._cache[cache_key] = result
                return result
        
        # Fallback to GPT if RoBERTa unavailable
        return self._gpt_classify(transcribed_text)
    
    def _gpt_classify(self, transcribed_text: str) -> Tuple[str, float]:
        """GPT-4.1 classification (fallback for uncertain cases)."""
        if not self.client:
            print("[InstructionClassifier] GPT client not initialized, using heuristic")
            self.stats["heuristic_fallbacks"] += 1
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
            
            result_content = response.choices[0].message.content
            if not result_content:
                # Empty response, use heuristic
                return self._heuristic_classify(transcribed_text)
            
            result = result_content.strip().upper()
            self.stats["gpt_fallbacks"] += 1
            
            classification_result = None
            if "CODING" in result:
                print(f"[InstructionClassifier] GPT fallback: CODING")
                classification_result = ("CODING", 0.90)
            else:
                print(f"[InstructionClassifier] GPT fallback: CHITCHAT")
                classification_result = ("CHITCHAT", 0.90)
            
            # Cache GPT results too
            cache_key = transcribed_text.lower().strip()
            with self._cache_lock:
                if len(self._cache) >= self._max_cache_size:
                    self._cache.pop(next(iter(self._cache)))
                self._cache[cache_key] = classification_result
            
            return classification_result
                
        except Exception as e:
            print(f"[InstructionClassifier] GPT API error: {e}")
            self.stats["heuristic_fallbacks"] += 1
            return self._heuristic_classify(transcribed_text)
    
    def _heuristic_classify(self, text: str) -> Tuple[str, float]:
        """Fallback heuristic classification when both RoBERTa and API unavailable."""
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
    
    def get_stats(self) -> dict:
        """Get classification statistics."""
        return dict(self.stats)
    
    def load_roberta(self) -> bool:
        """Pre-load RoBERTa model (optional, for faster first classification)."""
        if self.roberta:
            return self.roberta.load_model()
        return False


class MockInstructionClassifier(InstructionClassifier):
    """Mock classifier for testing."""
    
    def __init__(self, **kwargs):
        # Don't call parent init to avoid API setup
        self.client = None
        self.roberta = None
        self.use_roberta = False
        self._mock_responses = {}
        self.stats = {
            "roberta_classifications": 0,
            "gpt_fallbacks": 0,
            "heuristic_fallbacks": 0
        }
    
    def set_mock_response(self, text: str, classification: str):
        """Set mock response for specific text."""
        self._mock_responses[text.lower()] = classification
    
    def classify(self, transcribed_text: str) -> Tuple[str, float]:
        """Return mock classification."""
        if not transcribed_text or len(transcribed_text.strip()) < 3:
            return ("CHITCHAT", 1.0)
        
        text_lower = transcribed_text.lower().strip()
        
        # Check filler words
        filler_words = {"hmm", "uh", "um", "okay", "ok", "yeah", "yes", "no", "mhm", "ah", "oh"}
        if text_lower in filler_words:
            return ("CHITCHAT", 1.0)
        
        if text_lower in self._mock_responses:
            return (self._mock_responses[text_lower], 0.95)
        
        # Use heuristic for unmocked text
        return self._heuristic_classify(transcribed_text)
