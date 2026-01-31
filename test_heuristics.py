from core.audio_processor import AudioProcessor

class MockWhisper:
    def load_model(self): return True
class MockClassifier:
    def load_model(self): pass
    def classify(self, t): return ('CODING', 0.8)

p = AudioProcessor(MockWhisper(), MockClassifier())

tests = [
    ('Give me the code for how we would do this', True),
    ('function that can determine if a', True),
    ('The string is a palindrome', True),
    ('classic string problem', True),
    ('I am looking for a function that', True),
    ('determine if the string', True),
    ('check if a binary tree', True),
    ('how are you doing', False),
    ('before we get started', False),
    ('moving on from the system decision', False),
]

print('Testing EXACT phrases from failed log:')
print('=' * 60)
for text, expected in tests:
    is_coding, conf = p._structural_heuristics(text)
    status = 'PASS' if is_coding == expected else 'FAIL'
    print(f'{status} [{conf:.0%}] "{text}"')
