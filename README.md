# PhantomKey

<p align="center">
  <img src="https://img.shields.io/badge/version-7.0-blue.svg" alt="Version 7.0">
  <img src="https://img.shields.io/badge/platform-Windows-green.svg" alt="Windows">
  <img src="https://img.shields.io/badge/python-3.10%2B-yellow.svg" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/AI-Azure%20OpenAI-orange.svg" alt="Azure OpenAI">
  <img src="https://img.shields.io/badge/ASR-Whisper-red.svg" alt="Whisper">
</p>

<p align="center">
  <strong>You type the motion. It types the solution.</strong>
</p>

---

## 🎯 The Problem

The keyboard is the most used interface in modern work, yet it is fundamentally passive. It captures keystrokes but understands nothing about intent, context, or outcomes.

Every day, millions of developers and professionals find themselves in high-stakes situations—technical interviews, live coding assessments, pair programming sessions—where they must simultaneously **think**, **listen**, **comprehend**, and **type**. The cognitive load is immense. The keyboard, their primary tool, offers zero assistance.

Current AI assistants require context-switching: copy text, open a new tab, paste into a prompt, wait for response, read the answer, switch back, and manually type out the solution. This workflow is:
- **Disruptive** — breaks focus and flow
- **Visible** — tab switches and overlays are easily noticed
- **Slow** — multiple steps between question and answer
- **Manual** — you still have to type everything yourself

**What if the keyboard itself understood what you're trying to do and typed it out for you? But- still let you have the control?**

---

## 💡 The Solution

**PhantomKey** transforms the keyboard from a passive input device into an intelligent layer that understands context, processes intent, and takes action—all without leaving your current application or revealing any trace of assistance.

### The Core Insight

Instead of showing you what to type, **PhantomKey types with you**.

When you hear a coding problem being explained, PhantomKey:
1. **Listens** — Real-time audio processing captures the spoken problem
2. **Understands** — Multi-stage classification determines if it's a coding task
3. **Solves** — LLM generates the optimal solution
4. **Substitutive Typing** — Your keystrokes are transparently substituted with the solution instead of a direct copy paste or auto completion keeping you in control
From the outside, it looks like you're typing the correct code. From the inside, you're just pressing keys while the AI syncs with you and swaps your keys with that of the correct code.

---

## 🔮 Why "Phantom"?

PhantomKey is designed to be **invisible**. Every architectural decision prioritizes stealth:

| Layer | Traditional AI Assistant | PhantomKey |
|-------|-------------------------|------------|
| **Visual** | Overlay windows, side panels | Zero UI — nothing on screen |
| **Input** | Copy-paste, manual retyping | Keystroke substitution at kernel level |
| **Audio** | Manual transcription | Automatic voice capture + classification |
| **Detection** | Screen recording catches overlays/ clipboard activity and movement of user's eyes to copy solution| GPU buffer capture bypasses recording/ keystroke substitution ensures user doesn't have to do anything other than type|
| **Behavior** | Tab switches, app changes | Never leaves the active window |


### Stealth Architecture

