# RoBERTa MNLI Intent Classifier Integration

Integrate a **local, fast RoBERTa MNLI zero-shot classifier** to replace the current Azure OpenAI-based instruction classifier. The new design uses RoBERTa as the primary classifier with GPT-4.1 as a fallback for uncertain predictions only.

## Architecture Overview

```
Whisper transcript
      ↓
RoBERTa MNLI zero-shot (LOCAL, ~50ms CPU)
      ↓
if CODING (confidence ≥ 0.6):
      → Dual-LLM code generation
elif UNCERTAIN (0.3 < confidence < 0.6):
      → GPT-4.1 classifier (backup)
else (confidence ≤ 0.3):
      → Ignore (CHITCHAT)
```

## Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| **RoBERTa Large MNLI** | Pre-trained on natural language inference, perfect for zero-shot classification |
| **No fine-tuning** | Zero-shot prompt engineering handles coding instructions effectively |
| **Local CPU inference** | Sub-100ms latency, no API costs, works offline |
| **Confidence thresholds** | Prevent false positives while allowing LLM fallback |
| **Debounce + cooldown** | Existing logic in `AudioProcessor` handles rate-limiting |

---

## Proposed Changes

### AI Module

#### [NEW] [roberta_classifier.py](file:///c:/Users/graph/Desktop/PhantomKey/ai/roberta_classifier.py)

New module for RoBERTa MNLI zero-shot classification:

- **`RoBERTaClassifier`** class
  - Uses `transformers` pipeline with `FacebookAI/roberta-large-mnli`
  - Candidate labels: `["coding instruction", "casual conversation"]`
  - Returns `(classification: str, confidence: float)` tuple
  - Lazy model loading to avoid startup delay
  - Configurable confidence thresholds

```python
# Core usage pattern
classifier = RoBERTaClassifier()
classification, confidence = classifier.classify("use a hashmap instead")
# → ("CODING", 0.87)
```

---

#### [MODIFY] [instruction_classifier.py](file:///c:/Users/graph/Desktop/PhantomKey/ai/instruction_classifier.py)

Refactor to use RoBERTa as primary classifier with GPT-4.1 fallback:

- Import and instantiate `RoBERTaClassifier`
- New `classify()` flow:
  1. Quick rejection for empty/filler text (unchanged)
  2. RoBERTa classification call
  3. If `confidence >= 0.6` → return result directly
  4. If `0.3 < confidence < 0.6` → call GPT-4.1 API as fallback
  5. If `confidence <= 0.3` → return CHITCHAT
- Add configuration for thresholds via environment variables:
  - `ROBERTA_CODING_THRESHOLD=0.6`
  - `ROBERTA_UNCERTAIN_THRESHOLD=0.3`

---

### Dependencies

#### [MODIFY] [requirements.txt](file:///c:/Users/graph/Desktop/PhantomKey/requirements.txt)

Add Hugging Face transformers for RoBERTa:

```diff
 # Phase 5: Audio Processing (Local Whisper)
 faster-whisper>=0.10.0
 soundcard>=0.4.2
 numpy>=1.24.0,<2.0.0

+# Phase 5.1: Local Intent Classification (RoBERTa MNLI)
+transformers>=4.35.0
+torch>=2.0.0
+sentencepiece>=0.1.99
```

---

### Tests

#### [MODIFY] [test_instruction_classifier.py](file:///c:/Users/graph/Desktop/PhantomKey/tests/test_instruction_classifier.py)

Add tests for RoBERTa classifier:

- `test_roberta_coding_detection()` - Test known coding phrases
- `test_roberta_chitchat_detection()` - Test casual conversation
- `test_roberta_confidence_thresholds()` - Verify threshold gating
- `test_roberta_fallback_to_gpt()` - Verify uncertain cases trigger fallback
- `test_roberta_model_loading()` - Verify lazy loading works

#### [NEW] [test_roberta_classifier.py](file:///c:/Users/graph/Desktop/PhantomKey/tests/test_roberta_classifier.py)

