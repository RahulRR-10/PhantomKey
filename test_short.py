import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import time
from core.audio_processor import AudioProcessor, ProcessorState
from ai.local_whisper import MockLocalWhisper
from ai.instruction_classifier import MockInstructionClassifier

detected = []
iteration = [0]

# Monkey-patch to add more debug output
original_init = AudioProcessor.__init__

def patched_init(self, *args, **kwargs):
    original_init(self, *args, **kwargs)
    self._original_transcription_loop = self._transcription_loop
    
    def traced_loop():
        import time as t
        
        while self._running:
            if self._paused:
                t.sleep(0.1)
                continue
            
            transcript = self.whisper.transcribe()
            current_time = t.time()
            
            iteration[0] += 1
            print(f"\n[TRACE {iteration[0]}] State: {self._state}, Transcript: '{transcript}'")
            
            if not transcript or not transcript.strip():
                t.sleep(0.1)
                continue
            
            # Only trace IDLE state
            if self._state == ProcessorState.IDLE:
                token_count = len(transcript.split())
                print(f"[TRACE] Token count: {token_count}")
                
                if token_count < 3:
                    print(f"[TRACE] Skipping - too few tokens")
                    continue
                
                # Run detection
                is_problem, confidence = self._detect_intent(transcript)
                print(f"[TRACE] is_problem={is_problem}, confidence={confidence:.0%}")
                
                # Check short question
                is_short, reason = self._is_short_question(transcript)
                print(f"[TRACE] is_short={is_short}, reason={reason}")
                
                if is_problem and is_short:
                    print(f"[TRACE] >>> SHOULD TRIGGER FAST PATH <<<")
                    self._execute_action_async(transcript)
                    print(f"[TRACE] After execute, state: {self._state}")
                else:
                    print(f"[TRACE] Going to paragraph mode")
                    self._state = ProcessorState.PROBLEM_ACCUMULATING
                    self._problem_buffer = transcript
            
            t.sleep(self.transcription_interval)
    
    self._transcription_loop = traced_loop

AudioProcessor.__init__ = patched_init

def on_instruction(text):
    print(f"\n=== CALLBACK FIRED: {text} ===\n")
    detected.append(text)

whisper = MockLocalWhisper()
classifier = MockInstructionClassifier()
whisper.set_mock_transcripts(["reverse a string"])

processor = AudioProcessor(
    local_whisper=whisper,
    classifier=classifier,
    on_coding_instruction=on_instruction,
    transcription_interval=0.1,
    debug=True
)

processor.start()
time.sleep(1.5)
processor.stop()

print(f"\n\n========== RESULT ==========")
print(f"Detected: {detected}")
print(f"Count: {len(detected)}")