```
                    ┌─────────────────────────────────────────────────────────────┐
                    │                    YOUR APPLICATION                         │
                    │                  (IDE, Browser, Editor)                     │
                    └─────────────────────────────────────────────────────────────┘
                                              │
                                              │ Normal keystrokes
                                              ▼
                    ┌─────────────────────────────────────────────────────────────┐
                    │              WIN32 LOW-LEVEL KEYBOARD HOOK                  │
                    │         (Intercepts BEFORE reaching application)            │
                    │                                                             │
                    │   [Your Key] ──► [Substituted Character] ──► [Application]  │
                    └─────────────────────────────────────────────────────────────┘
                                              │
              ┌───────────────────────────────┼───────────────────────────────┐
              │                               │                               │
              ▼                               ▼                               ▼
┌──────────────────────────┐   ┌──────────────────────────┐   ┌──────────────────────────┐
│   VISION PIPELINE        │   │   AUDIO PIPELINE         │   │   ERROR PIPELINE         │
│                          │   │                          │   │                          │
│ GPU Buffer Screenshot    │   │ Loopback Capture         │   │ Code Extraction (CDP)    │
│ (Bypasses recording)     │   │      ▼                   │   │      ▼                   │
│      ▼                   │   │ Local Whisper            │   │ Position Mapping         │
│ Base64 Encoding          │   │ (base.en, INT8)          │   │ (Tab-aware)              │
│      ▼                   │   │      ▼                   │   │      ▼                   │
│ GPT-4o Vision Analysis   │   │ Intent Classifier        │   │ GPT-5.2 Analysis         │
│   • Problem extraction   │   │ (Heuristics + BERT)      │   │   • IDE detection        │
│   • Cursor position      │   │      ▼                   │   │   • Smart filtering      │
│   • Code context         │   │ GPT-5.2 Validation       │   │      ▼                   │
│      ▼                   │   │      ▼                   │   │ Auto-Navigation          │
│ GPT-5.2 Code Gen         │   │ CODING vs CHITCHAT       │   │ (Ctrl+Home + offsets)    │
│   • Context-aware        │   │      ▼                   │   │      ▼                   │
│   • Navigation tokens    │   │ Direct to GPT-5.2        │   │ GPT-5.2 Fix Gen          │
│   • Partial completion   │   │ (Skip vision stage)      │   │                          │
└──────────────────────────┘   └──────────────────────────┘   └──────────────────────────┘
              │                               │                               │
              └───────────────────────────────┼───────────────────────────────┘
                                              ▼
                              ┌──────────────────────────────────┐
                              │       GHOST HAND BUFFER          │
                              │                                  │
                              │  • Queued solution characters    │
                              │  • Smart navigation tokens       │
                              │  • Pause/Resume on mouse click   │
                              │  • <1ms keystroke substitution   │
                              └──────────────────────────────────┘
```

---

## 🏗️ Technical Architecture

### Pipeline 1: Vision-to-Action

For visual coding problems (screenshots, code editors, error messages):

```
Hotkey Trigger ──► GPU Buffer Capture ──► Base64 Encode ──► Evidence Stack
     │                                                            │
     │                                                            ▼
     │                                          ┌─────────────────────────────┐
     │                                          │   STAGE 1: VISION (GPT-4o)  │
     │                                          │                             │
     │                                          │   • Problem extraction      │
     │                                          │   • Cursor position         │
     │                                          │   • IDE mode detection      │
     │                                          │   • Visible code analysis   │
     │                                          └─────────────────────────────┘
     │                                                            │
     │                                                            ▼
     │                                          ┌─────────────────────────────┐
     │                                          │  STAGE 2: CODE (GPT-5.2)    │
     │                                          │                             │
     │                                          │   • Context-aware gen       │
     │                                          │   • Navigation tokens       │
     │                                          │   • Partial completion      │
     │                                          │   • Never repeats visible   │
     │                                          └─────────────────────────────┘
     │                                                            │
     └────────────────────────────────────────────────────────────┘
                                                                  │
                                                                  ▼
                                                    ┌─────────────────────────┐
                                                    │     GHOST HAND          │
                                                    │     BUFFER LOAD         │
                                                    └─────────────────────────┘
```

**GPU Buffer Capture**: Screenshots are taken directly from the GPU framebuffer, bypassing traditional screen capture APIs that screen recording software monitors. This makes PhantomKey invisible to proctoring tools that watch for screen capture activity.

### Pipeline 2: Error Correction

Intelligent error detection and fixing with automatic navigation:

```
Hotkey ──► Code Extraction ──► Position Mapping ──► GPT Analysis
              (CDP)              (Tab-aware)           │
                                                       ▼
                                          ┌─────────────────────────┐
                                          │   IDE MODE DETECTION    │
                                          │                         │
                                          │   SMART: VS Code,       │
                                          │   LeetCode (filter      │
                                          │   trivial suggestions)  │
                                          │                         │
                                          │   DUMB: Notepad         │
                                          │   (report all errors)   │
                                          └─────────────────────────┘
                                                       │
                                                       ▼
                                          ┌─────────────────────────┐
                                          │   AUTO-NAVIGATION       │
                                          │                         │
                                          │   Ctrl+Home → Down ×N   │
                                          │   → Home → Right ×M     │
                                          │                         │
                                          │   (Accounts for tabs,   │
                                          │    indentation)         │
                                          └─────────────────────────┘
                                                       │
                                                       ▼
                                          ┌─────────────────────────┐
                                          │   GHOST HAND FIX        │
                                          │                         │
                                          │   You type → Fix chars  │
                                          │   substituted           │
                                          │                         │
                                          │   (Looks like manual    │
                                          │    typing!)             │
                                          └─────────────────────────┘
```

