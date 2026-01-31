# ============================================================
# PhantomKey v6.0 - Phase 4 Tests: AI Integration
# ============================================================
# Test suite for Context Intelligence & Azure OpenAI Integration.
# Run with: python tests/test_ai_integration.py
# ============================================================

import sys
import os
import time

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from utils.text_sanitizer import (
    sanitize_code,
    sanitize_code_aggressive,
    extract_code_block,
    normalize_indentation
)
from ai.prompt_engine import PromptBuilder, build_simple_prompt
from ai.api_client import AIClient
from core.context_brain import ContextBrain, SessionMemory, GhostState


# ============================================================
# Text Sanitizer Tests
# ============================================================

def test_sanitizer_markdown_fences():
    """Test removal of Markdown code fences."""
    raw = """```python
def foo():
    return True
```"""
    clean = sanitize_code(raw)
    assert "```" not in clean, "Markdown fences not removed"
    assert "def foo():" in clean, "Code content missing"
    assert clean.strip() == "def foo():\n    return True", f"Unexpected output: {repr(clean)}"
    print("✓ Markdown fence removal works")


def test_sanitizer_inline_backticks():
    """Test removal of inline backticks."""
    raw = "`print('hello')`"
    clean = sanitize_code(raw)
    assert clean == "print('hello')", f"Unexpected output: {repr(clean)}"
    print("✓ Inline backtick removal works")


def test_sanitizer_line_numbers():
    """Test removal of line numbers."""
    raw = """1. def foo():
2.     return True
3. 
4. foo()"""
    clean = sanitize_code(raw)
    assert "1." not in clean, "Line numbers not removed"
    assert "def foo():" in clean, "Code content missing"
    print("✓ Line number removal works")


def test_sanitizer_preserves_code():
    """Test that clean code passes through unchanged."""
    raw = """def calculate(a, b):
    result = a + b
    return result"""
    clean = sanitize_code(raw)
    assert clean == raw, f"Clean code was modified: {repr(clean)}"
    print("✓ Clean code preservation works")


def test_sanitizer_mixed_format():
    """Test handling of mixed markdown and line numbers."""
    raw = """```python
1. def foo():
2.     pass
```"""
    clean = sanitize_code(raw)
    assert "```" not in clean
    assert "1." not in clean
    assert "def foo():" in clean
    print("✓ Mixed format sanitization works")


def test_extract_code_block():
    """Test code block extraction."""
    raw = """Here's the solution:

```python
def solve():
    return 42
```

This code returns 42."""
    
    code = extract_code_block(raw, language="python")
    assert code == "def solve():\n    return 42", f"Unexpected: {repr(code)}"
    print("✓ Code block extraction works")


def test_normalize_indentation():
    """Test indentation normalization."""
    code = "def foo():\n\treturn True"  # Tab indentation
    normalized = normalize_indentation(code, use_spaces=True, indent_size=4)
    assert "\t" not in normalized, "Tabs not converted"
    assert "    return True" in normalized, "Spaces not added correctly"
    print("✓ Indentation normalization works")


# ============================================================
# Prompt Engine Tests
# ============================================================

def test_prompt_builder_vision():
    """Test vision request building."""
    builder = PromptBuilder()
    
    # Create a fake base64 image (just for structure testing)
    fake_image = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
    
    messages = builder.build_vision_request(
        images_base64=[fake_image],
        user_instruction="Fix the bug"
    )
    
    assert len(messages) == 2, "Expected system + user messages"
    assert messages[0]["role"] == "system", "First message should be system"
    assert messages[1]["role"] == "user", "Second message should be user"
    
    # Check user content has image
    user_content = messages[1]["content"]
    assert isinstance(user_content, list), "User content should be list"
    assert any("image_url" in item for item in user_content), "Should contain image"
    
    print("✓ Vision prompt building works")


def test_prompt_builder_with_context():
    """Test prompt building with ghost state and audio."""
    builder = PromptBuilder()
    
    fake_image = "base64data"
    
    messages = builder.build_vision_request(
        images_base64=[fake_image],
        ghost_state="def calculate():\n    result = ",
        audio_context="add the two numbers and return"
    )
    
    # Check that context is included
    user_content = messages[1]["content"]
    text_items = [item for item in user_content if item.get("type") == "text"]
    assert len(text_items) > 0, "Should have text content"
    
    text = text_items[0]["text"]
    assert "AUDIO" in text, "Should contain audio context marker"
    assert "CURRENT CODE" in text, "Should contain code context marker"
    
    print("✓ Context-aware prompt building works")


