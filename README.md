# PhantomKey v6.0

<p align="center">
  <img src="https://img.shields.io/badge/version-6.0-blue.svg" alt="Version 6.0">
  <img src="https://img.shields.io/badge/platform-Windows-green.svg" alt="Windows">
  <img src="https://img.shields.io/badge/python-3.10%2B-yellow.svg" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/AI-Azure%20OpenAI-orange.svg" alt="Azure OpenAI">
</p>

**PhantomKey** is a stealthy AI-powered coding assistant designed for competitive programming and technical interviews. It captures your screen, analyzes coding problems using GPT-4 Vision, and invisibly types the solution as you press any key — making it appear as if you're typing at superhuman speed with ghost-like precision.

## ✨ Key Features

### 🎯 Core Capabilities

| Feature | Description |
|---------|-------------|
| **Ghost Hand Typing** | Win32 low-level keyboard hook that intercepts keystrokes and substitutes them with AI-generated code |
| **Vision Intelligence** | GPT-4 Vision analyzes screenshots to understand coding problems and cursor positions |
| **Smart Error Correction** | 5-stage pipeline with **Ghost Hand mode** — navigate automatically, type fixes manually for stealth |
| **Voice Commands** | Real-time audio with local Whisper (base.en), DistilBERT/RoBERTa classifiers, Groq validation |
| **Dual-LLM Architecture** | Separate models for vision extraction (GPT-4o) and code generation (GPT-4.1/GPT-5.2) |
| **IDE-Aware Filtering** | Smart/Dumb mode detection filters trivial suggestions for modern IDEs |

### 🎮 Keyboard Controls

