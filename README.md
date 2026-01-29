# PhantomKey v6.0

<p align="center">
  <img src="https://img.shields.io/badge/version-6.0-blue.svg" alt="Version 6.0">
  <img src="https://img.shields.io/badge/platform-Windows-green.svg" alt="Windows">
  <img src="https://img.shields.io/badge/python-3.10%2B-yellow.svg" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/AI-Azure%20OpenAI-orange.svg" alt="Azure OpenAI">
</p>

**PhantomKey** is a stealthy AI-powered coding assistant designed for competitive programming and technical interviews. It captures your screen, analyzes the coding problem using GPT-4 Vision, and invisibly types the solution as you press any key — making it appear as if you're typing at superhuman speed.

## ✨ Key Features

### 🎯 Core Capabilities

| Feature | Description |
|---------|-------------|
| **Ghost Hand Typing** | Intercepts your keystrokes and substitutes them with AI-generated code at realistic typing speeds |
| **Vision Intelligence** | Uses GPT-4 Vision to understand coding problems from screenshots |
| **Smart Error Correction** | Automatically detects and fixes syntax errors with IDE-aware filtering and precise navigation |
| **Voice Commands** | Real-time audio instruction capture with local Whisper transcription |
| **Dual-LLM Mode** | Separate models for vision (GPT-4o) and code generation (GPT-4.1) |

### 🎮 Keyboard Controls

| Hotkey | Action |
|--------|--------|
| `Ctrl+Alt+[` | Capture screenshot (add to evidence stack) |
| `Ctrl+Alt+]` | Deploy AI solution (send screenshots → generate code) |
| `Ctrl+Alt+\` | Error correction (extract code → analyze → fix) |
| `Mouse Click` | Pause Ghost Hand for manual typing |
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
│   ├── error_corrector.py  # Error detection & correction pipeline
│   ├── audio_capture.py    # Real-time audio capture (microphone/loopback)
│   ├── audio_processor.py  # Audio → transcription → action pipeline
│   ├── hotkey_manager.py   # Win32 hotkey registration
│   └── touch_interrupt.py  # Mouse click detection
├── ai/                     # AI models and prompts
│   ├── api_client.py       # Azure OpenAI client (single & dual-LLM)
│   ├── local_whisper.py    # Local Whisper ASR integration
│   ├── prompt_engine.py    # Optimized prompt construction
│   ├── coding_prompt.py    # Code generation prompts
│   ├── vision_prompt.py    # Vision extraction prompts
│   ├── error_analyzer.py   # Error analysis with IDE mode detection
│   └── instruction_classifier.py # Audio instruction classification
├── utils/                  # Utility modules
│   ├── code_extractor.py   # Extract code from web editors
│   ├── cursor_extractor.py # Web IDE cursor position detection
│   ├── input_injector.py   # Win32 keyboard injection
│   ├── position_mapper.py  # Character position mapping (tab-aware)
│   ├── navigation_calculator.py # Smart cursor navigation with Home key optimization
│   ├── text_sanitizer.py   # Code sanitization with IDE detection
│   ├── structure_parser.py # Code structure analysis
│   ├── brace_converter.py  # Navigation command conversion
│   └── cleanup.py          # Resource cleanup handling
└── tests/                  # Comprehensive test suite (25+ tests)
```

## 🔧 Module Details

### Ghost Hand (`core/ghost_hand.py`)
The heart of PhantomKey — a low-level Windows keyboard hook that:
- **Intercepts** every keystroke using Win32 `SetWindowsHookEx`
- **Substitutes** your keystrokes with buffered AI-generated code
- **Smart Eraser** calculates minimal edits between code versions
- **Vacuum Mode** absorbs keystrokes while AI is processing
- **Elastic Typing** with randomized delays for natural appearance

### Stealth Capture (`core/stealth_capture.py`)
High-performance screenshot capture using MSS library:
- **Full Monitor Capture** encoded as base64 for OpenAI Vision API
- **Visual Beacon** draws a red box around cursor position to highlight where typing will begin
- **Evidence Stack** FIFO queue for accumulating multiple screenshots
- **Native GDI** capture for minimal detection footprint

### Context Brain (`core/context_brain.py`)
AI integration and memory management:
- **Session Memory** maintains conversation history with sliding window
- **Ghost State** tracks what code has been typed for continuity
- **Single-LLM Mode** — one model for both vision and code
- **Dual-LLM Mode** — GPT-4o for vision extraction, GPT-4.1 for code generation
- **Cursor Extraction** from web IDEs using Selenium JavaScript injection

### Error Corrector (`core/error_corrector.py`)
5-stage intelligent error correction pipeline:
1. **Extract** code from web editor (Chrome DevTools Protocol)
2. **Map** positions with whitespace markers (accounts for tabs)
3. **Analyze** errors using AI with IDE mode detection
   - **SMART IDE Mode** (VS Code, LeetCode, etc.) — filters out trivial suggestions like missing headers, namespace declarations
   - **DUMB Editor Mode** (Notepad) — reports all errors including imports
