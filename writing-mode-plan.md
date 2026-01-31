# PhantomKey Writing Mode - Phase-Wise Implementation Plan

> **Goal**: Add a fully isolated Writing Mode to PhantomKey for drafting emails, Slack messages, and normal text with automatic dialog behavior and style personalization.

> [!IMPORTANT]
> The existing PhantomKey Coding Mode (`main.py`, `core/`, `ai/`, `utils/`) must remain **completely untouched**.

---

## Phase 1: Foundation & Project Structure

**Objective**: Set up the isolated project structure and entry points.

### 1.1 Create New Directory Structure

```
project_root/
├── ui/
│   └── mode_selector.py
├── writing_mode/
│   ├── __init__.py
│   ├── writing_launcher.py
│   ├── state.py
│   ├── config.py
│   ├── ui/
│   │   ├── __init__.py
│   │   ├── style_upload.py
│   │   ├── tone_dialog.py
│   │   └── improve_dialog.py
│   ├── context/
│   │   ├── __init__.py
│   │   ├── screenshot_context.py
│   │   ├── selection_context.py
│   │   └── style_summarizer.py
│   ├── engine/
│   │   ├── __init__.py
│   │   ├── intent_tracker.py
│   │   └── writer_engine.py
│   └── prompts/
│       ├── __init__.py
│       └── writing_prompt.py
└── app.py
```

### 1.2 Files to Create

| File | Description |
|------|-------------|
| [NEW] `app.py` | New entry point - mode launcher only |
| [NEW] `ui/mode_selector.py` | Global UI for Coding vs Writing selection |
| [NEW] `writing_mode/__init__.py` | Package initialization |
| [NEW] `writing_mode/config.py` | Writing mode configuration |
| [NEW] `writing_mode/state.py` | Global state management for writing mode |

---

## Phase 2: Global UI - Mode Selector

**Objective**: Create the startup mode selector that routes to Coding or Writing mode.

### 2.1 Mode Selector Implementation

#### [NEW] `ui/mode_selector.py`

- Create a minimal, clean UI with two buttons: **Coding** / **Writing**
- Use `tkinter` or `PyQt5` (match existing PhantomKey UI framework)
- No imports from `phantomkey/` or `writing_mode/` internals
- Returns `"coding"` or `"writing"` string only
- Exits after selection

### 2.2 App Entry Point

#### [NEW] `app.py`

```python
# Pseudocode flow:
1. Show mode_selector UI
2. If "coding" selected → import and run phantomkey.main
3. If "writing" selected → import and run writing_mode.writing_launcher
```

---

## Phase 3: Writing Mode Core - State & Launcher

**Objective**: Build the foundational state management and launcher.

### 3.1 State Management

#### [NEW] `writing_mode/state.py`

Track:
- `is_active`: Whether writing mode is running
- `screenshot_context`: Last captured screenshot context
- `writing_style_summary`: User's extracted writing style
- `last_ai_text_range`: Start/end positions of last AI-generated text
- `current_intent`: Current user intent text

### 3.2 Writing Launcher

#### [NEW] `writing_mode/writing_launcher.py`

- Initialize all writing mode components
- Register hotkey `Ctrl + Alt + [` for screenshot capture
- Start intent tracker background listener
- Start selection context listener
- Show optional style upload dialog

---

## Phase 4: Context Capture System

**Objective**: Implement screenshot and selection-based context capture.

### 4.1 Screenshot Context

#### [NEW] `writing_mode/context/screenshot_context.py`

- Capture screenshot on `Ctrl + Alt + [`
- Use existing screenshot libraries (PIL, mss)
- Store image and extract text via OCR if needed
- Show toast notification: "Context captured"
- Store in `state.screenshot_context`

### 4.2 Selection Context

#### [NEW] `writing_mode/context/selection_context.py`

- Monitor clipboard/selection changes
- Detect text selection in active window
- Compare selection with `last_ai_text_range` to determine:
  - Full AI text → Open Intent+Tone dialog
  - Partial AI text → Open Improve dialog
  - User-only text → Do nothing

### 4.3 Style Summarizer

#### [NEW] `writing_mode/context/style_summarizer.py`

- Accept uploaded emails/documents
- Parse text locally (no external API)
- Summarize writing style:
  - Tone (formal/casual)
  - Sentence length
  - Common greetings/closings
  - Vocabulary patterns
- Store summary in `state.writing_style_summary`

---

## Phase 5: Intent Detection Engine

**Objective**: Build automatic intent detection and tracking.

### 5.1 Intent Tracker

#### [NEW] `writing_mode/engine/intent_tracker.py`

**Detection Signals (deterministic only)**:
- Enter key pressed
- Sentence-ending punctuation (`.`, `!`, `?`)
- Typing pause of 600-800ms

**Behavior**:
1. Monitor keyboard input in active window
2. Accumulate typed text as `current_intent`
3. On intent completion signal:
   - Trigger `tone_dialog.py` near cursor
   - Store intent in state

---

## Phase 6: UI Dialogs

**Objective**: Create the automatic dialog system.

### 6.1 Tone Dialog

#### [NEW] `writing_mode/ui/tone_dialog.py`

**Opens automatically** when intent is detected.

```
Tone options:
○ Professional
○ Friendly
○ Casual
○ Formal
○ Custom
```

**On selection**:
1. Delete intent text from active window
2. Call `writer_engine.py` to generate response
3. Insert AI text via `Ctrl+A → Delete → Ctrl+V`