| Hotkey | Action |
|--------|--------|
| `Ctrl+Alt+[` | Capture screenshot (add to evidence stack) |
| `Ctrl+Alt+]` | Deploy AI solution (send screenshots → generate code) |
| `Ctrl+Alt+\` | **Error correction** — extract code → analyze → navigate → **ghost hand fix** |
| `Mouse Click` | Pause Ghost Hand for manual typing (also disables audio detection) |
| `Ctrl+Shift+K` | Kill switch (emergency stop) |

## 🏗️ Architecture Overview

```
PhantomKey/
├── main.py                 # Main orchestrator and entry point
├── config.py               # Win32 constants and settings
├── core/                   # Core modules
│   ├── ghost_hand.py       # Keyboard interception & substitution
│   ├── stealth_capture.py  # Screen capture & evidence management
│   ├── context_brain.py    # AI integration & session memory
│   ├── control_protocol.py # Hotkeys & mouse interrupt handling
│   ├── error_corrector.py  # Error detection & correction pipeline (ghost hand mode)
│   ├── audio_capture.py    # Real-time audio capture (loopback/microphone)
│   ├── audio_processor.py  # Audio → transcription → classification → action
│   ├── hotkey_manager.py   # Win32 hotkey registration
│   └── touch_interrupt.py  # Mouse click detection
├── ai/                     # AI models and prompts
│   ├── api_client.py       # Azure OpenAI client (single & dual-LLM)
│   ├── local_whisper.py    # Local Whisper ASR (base.en, INT8 CPU)
│   ├── prompt_engine.py    # Optimized prompt construction
│   ├── coding_prompt.py    # Code generation prompts
│   ├── vision_prompt.py    # Vision extraction prompts
│   ├── error_analyzer.py   # Error analysis with IDE mode detection
│   ├── distilbert_classifier.py  # Fast local intent classification
│   ├── roberta_classifier.py     # Alternative MNLI zero-shot classifier
│   ├── groq_classifier.py        # Fast LLM validation (Mixtral 8x7B)
│   └── instruction_classifier.py # Multi-stage audio classification
├── utils/                  # Utility modules
│   ├── code_extractor.py   # Extract code from web editors (Chrome DevTools)
│   ├── cursor_extractor.py # Web IDE cursor position detection (Selenium)
│   ├── input_injector.py   # Win32 keyboard injection
│   ├── position_mapper.py  # Character position mapping (tab-aware)
│   ├── navigation_calculator.py # Smart navigation (Home key optimization)
│   ├── text_sanitizer.py   # Code sanitization
│   ├── structure_parser.py # Code structure analysis
│   └── cleanup.py          # Resource cleanup handling
└── tests/                  # Comprehensive test suite (27 test files)
```

## 🔧 Module Details

### Ghost Hand (`core/ghost_hand.py`)
The heart of PhantomKey — a low-level Windows keyboard hook that:
- **Intercepts** every keystroke using Win32 `SetWindowsHookExW`
- **Substitutes** keystrokes with buffered AI-generated code
- **Smart Eraser** calculates minimal edits between code versions
- **Vacuum Mode** absorbs keystrokes while AI is processing
- **Navigation Support** — `[NAV:DOWN]`, `[NAV:HOME]`, `[NAV:BS]` etc.
- **Smart Closure** — Auto-handles closing braces `}` with IDE awareness
- **Pause/Resume** — Seamless manual typing interruption

### Error Corrector (`core/error_corrector.py`) 
**NEW: Ghost Hand Integration** — 5-stage intelligent pipeline:

1. **Extract** code from web editor (Chrome DevTools Protocol)
2. **Map** positions with whitespace markers (accounts for tabs, auto-indent)
3. **Analyze** errors using AI with IDE mode detection
   - **SMART IDE** (VS Code, LeetCode) — filters trivial suggestions
   - **DUMB Editor** (Notepad) — reports all errors including imports
4. **Navigate** to error position (automatic)
   - Ctrl+Home → Down arrows → Home key → Right arrows
   - Smart positioning accounts for tabs and leading whitespace
5. **Apply** fixes via **Ghost Hand mode**:
   - **Navigation**: Fully automatic (Ctrl+Home, arrows, etc.)
   - **DELETE**: Automatic backspaces
   - **INSERT/REPLACE**: **Ghost Hand** — you type, characters substituted
   - **Safety Buffer**: Absorbs 2 seconds of extra keystrokes after fix

**Stealth Enhancement**: Error fixes use ghost hand so typing appears manual!

### Audio Processing

#### Audio Pipeline
- **Loopback Capture** — Captures interviewer's voice from system audio
- **Microphone Capture** — Alternative input source
- **Energy Gating** — Skips silence windows (0.01 threshold)
- **Low Latency** — 0.2s transcription interval, 0.3s chunk duration

#### Classification Stack
Three-tier classification for accuracy:
1. **Heuristics** — Fast keyword matching (instant)
2. **DistilBERT** — Local zero-shot classifier (100-200ms)
3. **Groq Mixtral** — Final validation with fast LLM (optional)

**Alternative**: RoBERTa MNLI for zero-shot classification

#### Audio Processor (`core/audio_processor.py`)
- **Rolling Buffer** transcription (2-second window)
- **Grace Timer** — 0.4s after last word before execution
- **Pause Threshold** — 1.0s silence resets buffer
- **Smart Accumulation** — Always accumulates text, uses scores for execution
- **Problem Score** — Heuristic-based confidence metric
- **Audio Pause/Resume** — Synced with mouse clicks and Ctrl+Alt+]

### Stealth Capture (`core/stealth_capture.py`)
High-performance screenshot capture:
- **Full Monitor Capture** encoded as base64 for Vision API
- **Visual Beacon** — Red box around cursor to highlight typing location
- **Evidence Stack** — FIFO queue for multi-screenshot context
- **Native GDI** capture for minimal detection footprint

### Context Brain (`core/context_brain.py`)
AI integration with memory management:
- **Session Memory** — Conversation history with sliding window
- **Ghost State Tracking** — Maintains continuity of typed code
- **Single-LLM Mode** — One model for vision and code
- **Dual-LLM Mode** — GPT-4o vision → GPT-4.1/5.2 coding
- **Cursor Extraction** — Selenium JavaScript injection for web IDEs

### AI Client (`ai/api_client.py`)

#### Dual-LLM Architecture
- **Stage 1 (GPT-4o)**: Extract structured JSON from screenshots
  - Problem statement, constraints, examples, cursor position
- **Stage 2 (GPT-4.1/5.2)**: Generate code from extracted context
  - Dedicated deployment for error correction (GPT-5.2 Chat)
- **Fallback**: Single-LLM mode uses same model for both stages

#### Error Analyzer
- **IDE Detection** — Automatically identifies platform type
- **Filtered Suggestions** — Only real issues for smart IDEs
  - ✅ Syntax errors, type errors, logic bugs, memory issues  
  - ❌ Missing headers, namespace suggestions, boilerplate
- **Precise Positioning** — Tab-aware column tracking
- **Priority Sorting** — Critical errors first

### Prompt Engine (`ai/prompt_engine.py`)
Optimized prompts for competitive programming:
- **Cursor Awareness** — Never repeats visible code
- **Navigation Commands** — `[NAV:*]`, `[ACTION:*]` tokens
- **Helper Function Protocol** — Proper structure handling
- **Partial Statement Detection** — Continues incomplete lines
- **IDE Configuration** — `[CONFIG:SMART_IDE]` or `[CONFIG:DUMB_IDE]`

## 📦 Installation

### Prerequisites
- Windows 10/11
- Python 3.10+
- Chrome browser (for error correction)
- Azure OpenAI account with GPT-4 Vision deployment

### Steps

```bash
# Clone the repository
git clone https://github.com/yourusername/PhantomKey.git
cd PhantomKey

