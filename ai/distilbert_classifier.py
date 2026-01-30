# ============================================================
# PhantomKey v6.0 - DistilBERT Classifier
# ============================================================
# Lightweight DistilBERT for coding instruction classification.
# Faster than RoBERTa with good accuracy.
# ============================================================

import os
import re
from typing import Tuple, Optional

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


class DistilBERTClassifier:
    """
    DistilBERT classifier for coding instruction detection.
    
    Lightweight and fast - uses zero-shot classification pipeline.
    """
    
    # Candidate labels for zero-shot classification
    CODING_LABEL = "coding problem or programming task"
    CHITCHAT_LABEL = "casual conversation"
    
    def __init__(
        self,
        model_name: Optional[str] = None,
        coding_threshold: float = 0.6,
        uncertain_threshold: float = 0.35,
        device: str = "cpu"
    ):
        """
        Initialize DistilBERT classifier.
        
        Args:
            model_name: HuggingFace model name
            coding_threshold: Confidence threshold for CODING
            uncertain_threshold: Below this -> CHITCHAT
            device: "cpu" or "cuda"
        """
        self.model_name = model_name or os.getenv(
            "DISTILBERT_MODEL_PATH", 
            "typeform/distilbert-base-uncased-mnli"
        )
        self.coding_threshold = coding_threshold
        self.uncertain_threshold = uncertain_threshold
        self.device = device
        
        self._classifier = None
        self._model_loaded = False
    
    def load_model(self) -> bool:
        """
        Load the DistilBERT model.
        
        Returns:
            True if model loaded successfully, False otherwise.
        """
        if self._model_loaded:
            return True
        
        try:
            from transformers import pipeline
            
            print(f"[DistilBERTClassifier] Loading model: {self.model_name}")
            
            self._classifier = pipeline(
                "zero-shot-classification",
                model=self.model_name,
                device=0 if self.device == "cuda" else -1
            )
            
            self._model_loaded = True
            print(f"[DistilBERTClassifier] ✓ Model loaded (device: {self.device})")
            return True
            
        except ImportError as e:
            print(f"[DistilBERTClassifier] Missing dependency: {e}")
            print("[DistilBERTClassifier] Install with: pip install transformers torch")
            return False
        except Exception as e:
            print(f"[DistilBERTClassifier] Failed to load model: {e}")
            return False
    
    def is_model_loaded(self) -> bool:
        """Check if model is loaded."""
        return self._model_loaded
    
    def classify(self, text: str) -> Tuple[str, float]:
        """
        Classify text as CODING, CHITCHAT, or UNCERTAIN.
        
        Returns:
            Tuple of (classification, confidence)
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
                return self._heuristic_classify(text)
        
        try:
            # Run zero-shot classification
            result = self._classifier(
                text,
                candidate_labels=[self.CODING_LABEL, self.CHITCHAT_LABEL],
                hypothesis_template="This text is about {}."
            )
            
            # Get scores
            labels = result["labels"]
            scores = result["scores"]
            coding_idx = labels.index(self.CODING_LABEL)
            coding_confidence = scores[coding_idx]
            
            # Apply threshold logic
            if coding_confidence >= self.coding_threshold:
                return ("CODING", coding_confidence)
            elif coding_confidence > self.uncertain_threshold:
                return ("UNCERTAIN", coding_confidence)
            else:
                return ("CHITCHAT", 1 - coding_confidence)
                
        except Exception as e:
            print(f"[DistilBERTClassifier] Classification error: {e}")
            return self._heuristic_classify(text)
    
    def _heuristic_classify(self, text: str) -> Tuple[str, float]:
        """Fallback heuristic classification."""
        text_lower = text.lower()
        
        strong_keywords = [
            "solve", "solution", "algorithm", "code", "coding", "problem",
            "implement", "write", "function", "given", "return", "array"
        ]
        
        for keyword in strong_keywords:
            if keyword in text_lower:
                return ("CODING", 0.80)
        
        return ("CHITCHAT", 0.70)


class MockDistilBERTClassifier(DistilBERTClassifier):
    """Mock classifier for testing."""
    
    def __init__(self, **kwargs):
        self._classifier = None
        self._model_loaded = True
        self._mock_responses = {}
        self.coding_threshold = kwargs.get("coding_threshold", 0.6)
        self.uncertain_threshold = kwargs.get("uncertain_threshold", 0.35)
    
    def load_model(self) -> bool:
        return True
    
    def set_mock_response(self, text: str, classification: str, confidence: float = 0.95):
        self._mock_responses[text.lower().strip()] = (classification, confidence)
    
    def classify(self, text: str) -> Tuple[str, float]:
        if not text or len(text.strip()) < 3:
            return ("CHITCHAT", 1.0)
        
        text_lower = text.lower().strip()
        if text_lower in self._mock_responses:
            return self._mock_responses[text_lower]
        
        return self._heuristic_classify(text)
