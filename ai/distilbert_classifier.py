# ============================================================
# PhantomKey v6.0 - DistilBERT Classifier
# ============================================================
# Lightweight DistilBERT for coding instruction classification.
# Supports CPU and GPU (CUDA) acceleration with graceful fallback.
# ============================================================

import os
import re
from typing import Tuple, Optional

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Import GPU utilities for device detection
try:
    from utils.gpu_utils import get_device_for_classifier, detect_gpu, move_model_to_device
    GPU_UTILS_AVAILABLE = True
except ImportError:
    GPU_UTILS_AVAILABLE = False


class DistilBERTClassifier:
    """
    DistilBERT classifier for coding instruction detection.
    
    Lightweight and fast - uses zero-shot classification pipeline.
    Supports CPU and GPU (CUDA) with automatic device detection.
    """
    
    # Candidate labels for zero-shot classification
    CODING_LABEL = "coding problem or programming task"
    CHITCHAT_LABEL = "casual conversation"
    
    def __init__(
        self,
        model_name: Optional[str] = None,
        coding_threshold: float = 0.6,
        uncertain_threshold: float = 0.35,
        device: str = "auto"
    ):
        """
        Initialize DistilBERT classifier.
        
        Args:
            model_name: HuggingFace model name
            coding_threshold: Confidence threshold for CODING
            uncertain_threshold: Below this -> CHITCHAT
            device: "auto" (use gpu_utils), "cpu", or "cuda"
        """
        self.model_name = model_name or os.getenv(
            "DISTILBERT_MODEL_PATH", 
            "typeform/distilbert-base-uncased-mnli"
        )
        self.coding_threshold = coding_threshold
        self.uncertain_threshold = uncertain_threshold
        
        # Resolve device setting
        if device == "auto":
            if GPU_UTILS_AVAILABLE:
                self.device = get_device_for_classifier()
            else:
                self.device = "cpu"
        else:
            self.device = device
        
        self._classifier = None
        self._model_loaded = False
        self._actual_device = None  # Track actual device after loading
    
    def load_model(self) -> bool:
        """
        Load the DistilBERT model.
        
        Returns:
            True if model loaded successfully, False otherwise.
        """
        if self._model_loaded:
            return True
        
        try:
            import os
            # Force PyTorch backend (prevent TensorFlow loading)
            os.environ['USE_TF'] = '0'
            os.environ['USE_TORCH'] = '1'
            
            from transformers import pipeline
            import torch
            
            # Determine device index for transformers pipeline
            # pipeline uses -1 for CPU, 0+ for CUDA devices
            if self.device == "cpu":
                device_idx = -1
            elif self.device.startswith("cuda"):
                # Extract device index from "cuda:N" or use 0 for plain "cuda"
                if ":" in self.device:
                    try:
                        device_idx = int(self.device.split(":")[1])
                    except (ValueError, IndexError):
                        device_idx = 0
                else:
                    device_idx = 0
            else:
                device_idx = -1  # Default to CPU for unknown
            
            print(f"[DistilBERTClassifier] Loading model: {self.model_name}")
            print(f"[DistilBERTClassifier] Target device: {self.device}")
            
            try:
                self._classifier = pipeline(
                    "zero-shot-classification",
                    model=self.model_name,
                    device=device_idx,
                    framework="pt"  # Force PyTorch
                )
                self._actual_device = self.device
                
            except RuntimeError as cuda_err:
                # CUDA-specific errors - fallback to CPU
                error_msg = str(cuda_err).lower()
                if "cuda" in error_msg or "device" in error_msg or "memory" in error_msg:
                    print(f"[DistilBERTClassifier] GPU error: {cuda_err}")
                    print("[DistilBERTClassifier] Falling back to CPU...")
                    self._classifier = pipeline(
                        "zero-shot-classification",
                        model=self.model_name,
                        device=-1,  # Force CPU
                        framework="pt"  # Force PyTorch
                    )
                    self._actual_device = "cpu"
                else:
                    raise
            
            self._model_loaded = True
            print(f"[DistilBERTClassifier] ✓ Model loaded (device: {self._actual_device})")
            return True
            
        except ImportError as e:
            print(f"[DistilBERTClassifier] Missing dependency: {e}")
            print("[DistilBERTClassifier] Install with: pip install transformers torch")
            return False
        except Exception as e:
            print(f"[DistilBERTClassifier] Failed to load model: {e}")
            # Last resort fallback to CPU
            if self.device != "cpu":
                print("[DistilBERTClassifier] Attempting CPU fallback...")
                try:
                    import os
                    os.environ['USE_TF'] = '0'
                    os.environ['USE_TORCH'] = '1'
                    from transformers import pipeline
                    self._classifier = pipeline(
                        "zero-shot-classification",
                        model=self.model_name,
                        device=-1,
                        framework="pt"  # Force PyTorch
                    )
                    self._actual_device = "cpu"
                    self._model_loaded = True
                    print("[DistilBERTClassifier] ✓ Fallback successful - running on CPU")
                    return True
                except Exception as fallback_err:
                    print(f"[DistilBERTClassifier] CPU fallback also failed: {fallback_err}")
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
