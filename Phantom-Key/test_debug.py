from core.audio_processor import AudioProcessor

class MockWhisper:
    def load_model(self): return True
class MockClassifier:
    def load_model(self): pass
    def classify(self, t): return ('CODING', 0.8)

p = AudioProcessor(MockWhisper(), MockClassifier())

# Test heuristics
text = "reverse this string"
is_coding, conf = p._structural_heuristics(text)
print(f"Heuristics: is_coding={is_coding}, conf={conf:.0%}")

# Test short question
is_short, reason = p._is_short_question(text)
print(f"Short question: is_short={is_short}, reason={reason}")

# Test detect_intent
is_problem, confidence = p._detect_intent(text)
print(f"Detect intent: is_problem={is_problem}, confidence={confidence:.0%}")