### Pipeline 3: Audio-to-Action

Real-time voice processing that understands when someone is describing a coding problem:

```
Speaker Audio ──► Loopback Capture ──► Energy Gate ──► Rolling Buffer
                                                            │
                                                            ▼
                                              ┌─────────────────────────┐
                                              │    LOCAL WHISPER        │
                                              │    (base.en, INT8)      │
                                              │    ~200ms latency       │
                                              └─────────────────────────┘
                                                            │
                                                            ▼
                                              ┌─────────────────────────┐
                                              │  CLASSIFICATION STACK   │
                                              │                         │
                                              │  Layer 1: Heuristics    │
                                              │  (Instant keyword scan) │
                                              │           │             │
                                              │  Layer 2: DistilBERT    │
                                              │  (100ms zero-shot)      │
                                              │           │             │
                                              │  Layer 3: GPT-5.2       │
                                              │  (Final validation)     │
                                              └─────────────────────────┘
                                                            │
                                              ┌─────────────┴─────────────┐
                                              │                           │
                                        CHITCHAT                        CODING
                                        (Ignore)                       (Execute)
                                                                           │
                                                                           ▼
                                                          ┌─────────────────────────┐
                                                          │   DIRECT TO STAGE 2     │
                                                          │   (Skip vision, use     │
                                                          │    audio transcript)    │
                                                          └─────────────────────────┘
```

**Key Innovation**: The audio pipeline feeds directly into code generation. When you hear "write a function that reverses a linked list," PhantomKey:
1. Transcribes in real-time (Whisper base.en, INT8 quantized)
2. Accumulates until pause detected (3-second silence threshold)
3. Validates with GPT-5.2 ("Is this a coding problem?")
4. Generates solution immediately
5. Loads into Ghost Hand buffer for keystroke substitution

No manual intervention. No copy-paste. No tab switching.

---

## 🛠️ Tech Stack

### Core Technologies

| Component | Technology | Purpose |
|-----------|------------|---------|
| **Keyboard Hook** | Win32 `SetWindowsHookExW` | Low-level keystroke interception |
| **Screen Capture** | MSS + GPU Buffer | Stealth screenshot capture |
| **Audio Capture** | SoundCard (loopback) | System audio / microphone |
| **Speech-to-Text** | Faster-Whisper (base.en, INT8) | Low-latency local transcription |
| **Intent Classification** | DistilBERT + Heuristics | Fast local CODING/CHITCHAT detection |
| **Classification Validation** | Azure GPT-5.2-chat | High-accuracy final validation |
| **Vision Analysis** | Azure GPT-4o | Screenshot understanding |
| **Code Generation** | Azure GPT-5.2 | Context-aware code synthesis |
| **Web IDE Integration** | Selenium + Chrome DevTools | Cursor position extraction |