Standalone tests for the new RoBERTa classifier module:

- Test model loading and initialization
- Test classification accuracy on sample phrases
- Test confidence score ranges
- Performance benchmarks (should be <100ms per inference)

---

### Configuration

#### [MODIFY] [.env.example](file:///c:/Users/graph/Desktop/PhantomKey/.env.example)

Add RoBERTa configuration options:

```env
# RoBERTa Intent Classifier Settings
ROBERTA_CODING_THRESHOLD=0.6      # Confidence threshold for CODING
ROBERTA_UNCERTAIN_THRESHOLD=0.3   # Below this → CHITCHAT, between → GPT fallback
ROBERTA_MODEL_PATH=               # Optional: local model path (default: download from HuggingFace)
```

---

## Module Interface

```python
# ai/roberta_classifier.py
class RoBERTaClassifier:
    def __init__(
        self,
        model_name: str = "FacebookAI/roberta-large-mnli",
        coding_threshold: float = 0.6,
        uncertain_threshold: float = 0.3,
        device: str = "cpu"
    ):
        ...
    
    def load_model(self) -> bool:
        """Lazy-load the model. Returns True if successful."""
    
    def classify(self, text: str) -> Tuple[str, float]:
        """
        Classify text as CODING or CHITCHAT.
        
        Returns:
            (classification, confidence) where:
            - classification is "CODING", "CHITCHAT", or "UNCERTAIN"
            - confidence is 0.0-1.0
        """
    
    def is_model_loaded(self) -> bool:
        """Check if model is loaded."""
```

---

## Verification Plan

### Automated Tests

**1. Run existing classifier tests:**
```powershell
cd c:\Users\graph\Desktop\PhantomKey
pytest tests/test_instruction_classifier.py -v
```

**2. Run new RoBERTa-specific tests:**
```powershell
pytest tests/test_roberta_classifier.py -v
```

**3. Run full audio pipeline tests:**
```powershell
pytest tests/test_audio_processor.py -v
```

### Manual Verification

**1. Test RoBERTa classification in isolation:**
```powershell
python -c "from ai.roberta_classifier import RoBERTaClassifier; c = RoBERTaClassifier(); print(c.classify('use a hashmap instead'))"
```

Expected output: `("CODING", 0.8+)`

**2. Test full pipeline with audio:**
```powershell
python main.py --audio --debug
```
Then speak coding instructions (e.g., "solve this problem using dynamic programming") and verify:
- RoBERTa classifies with confidence
- High-confidence results trigger code generation
- Low-confidence results are silently ignored
- Uncertain results fall back to GPT-4.1

**3. Performance benchmark:**
```powershell
python -c "
from ai.roberta_classifier import RoBERTaClassifier
import time
c = RoBERTaClassifier()
c.load_model()
phrases = ['use a hashmap', 'how is the weather', 'add error handling', 'hello there']
for phrase in phrases:
    start = time.time()
    result = c.classify(phrase)
    elapsed = (time.time() - start) * 1000
    print(f'{phrase}: {result} ({elapsed:.0f}ms)')
"
```

Expected: Each classification should take <100ms on CPU.

---

## Files Summary

| File | Action | Purpose |
|------|--------|---------|
| `ai/roberta_classifier.py` | **NEW** | RoBERTa MNLI zero-shot classifier |
| `ai/instruction_classifier.py` | MODIFY | Use RoBERTa primary + GPT fallback |
| `requirements.txt` | MODIFY | Add transformers, torch |
| `.env.example` | MODIFY | Add threshold config |
| `tests/test_roberta_classifier.py` | **NEW** | RoBERTa unit tests |
| `tests/test_instruction_classifier.py` | MODIFY | Add integration tests |

---

## Notes

- **First load** of RoBERTa model will download ~1.4GB from HuggingFace
- Subsequent loads use cached model (~2-3 second startup)
- Model runs on CPU by default (GPU optional via `device="cuda"`)
- The `transformers` library will show a progress bar during download