# Install dependencies
pip install -r requirements.txt

# Create environment configuration
copy .env.example .env
# Edit .env with your Azure OpenAI credentials
```

### Environment Variables

```env
# Required - Main Azure OpenAI (vision + code or vision only in dual mode)
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_API_KEY=your-azure-api-key
AZURE_OPENAI_DEPLOYMENT=your-gpt4-vision-deployment
AZURE_OPENAI_API_VERSION=2024-12-01-preview

# Optional - Advanced Settings
MAX_TOKENS=4096
TEMPERATURE=0.1
API_TIMEOUT=60

# Optional - Error Correction (Separate GPT-5.2 Chat deployment)
AZURE_OPENAI_ENDPOINT_ERROR=https://your-error-resource.openai.azure.com/
AZURE_OPENAI_API_KEY_ERROR=your-error-api-key
AZURE_OPENAI_DEPLOYMENT_ERROR=your-gpt52-deployment
AZURE_OPENAI_API_VERSION_ERROR=2024-12-01-preview

# Optional - Dual-LLM Mode
AZURE_OPENAI_ENDPOINT_VISION=https://vision-resource.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT_VISION=gpt-4o
AZURE_OPENAI_ENDPOINT_CODING=https://coding-resource.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT_CODING=gpt-4.1-turbo

# Optional - Groq for Audio Classification
GROQ_API_KEY=your-groq-api-key
```

## 🚀 Usage

### Basic Usage

```bash
# Start PhantomKey
python main.py

# With debug mode
python main.py --debug

# With audio voice commands
python main.py --audio

# With dual-LLM architecture
python main.py --dual-llm

# With web IDE cursor extraction (requires Chrome with debugging)
python main.py --selenium