### AI Model Pipeline

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           AI MODEL STACK                                │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                         │
│  LOCAL MODELS (Sub-second latency)                                      │
│  ├── Whisper base.en (INT8) ────────── Speech recognition (~200ms)      │
│  ├── DistilBERT Zero-Shot ──────────── Intent classification (~100ms)   │
│  └── Structural Heuristics ─────────── Keyword detection (instant)      │
│                                                                         │
│  CLOUD MODELS (Azure OpenAI)                                            │
│  ├── GPT-5.2-chat ──────────────────── Classification validation        │
│  ├── GPT-4o ────────────────────────── Vision extraction (Stage 1)      │
│  └── GPT-5.2 ───────────────────────── Code generation (Stage 2)        │
│                                                                         │
└─────────────────────────────────────────────────────────────────────────┘
```

### Dual-LLM Architecture

PhantomKey uses a two-stage LLM pipeline for optimal results:

**Stage 1 (GPT-4o Vision)**: Extracts structured information from screenshots
- Problem statement and constraints
- Cursor position (line, column)
- Visible code context
- IDE mode detection (smart vs dumb)

**Stage 2 (GPT-5.2 Coding)**: Generates optimal code from structured context
- Never repeats visible code
- Navigation-aware (handles cursor positioning)
- Partial statement completion
- Helper function protocol (proper scoping)

---

## 📂 Project Structure

```
PhantomKey/
├── main.py                     # Orchestrator and entry point
├── config.py                   # Win32 constants and configuration
│
├── core/                       # Core system modules
│   ├── ghost_hand.py           # Keystroke interception & substitution
│   ├── audio_capture.py        # Loopback/microphone audio capture
│   ├── audio_processor.py      # Audio → classification → action pipeline
│   ├── stealth_capture.py      # GPU buffer screenshot capture
│   ├── context_brain.py        # AI integration & session management
│   ├── control_protocol.py     # Hotkey & mouse interrupt handling
│   ├── error_corrector.py      # Error detection & auto-fix pipeline
│   ├── hotkey_manager.py       # Win32 hotkey registration
│   └── touch_interrupt.py      # Mouse click detection (pause trigger)
│
├── ai/                         # AI models and prompts
│   ├── api_client.py           # Azure OpenAI client (single & dual-LLM)
│   ├── local_whisper.py        # Whisper ASR (base.en, INT8)
│   ├── groq_classifier.py      # GPT-5.2 classification validation
│   ├── distilbert_classifier.py # Local zero-shot classification
│   ├── roberta_classifier.py   # Alternative MNLI classifier
│   ├── instruction_classifier.py # Multi-stage classification
│   ├── prompt_engine.py        # Prompt construction
│   ├── coding_prompt.py        # Code generation prompts
│   ├── vision_prompt.py        # Vision extraction prompts
│   └── error_analyzer.py       # Error analysis with IDE awareness
│
├── utils/                      # Utility modules
│   ├── code_extractor.py       # Chrome DevTools code extraction
│   ├── cursor_extractor.py     # Web IDE cursor detection
│   ├── input_injector.py       # Win32 keyboard injection
│   ├── position_mapper.py      # Tab-aware position mapping
│   ├── navigation_calculator.py # Smart cursor navigation
│   ├── text_sanitizer.py       # Code output sanitization
│   ├── structure_parser.py     # Code structure analysis
│   └── brace_converter.py      # Closing brace navigation
│
└── tests/                      # Test suite (27 test files)
```

---

## 🎮 Controls

| Hotkey | Action |
|--------|--------|
| `Ctrl+Alt+[` | Capture screenshot (add to evidence stack) |
| `Ctrl+Alt+]` | Deploy AI solution → Ghost Hand types |
| `Ctrl+Alt+\` | Error correction → Auto-navigate → Ghost Hand fix |
| `Mouse Click` | Pause Ghost Hand for manual typing |
| `Ctrl+Shift+K` | Kill switch (emergency stop) |

---

## ⚡ Performance

PhantomKey is architected for **ultra-low latency** at every layer. In high-stakes technical interviews where milliseconds matter, the system ensures near-instantaneous response times through:

- **Local-first classification**: Heuristics (<1ms) and DistilBERT (~100ms) handle 90% of intent detection before cloud calls
- **GPU buffer capture**: Direct framebuffer access eliminates screen capture overhead
- **Kernel-level keystroke substitution**: Win32 hooks operate at <1ms, faster than human perception
- **Optimized Whisper**: INT8 quantized base.en model achieves ~200ms transcription on CPU
- **Streaming architecture**: Audio processing begins before you finish speaking

The result: from hearing a problem to seeing code appear feels instant.

| Metric | Value |
|--------|-------|
| **Audio latency** | ~200ms (Whisper transcription) |
| **Classification** | <100ms (local) + ~500ms (GPT validation) |
| **Pause detection** | 3 seconds of silence |
| **Code generation** | 2-5 seconds (depending on complexity) |
| **Keystroke substitution** | <1ms (native Win32) |

---

## 🚀 Getting Started

### Prerequisites

- Windows 10/11
- Python 3.10+
- Chrome browser (for web IDE integration)
- Azure OpenAI account

### Installation

```bash
# Clone repository
git clone https://github.com/yourusername/PhantomKey.git
cd PhantomKey

# Install dependencies
pip install -r requirements.txt

# Configure environment
copy .env.example .env
# Edit .env with your Azure OpenAI credentials
```

### Environment Configuration

```env
# Vision Model (GPT-4o)
AZURE_OPENAI_ENDPOINT_VISION=https://your-resource.openai.azure.com/
AZURE_OPENAI_API_KEY_VISION=your-api-key
AZURE_OPENAI_DEPLOYMENT_VISION=gpt-4o