4. **Calculate** navigation plan with smart positioning
   - Accounts for tabs (1 keystroke = multiple columns)
   - Adjusts for newline insertion patterns
   - Optimizes Home key usage to skip leading whitespace
5. **Apply** fixes with precise cursor navigation
   - Handles newlines by sending Enter key
   - Strips unnecessary spaces for SMART IDEs (auto-indent)
   - Skips auto-indented whitespace after newlines

### Audio Processing

#### Audio Capture (`core/audio_capture.py`)
- **Microphone Capture** at 16kHz sample rate
- **Loopback Capture** for system audio (interviewer's voice)
- **Energy Gating** to skip silence windows
- **Thread-safe** continuous capture

#### Local Whisper (`ai/local_whisper.py`)
- **faster-whisper** for sub-second latency
- **Rolling Buffer** transcription (4-second window)
- **INT8 Quantization** on CPU for efficiency
- **Partial Transcript** stabilization

#### Instruction Classifier (`ai/instruction_classifier.py`)
- Classifies transcribed text as **CODING** vs **CHATTER**
- Triggers AI code generation only for coding commands
- Prevents false positives from casual conversation

### AI Client (`ai/api_client.py`)

#### Single-LLM Client
- Azure OpenAI with Vision API support
- Synchronous and asynchronous generation
- Streaming for real-time typing effect
- Automatic connection testing

#### Dual-LLM Client (`AIClientDual`)
- **Stage 1 (GPT-4o)**: Extract structured JSON from screenshots
- **Stage 2 (GPT-4.1)**: Generate code from extracted context
- Better accuracy for complex visual analysis

#### Error Analyzer (`ai/error_analyzer.py`)
- **Smart IDE Detection** — automatically detects platform type
- **Filtered Suggestions** — only real code issues for smart IDEs
  - ✅ Reports: syntax errors, type errors, logical bugs, memory issues
  - ❌ Filters: missing headers, namespace suggestions, trivial boilerplate
- **Precise Column Tracking** — accounts for tabs and whitespace
- **Priority-based Sorting** — fixes critical errors first

### Prompt Engine (`ai/prompt_engine.py`)
Highly optimized prompts for competitive programming:
- **Cursor Position Awareness** — never repeats visible code
- **Navigation Commands** — `[NAV:DOWN]`, `[NAV:HOME]`, etc.
- **Helper Function Protocol** — proper class structure handling
- **Partial Statement Detection** — continues incomplete lines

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
# Required - Azure OpenAI
AZURE_OPENAI_ENDPOINT=https://your-resource.openai.azure.com/
AZURE_OPENAI_API_KEY=your-azure-api-key
AZURE_OPENAI_DEPLOYMENT=your-gpt4-vision-deployment

# Optional - Advanced Settings
MAX_TOKENS=4096
TEMPERATURE=0.1
API_TIMEOUT=60

# Optional - Error Correction (GPT-5.2 Chat)
AZURE_OPENAI_ENDPOINT_ERROR=https://your-error-resource.openai.azure.com/
AZURE_OPENAI_API_KEY_ERROR=your-error-api-key
AZURE_OPENAI_DEPLOYMENT_ERROR=your-error-deployment

# Optional - Dual-LLM Mode
AZURE_OPENAI_ENDPOINT_VISION=https://vision-resource.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT_VISION=gpt4-vision-preview
AZURE_OPENAI_ENDPOINT_CODING=https://coding-resource.openai.azure.com/
AZURE_OPENAI_DEPLOYMENT_CODING=gpt4-1-turbo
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
```

### Chrome Setup for Error Correction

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
| `--dual-llm` | Use dual-LLM mode (4o for vision, 4.1 for coding) |
| `--audio` | Enable real-time audio instruction capture |

### Workflow

1. **Open your coding platform** (LeetCode, HackerRank, etc.)
2. **Start PhantomKey** with desired options
3. **Press `Ctrl+Alt+[`** to capture a screenshot of the problem
4. **Press `Ctrl+Alt+]`** to deploy — AI generates solution
5. **Type any keys** — your keystrokes are replaced with the AI solution
6. **Click mouse** to pause and type manually if needed
7. **Press `Ctrl+Alt+\`** if you have syntax errors — auto-corrects them
8. **Press `Ctrl+Shift+K`** to exit when done

## 🔬 Testing

The project includes a comprehensive test suite:

```bash
# Run all tests
pytest tests/

# Run specific test modules
pytest tests/test_ghost_hand.py
pytest tests/test_error_corrector.py
pytest tests/test_audio_processor.py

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

## ⚠️ Disclaimer

This tool is designed for **educational and research purposes only**. Using PhantomKey or similar tools in actual interviews or coding assessments violates academic honesty policies and terms of service. The developers are not responsible for any misuse of this software.

## 🤝 Contributing

Contributions are welcome! Please feel free to submit pull requests for:
- Bug fixes
- Performance improvements
- New platform support
- Documentation updates

## 📄 License

This project is provided for educational purposes. Please review local laws and platform terms of service before use.

---

<p align="center">
  <b>PhantomKey v6.0</b> — Invisible AI Assistance for Competitive Programming
</p>