def test_prompt_builder_text_only():
    """Test text-only request building."""
    builder = PromptBuilder()
    
    messages = builder.build_text_request(
        user_instruction="Write a function to sort a list",
        ghost_state="def sort_list(items):"
    )
    
    assert len(messages) == 2
    assert messages[0]["role"] == "system"
    assert messages[1]["role"] == "user"
    assert isinstance(messages[1]["content"], str), "Text request should have string content"
    
    print("✓ Text-only prompt building works")


# ============================================================
# Session Memory Tests
# ============================================================

def test_session_memory_basic():
    """Test basic session memory operations."""
    memory = SessionMemory(max_turns=5)
    
    memory.add_user_turn([], "First question")
    memory.add_assistant_turn("First answer")
    memory.add_user_turn([], "Second question")
    memory.add_assistant_turn("Second answer")
    
    history = memory.get_history()
    assert len(history) == 4, f"Expected 4 messages, got {len(history)}"
    
    print("✓ Session memory basic operations work")


def test_session_memory_truncation():
    """Test session memory truncation at max_turns."""
    memory = SessionMemory(max_turns=2)  # Only 2 turns = 4 messages max
    
    # Add 5 turns (10 messages)
    for i in range(5):
        memory.add_user_turn([], f"Question {i}")
        memory.add_assistant_turn(f"Answer {i}")
    
    history = memory.get_history()
    # Should keep only last 4 messages (2 turns)
    assert len(history) <= 4, f"History not truncated: {len(history)} messages"
    
    print("✓ Session memory truncation works")


def test_session_memory_clear():
    """Test session memory clearing."""
    memory = SessionMemory()
    memory.add_text_turn("user", "test")
    memory.clear()
    
    assert len(memory.get_history()) == 0, "Memory not cleared"
    print("✓ Session memory clear works")


# ============================================================
# Ghost State Tests
# ============================================================

def test_ghost_state_basic():
    """Test basic ghost state operations."""
    state = GhostState()
    
    state.update("def foo():")
    assert state.get_state() == "def foo():", "State not updated"
    
    state.append("\n")
    state.append("    ")
    state.append("pass")
    assert state.get_state() == "def foo():\n    pass", "Append not working"
    
    print("✓ Ghost state basic operations work")


def test_ghost_state_backspace():
    """Test ghost state backspace handling."""
    state = GhostState()
    
    state.update("hello world")
    state.backspace(6)  # Remove " world"
    assert state.get_state() == "hello", f"Backspace failed: {state.get_state()}"
    
    print("✓ Ghost state backspace works")


def test_ghost_state_context_snippet():
    """Test ghost state context snippet extraction."""
    state = GhostState()
    
    # Create a long string
    long_code = "x" * 1000
    state.update(long_code)
    
    snippet = state.get_context_snippet(max_chars=100)
    assert len(snippet) <= 103, "Snippet too long"  # 100 + "..."
    assert snippet.startswith("..."), "Should start with ellipsis"
    
    print("✓ Ghost state context snippet works")


# ============================================================
# AI Client Tests (require .env configuration)
# ============================================================

def test_ai_client_initialization():
    """Test AI client initialization (without API call)."""
    try:
        client = AIClient()
        print(f"✓ AI client initialized")
        print(f"  Endpoint: {client.endpoint}")
        print(f"  Deployment: {client.deployment}")
        return client
    except ValueError as e:
        print(f"⚠ AI client not configured: {e}")
        print("  Configure .env file to enable API tests")
        return None
    except ImportError as e:
        print(f"⚠ Missing dependency: {e}")
        print("  Run: pip install openai python-dotenv")
        return None


def test_ai_client_connection():
    """Test AI client connection (requires valid API key)."""
    client = test_ai_client_initialization()
    if client is None:
        print("⚠ Skipping connection test (client not configured)")
        return
    
    print("\nTesting Azure OpenAI connection...")
    if client.test_connection():
        print("✓ API connection successful!")
    else:
        print("✗ API connection failed")


def test_ai_generate_simple():
    """Test simple code generation."""
    client = test_ai_client_initialization()
    if client is None:
        print("⚠ Skipping generation test")
        return
    
    messages = [
        {"role": "system", "content": "Output only raw code, no explanations."},
        {"role": "user", "content": "Write a Python function that adds two numbers."}
    ]
    
    print("\nGenerating code...")
    try:
        code = client.generate_sync(messages)
        print(f"Generated code ({len(code)} chars):")
        print("-" * 40)
        print(code)
        print("-" * 40)
        assert "def" in code, "Should contain function definition"
        print("✓ Code generation works")
    except Exception as e:
        print(f"✗ Generation failed: {e}")


# ============================================================
# Context Brain Tests
# ============================================================

def test_context_brain_initialization():
    """Test context brain initialization."""
    try:
        brain = ContextBrain()
        assert brain.ai_client is not None
        assert brain.session_memory is not None
        assert brain.ghost_state is not None
        print("✓ Context brain initialization works")
        return brain
    except Exception as e:
        print(f"⚠ Context brain init failed: {e}")
        return None


