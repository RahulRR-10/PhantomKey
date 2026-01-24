
---

# PHANTOMKEY v6.0: The Final Architecture

**Core Philosophy:** "The Human Navigates, The Machine Generates."

### **Module 1: The Ghost Hand (Motor Control)**

- **Purpose:** To decouple the _physical act_ of typing from the _digital output_. It ensures the candidate appears to be typing naturally (with correct speed, rhythm, and pauses) while the machine injects the correct code.
    
- **Key Techniques:**
    
    - **Kernel Injection:** Uses `ctypes` and `SendInput` with `dwExtraInfo` flags and hardware scancodes. This bypasses browser-level event listeners that flag "pasted" code.
        
    - **Vacuum State Logic:** If the solution buffer is empty (AI is thinking), user keystrokes are **absorbed** completely. This creates natural "lag," forcing the user to pause and think, which looks authentic.
        
    - **Elastic Substitution:** Maps the user's random key presses 1:1 to the solution characters in the buffer.
        
    - **Smart Eraser:** Calculates the difference (diff) between the current code and the new solution. It auto-injects `BACKSPACE` events to remove incorrect code before typing the fix.
        

### **Module 2: The Stealth Perception (The Eyes)**

- **Purpose:** To capture visual evidence of the problem statement, code state, or error messages **without** triggering "Focus Loss" or "Window Blur" events in the proctoring software.
    
- **Key Techniques:**
    
    - **Background Capture (`mss`):** Uses the `mss` library to read the GPU frame buffer directly from a background thread. This avoids the `GetDC` or `BitBlt` calls that can alert anti-cheat systems.
        
    - **Evidence Stack:** A temporary memory queue.
        
        - **`Alt+S` (Add):** Pushes a screenshot to the stack (useful for scrolling long problems).
            
        - **`Alt+D` (Flush):** Sends all stacked images to the AI.
            
    - **Auto-Capture:** If `Alt+D` is pressed with an empty stack, the system instantly grabs the current screen (essential for quick fixes/resyncs).
        

### **Module 3: The Persistent Brain (Context Intelligence)**

- **Purpose:** To maintain a continuous, coherent understanding of the interview session. It ensures the AI remembers previous errors, code iterations, and verbal instructions even after the typing buffer is cleared.
    
- **Key Techniques:**
    
    - **Session Memory:** A persistent list (`chat_history`) that stores every interaction (User Image + AI Response) for the session duration.
        
    - **Context Fusion:** Merges visual data (screenshots) with "Ghost State" (what code was just typed) to generate context-aware fixes.
        
    - **"Fill-in-the-Blank" Prompting:** The System Prompt is engineered to generate _only_ the missing code block or specific fix based on the visual gap, without repeating headers or footers.
        

### **Module 4: The Semantic Ear (Audio Sentry) [UPDATED]**

- **Purpose:** To filter high-value coding instructions from background noise and enable "God Mode" user overrides.
    
- **Key Techniques:**
    
    - **Dual-Stream Input:**
        
        - **Stream A (Interviewer):** Captures system audio via `soundcard` loopback.
            
        - **Stream B (User):** Captures physical microphone input (regardless of Zoom/Teams mute status).
            
    - **Performance Transcription:** Uses `faster-whisper` with `tiny.en` model, `int8` quantization, and `beam_size=1` for <0.5s latency.
        
    - **"Passive Density" Filter (Interviewer Stream):**
        
        - Assigns points to words (Tier A: "Hash Map", "Optimize" = 5pts; Tier B: "Change", "Fix" = 2pts).
            
        - **Trigger:** Only activates Hot-Swap if the sentence score exceeds the **Density Threshold (7pts)**. Ignores small talk.
            
    - **"Shadow Commander" (User Stream):**
        
        - **Always-On Trigger:** Any whisper detected on the physical mic (while Zoom is muted) is treated as a direct command (Score = Infinity).
            
        - Allows the user to manually override the bot (e.g., "Undo that," "Use a dictionary").
            
    - **Hot-Swap:** Instantly pauses the Ghost Hand, clears the typing buffer, and requests a new solution based on the audio transcript.
        

### **Module 5: The Control Protocol (Orchestration)**

- **Purpose:** To give the user absolute control over the system, preventing "fighting" between the human and the bot.
    
- **Key Techniques:**
    
    - **The 3-Shortcut Protocol:**
        
        - **`Alt+S`:** Capture Evidence (Multi-part).
            
        - **`Alt+D`:** Deploy (Send to AI & Refill Buffer).
            
        - **`Ctrl+Shift+K`:** Kill Switch (Instant cleanup).
            
    - **Touch-to-Interrupt (Manual Override):** Monitors for **Mouse Clicks** or **Navigation Keys** (Arrows). If detected, the Ghost Hand automatically pauses, allowing the user to manually delete code or place the cursor. Resumes on `Alt+D`.
        

### **Module 6: Forensic Stealth (Security)**

- **Purpose:** To remain invisible to system monitoring tools (Task Manager) and behavioral analysis.
    
- **Key Techniques:**
    
    - **Process Masquerading:** Renames the runtime process to `svchost.exe` or `RuntimeBroker.exe` to look like a system service.
        
    - **Raw Text Output:** Ensures all AI output is stripped of Markdown (```) and line numbers, making it compatible with any text field (Notepad, IDE, Browser Console).
        
    - **Instant Cleanup:** The Kill Switch executes a "scorched earth" policy, releasing all hooks and deleting temporary files immediately.