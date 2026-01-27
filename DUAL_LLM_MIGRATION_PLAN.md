# PhantomKey Dual-LLM Migration Plan

## Overview

Migrating from single Azure OpenAI deployment to **dual-LLM architecture**:

| Model | Role | Deployment Name |
|-------|------|-----------------|
| **GPT-4o** | Vision & Extraction | `gpt-4o` |
| **GPT-4.1** | Coding & Navigation | `gpt-4.1` |

**Test Targets:** Notepad (DUMB), LeetCode (SMART), GFG (SMART)

---

## Current Architecture

```
Screenshot → prompt_engine.py → api_client.py (single 4o) → Code Output
                    ↑
        context_brain.py (orchestration)
```

**Current files:**
- `ai/api_client.py` - Single `AIClient` class
- `ai/prompt_engine.py` - `SYSTEM_PROMPT_CODE` (massive, does both vision + coding)
- `core/context_brain.py` - `process_evidence()` orchestrates everything
- `utils/brace_converter.py` - Post-processes `}` to `[NAV:DOWN]`

---

## New Architecture (Two-Stage Pipeline)

```
┌─────────────────────────────────────────┐
│          STAGE 1: VISION (GPT-4o)       │
│  - Read code from screenshot            │
│  - Detect cursor position (red box)     │
│  - Identify IDE mode (SMART/DUMB)       │
│  - Extract problem statement            │
└─────────────┬───────────────────────────┘
              │ JSON Output
              ▼
┌─────────────────────────────────────────┐
│          STAGE 2: CODING (GPT-4.1)      │
│  - Generate missing code                │
│  - Handle navigation tokens             │
│  - Respect scope boundaries             │
└─────────────────────────────────────────┘
```

---

## Task Division

### GPT-4o (Vision) - Extract Context from Screenshot

| Task | Output Field |
|------|--------------|
| Read cursor line/column | `cursor.line`, `cursor.column` |
| Detect partial statement | `cursor.is_mid_statement` |
| Extract visible code | `visible_code.content` |
| Identify platform | `ide.platform` |
| Detect IDE mode | `ide.mode` (SMART/DUMB) |
| Find next line after cursor | `next_line_content` |

### GPT-4.1 (Coding) - Generate Code from JSON

| Task | Notes |
|------|-------|
| Complete code from cursor | Uses `visible_code` to avoid repeats |
| Output `[CONFIG:SMART_IDE]` or `[CONFIG:DUMB_IDE]` | Based on `ide.mode` |
| Add `[NAV:DOWN]` for closures | Only in SMART mode |
| Handle `};` class boundaries | Check `next_line_content` |

---

## IDE Mode Reference (Test Targets)

| Platform | IDE Mode | Auto-Indent | Auto-Bracket |
|----------|----------|-------------|--------------|
| **LeetCode** | SMART | ✅ Yes | ✅ Yes |
| **GeeksforGeeks** | SMART | ✅ Yes | ✅ Yes |
| **Notepad** | DUMB | ❌ No | ❌ No |

### SMART vs DUMB Behavior

| Feature | SMART_IDE | DUMB_IDE |
|---------|-----------|----------|
| Leading whitespace | Strip (IDE handles) | Preserve exactly |
| `}` handling | `[NAV:DOWN]` to skip auto-brace | Type `}` literally |
| `};` handling | `[NAV:DOWN]` + type `;` | Type `};` literally |

**Detection cues for 4o:**
- Line numbers in gutter → SMART
- Syntax highlighting → SMART
- Plain textarea, no colors → DUMB

---

## Implementation

### Phase 1: Update `ai/api_client.py`

Add `AIClientDual` class:

```python
class AIClientDual:
    """Dual-LLM client: 4o for vision, 4.1 for coding."""
    
    def __init__(self):
        config = get_config()
        
        # Both use same endpoint/key, different deployments
        self.vision_deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT_VISION", "gpt-4o")
        self.coding_deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT_CODING", "gpt-4.1")
        
        self.client = AzureOpenAI(
            api_key=config["api_key"],
            api_version=config["api_version"],
            azure_endpoint=config["endpoint"],
        )
    
    def extract_vision(self, images: list, prompt: str) -> dict:
        """Stage 1: 4o extracts structured data from screenshot."""
        response = self.client.chat.completions.create(
            model=self.vision_deployment,
            messages=[...],  # Vision prompt + images
            response_format={"type": "json_object"}
        )
        return json.loads(response.choices[0].message.content)
    
    def generate_code(self, context: dict, prompt: str) -> str:
        """Stage 2: 4.1 generates code from structured context."""
        response = self.client.chat.completions.create(
            model=self.coding_deployment,
            messages=[...],  # Coding prompt + context JSON
        )
        return response.choices[0].message.content
```

### Phase 2: Create `ai/vision_prompt.py`

```python
VISION_EXTRACTION_PROMPT = """Analyze the screenshot and extract structured information.

Output ONLY valid JSON:
{
    "cursor": {
        "line": <number from editor gutter>,
        "column": <approximate column>,
        "is_mid_statement": <true if cursor is mid-line>
    },
    "visible_code": {
        "first_line": <first visible line number>,
        "last_line": <last visible line number>,
        "content": "<all visible code as string>"
    },
    "ide": {
        "platform": "leetcode|gfg|notepad|unknown",
        "mode": "SMART|DUMB"
    },
    "next_line_content": "<content of line immediately after cursor>",
    "task": {
        "problem_visible": <boolean>,
        "problem_summary": "<brief description if visible>"
    }
}

DETECTION RULES:
- Cursor is marked with RED BOX labeled "TYPE HERE >>>"
- LeetCode/GFG have line numbers → mode = "SMART"
- Plain Notepad (no line numbers, no colors) → mode = "DUMB"
"""
```