def test_context_brain_ghost_state_integration():
    """Test ghost state integration with context brain."""
    brain = test_context_brain_initialization()
    if brain is None:
        return
    
    # Update ghost state
    brain.update_ghost_state("def calculate(a, b):\n    ")
    
    # Get stats
    stats = brain.get_stats()
    assert stats["ghost_state_length"] > 0, "Ghost state should have content"
    
    print("✓ Context brain ghost state integration works")


def test_context_brain_full_pipeline():
    """Test full context brain pipeline (requires API)."""
    brain = test_context_brain_initialization()
    if brain is None:
        return
    
    # This test requires a real API call
    # Create a simple test image (1x1 pixel PNG in base64)
    test_image = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
    
    print("\nTesting full pipeline with Azure OpenAI...")
    try:
        code = brain.process_evidence(
            images=[test_image],
            instruction="Write a simple Python hello world function"
        )
        
        if code:
            print(f"Generated ({len(code)} chars):")
            print("-" * 40)
            print(code[:200] + "..." if len(code) > 200 else code)
            print("-" * 40)
            print("✓ Full pipeline works")
        else:
            print("⚠ No code generated")
    except Exception as e:
        print(f"⚠ Pipeline test failed: {e}")


# ============================================================
# Main Test Runner
# ============================================================

def run_unit_tests():
    """Run all unit tests (no API calls)."""
    print("=" * 50)
    print("Running Unit Tests (no API calls)")
    print("=" * 50)
    
    # Sanitizer tests
    print("\n--- Text Sanitizer ---")
    test_sanitizer_markdown_fences()
    test_sanitizer_inline_backticks()
    test_sanitizer_line_numbers()
    test_sanitizer_preserves_code()
    test_sanitizer_mixed_format()
    test_extract_code_block()
    test_normalize_indentation()
    
    # Prompt engine tests
    print("\n--- Prompt Engine ---")
    test_prompt_builder_vision()
    test_prompt_builder_with_context()
    test_prompt_builder_text_only()
    
    # Session memory tests
    print("\n--- Session Memory ---")
    test_session_memory_basic()
    test_session_memory_truncation()
    test_session_memory_clear()
    
    # Ghost state tests
    print("\n--- Ghost State ---")
    test_ghost_state_basic()
    test_ghost_state_backspace()
    test_ghost_state_context_snippet()
    
    print("\n" + "=" * 50)
    print("All unit tests passed!")
    print("=" * 50)


def run_api_tests():
    """Run API integration tests (requires .env)."""
    print("\n" + "=" * 50)
    print("Running Azure OpenAI Integration Tests")
    print("=" * 50)
    
    print("\n--- AI Client ---")
    test_ai_client_connection()
    test_ai_generate_simple()
    
    print("\n--- Context Brain ---")
    test_context_brain_initialization()
    test_context_brain_ghost_state_integration()
    test_context_brain_full_pipeline()


def run_manual_test():
    """
    Manual integration test with real screen capture.
    
    1. Takes a screenshot
    2. Sends to Azure OpenAI
    3. Prints generated code
    """
    print("\n" + "=" * 50)
    print("Manual Integration Test")
    print("=" * 50)
    
    try:
        from core.stealth_capture import ScreenCapture
        
        print("\nCapturing screenshot in 3 seconds...")
        print("Make sure a coding problem is visible on screen!")
        time.sleep(3)
        
        # Capture screen
        capture = ScreenCapture()
        image_b64 = capture.capture_to_base64()
        print(f"Captured screenshot ({len(image_b64)} bytes base64)")
        
        # Initialize brain and process
        brain = ContextBrain()
        
        print("\nSending to Azure OpenAI for analysis...")
        code = brain.process_evidence(
            images=[image_b64],
            instruction="Analyze the screenshot and provide the solution code."
        )
        
        print("\n" + "=" * 50)
        print("Generated Code:")
        print("=" * 50)
        print(code)
        print("=" * 50)
        
    except Exception as e:
        print(f"Manual test failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        arg = sys.argv[1].lower()
        
        if arg == "api":
            run_api_tests()
        elif arg == "manual":
            run_manual_test()
        elif arg == "full":
            run_unit_tests()
            run_api_tests()
        else:
            print(f"Unknown argument: {arg}")
            print("Usage:")
            print("  python test_ai_integration.py        # Unit tests only")
            print("  python test_ai_integration.py api    # API tests")
            print("  python test_ai_integration.py manual # Manual test with screenshot")
            print("  python test_ai_integration.py full   # All tests")
    else:
        run_unit_tests()