# All features enabled
python main.py --dual-llm --selenium --audio --debug
```

### Chrome Setup for Error Correction & Selenium

```bash
# Start Chrome with remote debugging
"C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222
```

Or use the included helper:
```bash
python start_chrome.py
```

### Command Line Options

| Flag | Description |
|------|-------------|
| `--debug` | Enable verbose debug logging |
| `--test-api` | Test Azure OpenAI connection and exit |
| `--selenium` | Enable web IDE cursor extraction via Selenium |
| `--selenium-port PORT` | Chrome debugging port (default: 9222) |
| `--dual-llm` | Use dual-LLM mode (4o for vision, 4.1/5.2 for coding) |
| `--audio` | Enable real-time audio instruction capture |

### Workflow

#### Standard Usage
1. **Open your coding platform** (LeetCode, HackerRank, etc.)
2. **Start PhantomKey** with desired options
3. **Press `Ctrl+Alt+[`** to capture a screenshot of the problem
4. **Press `Ctrl+Alt+]`** to deploy — AI generates solution
5. **Type any keys** — your keystrokes are replaced with the AI solution
6. **Click mouse** to pause and type manually if needed

#### Error Correction (Ghost Hand Mode)
1. **Write code** (manually or via PhantomKey)
2. **Press `Ctrl+Alt+\`** to trigger error correction
3. **System automatically**:
   - Extracts your code
   - Analyzes errors with GPT
   - Navigates cursor to error position
4. **You manually type** — Ghost Hand substitutes fix content
5. **Safety buffer** — 2 seconds of absorbed keystrokes after fix

#### Audio Mode
1. **Start with `--audio`** flag
2. **Say coding instructions** out loud
3. **Heuristics + DistilBERT** classify intent
4. **Groq (optional)** validates as coding command
5. **AI generates code** and loads into Ghost Hand

## 🧪 Testing

The project includes a comprehensive test suite:

```bash
# Run all tests
pytest tests/

# Run specific test modules
pytest tests/test_ghost_hand.py
pytest tests/test_error_corrector.py
pytest tests/test_audio_processor.py

# Run integration tests
pytest tests/test_integration.py
pytest tests/test_integration_phase1_phase2_phase3_phase4.py

# Run audio tests separately (requires audio hardware)
python tests/run_audio_tests.py
```

## 📋 Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| `mss` | ≥9.0.1 | Screen capture |
| `Pillow` | ≥10.0.0 | Image processing |
| `openai` | ≥1.12.0 | Azure OpenAI client |
| `python-dotenv` | ≥1.0.0 | Environment configuration |
| `selenium` | ≥4.15.0 | Web IDE cursor extraction |
| `faster-whisper` | ≥0.10.0 | Local speech recognition |
| `soundcard` | ≥0.4.2 | Audio capture |
| `numpy` | ≥1.24.0, <2.0 | Numerical processing |
| `transformers` | ≥4.35.0 | DistilBERT/RoBERTa classifiers |
| `torch` | ≥2.0.0 | PyTorch for transformers |
| `groq` | ≥0.4.0 | Groq API client |

## 🆕 What's New in v6.0

### Ghost Hand Error Correction
- Error fixes now use Ghost Hand mode for maximum stealth
- Navigation remains automatic, but you type the fix manually
- 2-second safety buffer absorbs accidental keystrokes
- Works with INSERT, REPLACE, and DELETE operations

### Advanced Audio Processing
- Multi-tier classification: Heuristics → DistilBERT → Groq
- Unconditional text accumulation in interviewer mode
- Problem score-based execution instead of binary classification
- Grace timer and pause detection for natural speech flow
- Audio pause/resume synced with mouse and hotkeys

### Dual-LLM Architecture
- Stage 1: GPT-4o extracts structured problem context
- Stage 2: GPT-4.1 or GPT-5.2 generates optimized code
- Dedicated error correction deployment with GPT-5.2 Chat
- Fallback to single-LLM mode for cost optimization

### IDE-Aware Intelligence
- Smart/Dumb mode detection for error suggestions
- Filters trivial boilerplate for modern IDEs
- Preserves all suggestions for plain text editors
- Auto-indent aware whitespace handling

## ⚠️ Disclaimer

This tool is designed for **educational and research purposes only**. Using PhantomKey or similar tools in actual interviews or coding assessments violates academic honesty policies and terms of service. The developers are not responsible for any misuse of this software.

**Use Responsibly**: This project demonstrates advanced techniques in:
- Win32 API programming
- AI integration patterns
- Multi-modal processing
- Real-time system orchestration

## 🤝 Contributing

Contributions are welcome! Please feel free to submit pull requests for:
- Bug fixes
- Performance improvements  
- New platform support
- Documentation updates
- Additional classifiers or AI models

## 📄 License

This project is provided for educational purposes. Please review local laws and platform terms of service before use.

---

<p align="center">
  <b>PhantomKey v6.0</b> — Invisible AI Assistance for Competitive Programming
</p>