### 6.2 Improve Dialog

#### [NEW] `writing_mode/ui/improve_dialog.py`

**Opens automatically** when partial AI text is selected.

```
Improve:
○ Shorter
○ Clearer
○ More formal
○ Softer
○ Custom
```

**On selection**:
1. Send selected text to `writer_engine.py`
2. Replace only the selected portion

### 6.3 Style Upload Dialog

#### [NEW] `writing_mode/ui/style_upload.py`

- Optional dialog on Writing Mode startup
- File picker for emails/documents
- "Skip" button available
- Sends files to `style_summarizer.py`

---

## Phase 7: AI Writing Engine

**Objective**: Build the text generation engine.

### 7.1 Writer Engine

#### [NEW] `writing_mode/engine/writer_engine.py`

**Input**:
- User intent
- Selected tone
- Screenshot context (if available)
- Writing style summary (if available)

**Output**:
- Generated text matching user's style

**API Integration**:
- Use same API client pattern as existing `ai/api_client.py`
- Create separate instance to maintain isolation

### 7.2 Writing Prompts

#### [NEW] `writing_mode/prompts/writing_prompt.py`

**Prompt Requirements**:
- Write **as the user** (first person)
- Match user's writing style
- Avoid AI-like phrasing ("I hope this email finds you well")
- Use screenshot context for proper addressing
- Never mention AI or assistance
- Respect selected tone

---

## Phase 8: Text Insertion System

**Objective**: Implement keyboard-based text insertion (no Ghost Hand).

### 8.1 Text Insertion Logic

**Location**: Within `writer_engine.py` or new `text_inserter.py`

**Flow**:
1. Copy AI text to clipboard
2. Simulate `Ctrl + A` (select all in field)
3. Simulate `Delete` (clear field)
4. Simulate `Ctrl + V` (paste AI text)
5. Track inserted text range in `state.last_ai_text_range`

**Clipboard Safety**:
- Save previous clipboard content
- Restore after insertion (optional enhancement)

---

## Phase 9: Integration & Testing

**Objective**: Wire all components and validate isolation.

### 9.1 Integration Tasks

- [ ] Connect all dialogs to writer engine
- [ ] Ensure state flows correctly between components
- [ ] Add error handling for edge cases
- [ ] Test mode switching (Writing ↔ Coding)

### 9.2 Isolation Validation

- [ ] Verify Coding Mode works unchanged
- [ ] Verify no imports from `phantomkey/` in `writing_mode/`
- [ ] Verify Writing Mode failure doesn't crash Coding Mode
- [ ] Verify hotkeys don't conflict

---

## Verification Plan

### Manual Testing Checklist

| Test | Steps | Expected Result |
|------|-------|-----------------|
| Mode Selector | Run `app.py`, select "Coding" | PhantomKey Coding Mode launches |
| Mode Selector | Run `app.py`, select "Writing" | Writing Mode launches |
| Context Capture | In Writing Mode, press `Ctrl+Alt+[` | Toast shows "Context captured" |
| Intent Detection | Type "reply saying I'll join tomorrow" and press Enter | Tone dialog appears automatically |
| Tone Selection | Select "Professional" tone | AI text generated and inserted |
| Improve Dialog | Select partial AI text | Improve dialog appears |
| Style Upload | On startup, upload sample email | Style summary extracted |
| Isolation | After using Writing Mode, switch to Coding Mode | Coding Mode works normally |

### Automated Tests

> [!NOTE]
> Since the feature is new and involves UI/keyboard interaction, automated testing will be limited. Recommend focusing on unit tests for:
> - `style_summarizer.py` - Test style extraction logic
> - `intent_tracker.py` - Test signal detection logic
> - `writing_prompt.py` - Test prompt generation

**Suggested test location**: `d:\PhantomKey\tests\writing_mode\`

---

## Implementation Order Summary

```mermaid
graph TD
    P1[Phase 1: Foundation] --> P2[Phase 2: Mode Selector]
    P2 --> P3[Phase 3: State & Launcher]
    P3 --> P4[Phase 4: Context System]
    P3 --> P5[Phase 5: Intent Engine]
    P4 --> P6[Phase 6: UI Dialogs]
    P5 --> P6
    P6 --> P7[Phase 7: Writer Engine]
    P7 --> P8[Phase 8: Text Insertion]
    P8 --> P9[Phase 9: Integration]
```

---

## Files Summary

| Phase | New Files |
|-------|-----------|
| 1 | `app.py`, `writing_mode/__init__.py`, `writing_mode/config.py` |
| 2 | `ui/mode_selector.py` |
| 3 | `writing_mode/state.py`, `writing_mode/writing_launcher.py` |
| 4 | `context/screenshot_context.py`, `context/selection_context.py`, `context/style_summarizer.py` |
| 5 | `engine/intent_tracker.py` |
| 6 | `ui/tone_dialog.py`, `ui/improve_dialog.py`, `ui/style_upload.py` |
| 7 | `engine/writer_engine.py`, `prompts/writing_prompt.py` |
| 8 | (Logic integrated in Phase 7 files) |
| 9 | Integration & testing |

**Total New Files**: ~15 files  
**Estimated Effort**: Medium-High complexity

---

> [!CAUTION]
> **Critical Constraint**: Never modify any files in the existing `phantomkey/` directory (includes `main.py`, `core/`, `ai/`, `utils/`).