### Phase 3: Create `ai/coding_prompt.py`

Simplified prompt for 4.1 (no vision rules needed):

```python
CODING_SYSTEM_PROMPT = """You are a code completion engine.

INPUT: You receive structured JSON with:
- cursor.line, cursor.column - where to insert
- visible_code.content - code that ALREADY EXISTS (never repeat)
- ide.mode - "SMART" or "DUMB"
- next_line_content - to detect class boundaries

OUTPUT RULES:
1. Start with [CONFIG:SMART_IDE] or [CONFIG:DUMB_IDE] based on ide.mode
2. Output ONLY the missing code from cursor position
3. NEVER repeat code from visible_code.content
4. If cursor.is_mid_statement, continue that statement

SMART IDE SPECIFIC:
- NO leading whitespace (IDE auto-indents)
- Use [NAV:DOWN] for closing braces (IDE auto-generates them)
- Check next_line_content for `};` - that's class boundary, don't navigate past

DUMB IDE SPECIFIC:
- Preserve ALL whitespace exactly
- Type `}` and `};` literally
"""
```

### Phase 4: Update `core/context_brain.py`

Add dual-mode processing:

```python
def process_evidence_dual(self, images: list[str], instruction: Optional[str] = None) -> str:
    """Two-stage processing with separate vision and coding models."""
    
    # STAGE 1: Vision extraction (GPT-4o)
    print("🔍 Stage 1: Vision Analysis (GPT-4o)...")
    vision_context = self.ai_client_dual.extract_vision(
        images=images,
        prompt=VISION_EXTRACTION_PROMPT
    )
    print(f"   Platform: {vision_context['ide']['platform']}")
    print(f"   Mode: {vision_context['ide']['mode']}")
    print(f"   Cursor: Line {vision_context['cursor']['line']}")
    
    # Merge with Selenium data if available
    if self.cursor_extractor.enabled:
        programmatic = self._build_programmatic_analysis()
        vision_context = self._merge_contexts(vision_context, programmatic)
    
    # STAGE 2: Code generation (GPT-4.1)
    print("🤖 Stage 2: Code Generation (GPT-4.1)...")
    code = self.ai_client_dual.generate_code(
        context=vision_context,
        prompt=CODING_SYSTEM_PROMPT
    )
    
    # Post-process (brace conversion happens in ghost_hand.load_solution)
    code = self._extract_and_print_analysis(code)
    code = sanitize_code(code)
    
    return code
```

### Phase 5: Update `.env`

```env
# Existing
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_API_KEY=your-api-key
AZURE_OPENAI_API_VERSION=2024-08-01-preview

# New - Dual LLM deployments
AZURE_OPENAI_DEPLOYMENT_VISION=gpt-4o
AZURE_OPENAI_DEPLOYMENT_CODING=gpt-4.1

# Feature flag
USE_DUAL_LLM=true
```

### Phase 6: Update `main.py`

Add `--dual-llm` flag:

```python
parser.add_argument(
    '--dual-llm',
    action='store_true',
    help='Use dual LLM setup (4o for vision, 4.1 for coding)'
)
```

---

## File Changes Summary

| File | Change |
|------|--------|
| `ai/api_client.py` | Add `AIClientDual` class |
| `ai/vision_prompt.py` | **NEW** - Vision extraction prompt |
| `ai/coding_prompt.py` | **NEW** - Simplified coding prompt |
| `core/context_brain.py` | Add `process_evidence_dual()` |
| `main.py` | Add `--dual-llm` flag |
| `.env` | Add deployment names |

---

## Testing Plan

### Test 1: Notepad (DUMB IDE)
- Verify whitespace is preserved
- Verify `}` and `};` typed literally
- No navigation tokens in output

### Test 2: LeetCode (SMART IDE)
- Verify whitespace stripped
- Verify `[NAV:DOWN]` used for closures
- Verify no staircase indentation

### Test 3: GFG (SMART IDE)
- Same as LeetCode
- Verify platform detection works

### Test 4: Fallback
- If `USE_DUAL_LLM=false`, use existing single-model flow
- Should work exactly as before

---

## Execution Order

1. **Add env vars** - `AZURE_OPENAI_DEPLOYMENT_VISION`, `AZURE_OPENAI_DEPLOYMENT_CODING`
2. **Create `ai/vision_prompt.py`** - Vision extraction prompt
3. **Create `ai/coding_prompt.py`** - Coding-only prompt  
4. **Update `ai/api_client.py`** - Add `AIClientDual`
5. **Update `core/context_brain.py`** - Add dual processing method
6. **Update `main.py`** - Add flag
7. **Test on Notepad** → **LeetCode** → **GFG**

---

## Next Steps

Say "proceed" to start implementation with:
1. Phase 1: `AIClientDual` in `api_client.py`
2. Phase 2: `vision_prompt.py`
3. Phase 3: `coding_prompt.py`