# Coding Model (GPT-5.2)
AZURE_OPENAI_ENDPOINT_CODING=https://your-resource.openai.azure.com/
AZURE_OPENAI_API_KEY_CODING=your-api-key
AZURE_OPENAI_DEPLOYMENT_CODING=gpt-5.2

# Classification Model (GPT-5.2-chat)
AZURE_OPENAI_ENDPOINT_ERROR=https://your-resource.openai.azure.com/
AZURE_OPENAI_API_KEY_ERROR=your-api-key
AZURE_OPENAI_DEPLOYMENT_ERROR=gpt-5.2-chat
AZURE_OPENAI_API_VERSION_ERROR=2024-12-01-preview
```

### Usage

```bash
# Full feature mode
python main.py --audio --dual-llm --selenium

# Flags:
#   --audio      Enable real-time voice capture
#   --dual-llm   Use GPT-4o (vision) + GPT-5.2 (coding)
#   --selenium   Enable web IDE cursor extraction
#   --debug      Verbose logging
```

### Chrome Setup (for Selenium)

```bash
# Start Chrome with remote debugging
"C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222
```

---

## 🔒 Stealth Features Summary

| Feature | How It Works |
|---------|--------------|
| **Zero UI** | No overlays, windows, or visual indicators |
| **GPU Buffer Capture** | Bypasses screen recording detection |
| **Keystroke Substitution** | Types appear as natural user input |
| **Local-First Classification** | Heuristics + DistilBERT before cloud calls |
| **Low-Level Hooks** | Operates below application layer |
| **No Tab Switching** | All processing happens invisibly |
| **Mouse Pause** | Instant manual typing when clicked |
| **Audio Classification** | Distinguishes coding from conversation |

---

## 🎯 Use Cases

### Technical Interviews
- Hear the problem → PhantomKey transcribes and understands
- Automatic classification filters out small talk
- Solution generated and typed as you press keys
- Error correction navigates and fixes automatically

### Live Coding Sessions
- Vision pipeline captures problem from screen
- Dual-LLM extracts context and generates code
- Ghost Hand types while you focus on explanation

### Pair Programming
- Audio captures verbal problem descriptions
- Code appears as you type naturally
- No visible AI assistance

### Debugging
- Error pipeline extracts code via Chrome DevTools Protocol
- GPT-5.2 analyzes with IDE-aware filtering (smart vs dumb mode)
- Auto-navigation calculates tab-aware cursor positioning
- Ghost Hand types fix while you maintain control
- Invisible to screen recording and proctoring tools

---

## 📊 Classification Accuracy

The multi-tier classification stack ensures high accuracy:

| Layer | Latency | Purpose |
|-------|---------|---------|
| Heuristics | <1ms | Fast keyword-based filtering |
| DistilBERT | ~100ms | Zero-shot CODING/CHITCHAT |
| GPT-5.2 | ~500ms | Final validation (retries on empty) |

**Fail-safe behavior**: Empty GPT responses default to CODING (avoids false negatives in critical moments).

---

## 🧪 Testing

```bash
# Run test suite
pytest tests/

# Specific test modules
pytest tests/test_ghost_hand.py
pytest tests/test_audio_processor.py
pytest tests/test_error_corrector.py

# Integration tests
pytest tests/test_integration_phase1_phase2_phase3_phase4.py
```

---

## 📦 Dependencies

| Package | Purpose |
|---------|---------|
| `mss` | Screen capture |
| `Pillow` | Image processing |
| `openai` | Azure OpenAI client |
| `faster-whisper` | Local speech recognition |
| `soundcard` | Audio capture |
| `transformers` | DistilBERT/RoBERTa |
| `torch` | PyTorch backend |
| `selenium` | Web IDE integration |
| `python-dotenv` | Environment config |

---

## 🌟 What Makes PhantomKey Different

Traditional AI coding assistants show you the answer. **PhantomKey becomes the answer.**

The keyboard stops being a passive device and becomes an intelligent agent that:
- **Understands context** from audio and vision
- **Classifies intent** without explicit commands
- **Generates solutions** optimized for the current cursor position
- **Types not for, but with you** while remaining completely invisible

This is what happens when AI is embedded directly into the keyboard itself.

---

<p align="center">
  <strong>PhantomKey: You type the motion. It types the solution.</strong> — 
</p>
