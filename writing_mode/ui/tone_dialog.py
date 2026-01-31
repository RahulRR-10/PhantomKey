"""
Tone Selection Dialog

Opens automatically when intent is detected.
Allows user to select writing tone before generating text.
"""

import tkinter as tk
from tkinter import ttk
from typing import Optional, Callable
import threading


class ToneDialog:
    """
    Tone selection dialog that appears near the cursor.
    
    Tone options:
    - Professional
    - Friendly
    - Casual
    - Formal
    - Custom
    """
    
    TONES = [
        ("Professional", "💼", "Clear, business-appropriate language"),
        ("Friendly", "😊", "Warm and approachable tone"),
        ("Casual", "👋", "Relaxed, everyday language"),
        ("Formal", "📋", "Proper, traditional format"),
        ("Custom", "✨", "Enter your own tone"),
    ]
    
    def __init__(self, state, config):
        """
        Initialize tone dialog.
        
        Args:
            state: WritingState instance
            config: WritingConfig instance
        """
        self.state = state
        self.config = config
        self.root: Optional[tk.Toplevel] = None
        self.selected_tone: Optional[str] = None
        self.custom_tone: Optional[str] = None
        self._on_select_callback: Optional[Callable] = None
        self._lock = threading.Lock()
    
    def set_on_select(self, callback: Callable[[str, Optional[str]], None]):
        """Set callback for when tone is selected. Args: (tone, custom_text)"""
        self._on_select_callback = callback
    
    def _get_cursor_position(self) -> tuple:
        """Get current cursor position."""
        try:
            import ctypes
            
            class POINT(ctypes.Structure):
                _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
            
            pt = POINT()
            ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
            return pt.x, pt.y
        except:
            # Fallback to center of screen
            return 500, 300
    
    def _setup_styles(self, root: tk.Toplevel):
        """Configure modern styling."""
        self.bg_color = "#1e1e2e"
        self.fg_color = "#cdd6f4"
        self.accent_color = "#89b4fa"
        self.hover_color = "#313244"
        self.button_bg = "#45475a"
        
        root.configure(bg=self.bg_color)
    
    def _create_tone_button(self, parent, tone: str, icon: str, 
                            description: str, row: int) -> tk.Frame:
        """Create a styled tone option button."""
        btn_frame = tk.Frame(parent, bg=self.button_bg, cursor="hand2")
        btn_frame.grid(row=row, column=0, sticky="ew", pady=3, padx=5)
        
        # Inner layout
        inner = tk.Frame(btn_frame, bg=self.button_bg)
        inner.pack(fill="x", padx=10, pady=8)
        
        # Icon
        icon_label = tk.Label(
            inner,
            text=icon,
            font=("Segoe UI Emoji", 16),
            bg=self.button_bg,
            fg=self.fg_color
        )
        icon_label.pack(side="left")
        
        # Text container
        text_frame = tk.Frame(inner, bg=self.button_bg)
        text_frame.pack(side="left", padx=(10, 0), fill="x", expand=True)
        
        # Tone name
        name_label = tk.Label(
            text_frame,
            text=tone,
            font=("Segoe UI", 11, "bold"),
            bg=self.button_bg,
            fg=self.fg_color,
            anchor="w"
        )
        name_label.pack(anchor="w")
        
        # Description
        desc_label = tk.Label(
            text_frame,
            text=description,
            font=("Segoe UI", 9),
            bg=self.button_bg,
            fg="#888888",
            anchor="w"
        )
        desc_label.pack(anchor="w")
        
        # Hover effects
        def on_enter(e):
            btn_frame.configure(bg=self.hover_color)
            inner.configure(bg=self.hover_color)
            icon_label.configure(bg=self.hover_color)
            text_frame.configure(bg=self.hover_color)
            name_label.configure(bg=self.hover_color)
            desc_label.configure(bg=self.hover_color)
        
        def on_leave(e):
            btn_frame.configure(bg=self.button_bg)
            inner.configure(bg=self.button_bg)
            icon_label.configure(bg=self.button_bg)
            text_frame.configure(bg=self.button_bg)
            name_label.configure(bg=self.button_bg)
            desc_label.configure(bg=self.button_bg)
        
        def on_click(e):
            if tone == "Custom":
                self._show_custom_input()
            else:
                self._select_tone(tone)
        
        # Bind events
        for widget in [btn_frame, inner, icon_label, text_frame, name_label, desc_label]:
            widget.bind("<Enter>", on_enter)
            widget.bind("<Leave>", on_leave)
            widget.bind("<Button-1>", on_click)
        
        return btn_frame
    
    def _show_custom_input(self):
        """Show custom tone input field."""
        # Create input dialog
        input_dialog = tk.Toplevel(self.root)
        input_dialog.title("Custom Tone")
        input_dialog.configure(bg=self.bg_color)
        input_dialog.resizable(False, False)
        
        # Center near main dialog
        x, y = self.root.winfo_x(), self.root.winfo_y()
        input_dialog.geometry(f"300x150+{x}+{y + 50}")
        
        # Label
        label = tk.Label(
            input_dialog,
            text="Describe your desired tone:",
            font=("Segoe UI", 10),
            bg=self.bg_color,
            fg=self.fg_color
        )
        label.pack(pady=(15, 5))
        
        # Entry
        entry = tk.Entry(
            input_dialog,
            font=("Segoe UI", 11),
            width=30,
            bg="#313244",
            fg=self.fg_color,
            insertbackground=self.fg_color
        )
        entry.pack(pady=10, padx=15)
        entry.focus_set()
        
        def submit():
            custom = entry.get().strip()
            if custom:
                self.custom_tone = custom
                input_dialog.destroy()
                self._select_tone("Custom")
        
        # Submit button
        submit_btn = tk.Button(
            input_dialog,
            text="Apply",
            font=("Segoe UI", 10),
            bg=self.accent_color,
            fg="#1e1e2e",
            relief="flat",
            command=submit
        )
        submit_btn.pack(pady=10)
        
        # Bind Enter key
        entry.bind("<Return>", lambda e: submit())
        input_dialog.bind("<Escape>", lambda e: input_dialog.destroy())
        
        input_dialog.transient(self.root)
        input_dialog.grab_set()
    
    def _select_tone(self, tone: str):
        """Handle tone selection."""
        self.selected_tone = tone
        self.state.dialog_visible = False
        
        if self.root:
            self.root.destroy()
            self.root = None
        
        if self._on_select_callback:
            self._on_select_callback(tone, self.custom_tone if tone == "Custom" else None)
    
    def _close(self):
        """Close without selection."""
        self.selected_tone = None
        self.state.dialog_visible = False
        
        if self.root:
            self.root.destroy()
            self.root = None
    
    def show(self, intent_text: str = "") -> Optional[tuple]:
        """
        Show the tone selection dialog.
        
        Args:
            intent_text: The detected intent to display
            
        Returns:
            Tuple of (selected_tone, custom_tone) or None if cancelled
        """
        with self._lock:
            if self.root:
                return None  # Already showing
            
            self.state.dialog_visible = True
            self.selected_tone = None
            self.custom_tone = None
        
        # Create root window
        self.root = tk.Tk()
        self.root.title("Select Tone")
        self.root.resizable(False, False)
        self.root.attributes("-topmost", True)
        
        # Remove title bar on Windows for sleeker look
        try:
            self.root.overrideredirect(True)
        except:
            pass
        
        self._setup_styles(self.root)
        
        # Position near cursor
        cursor_x, cursor_y = self._get_cursor_position()
        self.root.geometry(f"+{cursor_x + 20}+{cursor_y + 10}")
        
        # Main container with border
        main_frame = tk.Frame(self.root, bg=self.accent_color)
        main_frame.pack(fill="both", expand=True)
        
        inner_frame = tk.Frame(main_frame, bg=self.bg_color)
        inner_frame.pack(fill="both", expand=True, padx=2, pady=2)
        
        # Header
        header = tk.Frame(inner_frame, bg=self.bg_color)
        header.pack(fill="x", padx=10, pady=(10, 5))
        
        title = tk.Label(
            header,
            text="✍️ Select Tone",
            font=("Segoe UI", 12, "bold"),
            bg=self.bg_color,
            fg=self.fg_color
        )
        title.pack(side="left")
        
        # Close button
        close_btn = tk.Label(
            header,
            text="✕",
            font=("Segoe UI", 12),
            bg=self.bg_color,
            fg="#666666",
            cursor="hand2"
        )
        close_btn.pack(side="right")
        close_btn.bind("<Button-1>", lambda e: self._close())
        
        # Intent preview (if provided)
        if intent_text:
            preview_text = intent_text[:80] + "..." if len(intent_text) > 80 else intent_text
            preview = tk.Label(
                inner_frame,
                text=f"Intent: {preview_text}",
                font=("Segoe UI", 9),
                bg=self.bg_color,
                fg="#666666",
                wraplength=280
            )
            preview.pack(padx=10, pady=(0, 10))
        
        # Tone buttons container
        buttons_frame = tk.Frame(inner_frame, bg=self.bg_color)
        buttons_frame.pack(fill="both", expand=True, padx=5, pady=(0, 10))
        buttons_frame.columnconfigure(0, weight=1)
        
        # Create tone buttons
        for i, (tone, icon, desc) in enumerate(self.TONES):
            self._create_tone_button(buttons_frame, tone, icon, desc, i)
        
        # Keyboard shortcuts
        self.root.bind("1", lambda e: self._select_tone("Professional"))
        self.root.bind("2", lambda e: self._select_tone("Friendly"))
        self.root.bind("3", lambda e: self._select_tone("Casual"))
        self.root.bind("4", lambda e: self._select_tone("Formal"))
        self.root.bind("5", lambda e: self._show_custom_input())
        self.root.bind("<Escape>", lambda e: self._close())
        
        # Focus
        self.root.focus_force()
        
        # Run
        self.root.mainloop()
        
        # Return tuple of (tone, custom)
        if self.selected_tone:
            return (self.selected_tone, self.custom_tone)
        return None


def show_tone_dialog(state, config, intent_text: str = "", 
                     callback: Optional[Callable] = None) -> Optional[str]:
    """
    Convenience function to show tone dialog.
    
    Args:
        state: WritingState instance
        config: WritingConfig instance
        intent_text: The detected intent
        callback: Optional callback for selection
        
    Returns:
        Selected tone or None
    """
    dialog = ToneDialog(state, config)
    if callback:
        dialog.set_on_select(callback)
    return dialog.show(intent_text)


# For testing
if __name__ == "__main__":
    from writing_mode.state import state
    from writing_mode.config import config
    
    def on_tone_selected(tone, custom):
        print(f"Selected: {tone}")
        if custom:
            print(f"Custom: {custom}")
    
    result = show_tone_dialog(
        state, config,
        intent_text="Reply saying I'll join the meeting tomorrow at 3pm",
        callback=on_tone_selected
    )
    print(f"Final result: {result}")
