# ============================================================
# PhantomKey v6.0 - RoBERTa MNLI Zero-Shot Classifier
# ============================================================
# Local, fast intent classification using RoBERTa Large MNLI.
# No fine-tuning required - uses zero-shot classification.
# Model: FacebookAI/roberta-large-mnli
# ============================================================

import os
from typing import Tuple, Optional

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


class RoBERTaClassifier:
    """
    RoBERTa MNLI zero-shot classifier for coding instruction detection.
    
    Uses the zero-shot classification pipeline from Hugging Face transformers
    with roberta-large-mnli as the backbone model.
    
    Key Features:
    - Local CPU inference (~50-100ms per classification)
    - No API costs or network latency
    - Confidence scores for decision gating
    - Lazy model loading to avoid startup delay
    """
    
    # Candidate labels for zero-shot classification
    CODING_LABEL = "coding instruction for programming"
    CHITCHAT_LABEL = "casual conversation or chitchat"
    
    def __init__(
        self,
        model_name: Optional[str] = None,
        coding_threshold: Optional[float] = None,
        uncertain_threshold: Optional[float] = None,
        device: str = "cpu"
    ):
        """
        Initialize RoBERTa classifier.
        
        Args:
            model_name: HuggingFace model name (default: FacebookAI/roberta-large-mnli)
            coding_threshold: Confidence threshold for CODING (default: 0.6)
            uncertain_threshold: Below this -> CHITCHAT, between -> UNCERTAIN (default: 0.3)
            device: Device for inference ("cpu" or "cuda")
        """
        self.model_name = model_name or os.getenv(
            "ROBERTA_MODEL_PATH", 
            "FacebookAI/roberta-large-mnli"
        )
        self.coding_threshold = coding_threshold or float(
            os.getenv("ROBERTA_CODING_THRESHOLD", "0.6")
        )
        self.uncertain_threshold = uncertain_threshold or float(
            os.getenv("ROBERTA_UNCERTAIN_THRESHOLD", "0.3")
        )
        self.device = device
        
        self._classifier = None
        self._model_loaded = False
    
    def load_model(self) -> bool:
        """
        Lazy-load the RoBERTa model.
        
        Returns:
            True if model loaded successfully, False otherwise.
        """
        if self._model_loaded:
            return True
        
        try:
            from transformers import pipeline
            
            print(f"[RoBERTaClassifier] Loading model: {self.model_name}")
            print(f"[RoBERTaClassifier] This may take a moment on first run...")
            
            self._classifier = pipeline(
                "zero-shot-classification",
                model=self.model_name,
                device=0 if self.device == "cuda" else -1
            )
            
            self._model_loaded = True
            print(f"[RoBERTaClassifier] Model loaded successfully (device: {self.device})")
            return True
            
        except ImportError as e:
            print(f"[RoBERTaClassifier] Missing dependency: {e}")
            print("[RoBERTaClassifier] Install with: pip install transformers torch")
            return False
        except Exception as e:
            print(f"[RoBERTaClassifier] Failed to load model: {e}")
            return False
    
    def is_model_loaded(self) -> bool:
        """Check if model is loaded."""
        return self._model_loaded
    
    def classify(self, text: str) -> Tuple[str, float]:
        """
        Classify text as CODING, CHITCHAT, or UNCERTAIN.
        
        Args:
            text: The text to classify (e.g., from Whisper transcription)
            
        Returns:
            Tuple of (classification, confidence) where:
            - classification is "CODING", "CHITCHAT", or "UNCERTAIN"
            - confidence is 0.0-1.0
        """
        # Quick rejection for empty/short text
        if not text or len(text.strip()) < 3:
            return ("CHITCHAT", 1.0)
        
        # Quick rejection for filler words
        text_lower = text.strip().lower()
        filler_words = {"hmm", "uh", "um", "okay", "ok", "yeah", "yes", "no", "mhm", "ah", "oh"}
        if text_lower in filler_words:
            return ("CHITCHAT", 1.0)
        
        # Ensure model is loaded
        if not self._model_loaded:
            if not self.load_model():
                # Fallback to simple heuristic if model fails to load
                return self._heuristic_classify(text)
        
        try:
            # Run zero-shot classification
            result = self._classifier(
                text,
                candidate_labels=[self.CODING_LABEL, self.CHITCHAT_LABEL],
                hypothesis_template="This text is {}."
            )
            
            # Get scores for each label
            labels = result["labels"]
            scores = result["scores"]
            
            # Find coding label confidence
            coding_idx = labels.index(self.CODING_LABEL)
            coding_confidence = scores[coding_idx]
            
            # Apply threshold logic
            if coding_confidence >= self.coding_threshold:
                return ("CODING", coding_confidence)
            elif coding_confidence > self.uncertain_threshold:
                return ("UNCERTAIN", coding_confidence)
            else:
                # Return chitchat confidence (1 - coding_confidence)
                return ("CHITCHAT", 1 - coding_confidence)
                
        except Exception as e:
            print(f"[RoBERTaClassifier] Classification error: {e}")
            return self._heuristic_classify(text)
    
    def _heuristic_classify(self, text: str) -> Tuple[str, float]:
        """Fallback heuristic classification when model unavailable."""
        text_lower = text.lower()
        
        # Strong coding keywords (high confidence)
        strong_coding_keywords = [
            "solve", "solution", "optimized", "optimize", "algorithm", "code",
            "coding", "problem", "question", "implement", "write", "fix", "debug"
        ]
        
        for keyword in strong_coding_keywords:
            if keyword in text_lower:
                return ("CODING", 0.85)
        
        # Weaker coding keywords
        coding_keywords = [
            "use", "try", "add", "change", "make", "instead",
            "hashmap", "array", "vector", "list", "map", "set", "queue", "stack",
            "function", "method", "variable", "return", "loop",
            "bfs", "dfs", "dijkstra", "dynamic", "programming", "recursive",
            "o(n)", "complexity", "null", "initialize", "declare", "define",
            "sort", "search", "string", "integer", "boolean"
        ]
        
        for keyword in coding_keywords:
            if keyword in text_lower:
                return ("CODING", 0.65)
        
        return ("CHITCHAT", 0.75)


class MockRoBERTaClassifier(RoBERTaClassifier):
    """Mock RoBERTa classifier for testing without loading the actual model."""
    
    def __init__(self, **kwargs):
        # Don't call parent init to avoid any setup
        self._classifier = None
        self._model_loaded = True  # Pretend model is loaded
        self._mock_responses = {}
        self.coding_threshold = kwargs.get("coding_threshold", 0.6)
        self.uncertain_threshold = kwargs.get("uncertain_threshold", 0.3)
    
    def load_model(self) -> bool:
        """Mock load always succeeds."""
        return True
    
    def set_mock_response(self, text: str, classification: str, confidence: float = 0.95):
        """Set mock response for specific text."""
        self._mock_responses[text.lower().strip()] = (classification, confidence)
    
    def classify(self, text: str) -> Tuple[str, float]:
        """Return mock classification."""
        if not text or len(text.strip()) < 3:
            return ("CHITCHAT", 1.0)
        
        text_lower = text.lower().strip()
        
        # Check for filler words
        filler_words = {"hmm", "uh", "um", "okay", "ok", "yeah", "yes", "no", "mhm", "ah", "oh"}
        if text_lower in filler_words:
            return ("CHITCHAT", 1.0)
        
        # Return mock response if set
        if text_lower in self._mock_responses:
            return self._mock_responses[text_lower]
        
        # Use heuristic for unmocked text
        return self._heuristic_classify(text)
