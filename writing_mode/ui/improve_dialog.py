"""
Improve Dialog

Opens automatically when partial AI text is selected.
Allows user to choose how to improve the selected text.
"""

import tkinter as tk
from typing import Optional, Callable
import threading


class ImproveDialog:
    """
    Improvement selection dialog for refining AI-generated text.
    
    Improve options:
    - Shorter
    - Clearer
    - More formal
    - Softer
    - Custom
    """
    
    IMPROVEMENTS = [
        ("Shorter", "📝", "Make it more concise"),
        ("Clearer", "💡", "Improve clarity and readability"),
        ("More formal", "👔", "Use more professional language"),
        ("Softer", "🌸", "Make it gentler and more diplomatic"),
        ("Custom", "✨", "Enter your own instruction"),
    ]
    
    def __init__(self, state, config):
        """
        Initialize improve dialog.
        
        Args:
            state: WritingState instance
            config: WritingConfig instance
        """
        self.state = state
        self.config = config
        self.root: Optional[tk.Toplevel] = None
        self.selected_improvement: Optional[str] = None
        self.custom_instruction: Optional[str] = None
        self._on_select_callback: Optional[Callable] = None
        self._lock = threading.Lock()
    
    def set_on_select(self, callback: Callable[[str, Optional[str], str], None]):
        """Set callback for when improvement is selected. Args: (improvement, custom_text, selected_text)"""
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
            return 500, 300
    
    def _setup_styles(self, root: tk.Toplevel):
        """Configure modern styling."""
        self.bg_color = "#1e1e2e"
        self.fg_color = "#cdd6f4"
        self.accent_color = "#f5c2e7"  # Pink accent for improve
        self.hover_color = "#313244"
        self.button_bg = "#45475a"
        
        root.configure(bg=self.bg_color)
    
    def _create_improve_button(self, parent, improvement: str, icon: str,
                               description: str, row: int) -> tk.Frame:
        """Create a styled improvement option button."""
        btn_frame = tk.Frame(parent, bg=self.button_bg, cursor="hand2")
        btn_frame.grid(row=row, column=0, sticky="ew", pady=3, padx=5)
        
        inner = tk.Frame(btn_frame, bg=self.button_bg)
        inner.pack(fill="x", padx=10, pady=8)
        
        icon_label = tk.Label(
            inner,
            text=icon,
            font=("Segoe UI Emoji", 16),
            bg=self.button_bg,
            fg=self.fg_color
        )
        icon_label.pack(side="left")
        
        text_frame = tk.Frame(inner, bg=self.button_bg)
        text_frame.pack(side="left", padx=(10, 0), fill="x", expand=True)
        
        name_label = tk.Label(
            text_frame,
            text=improvement,
            font=("Segoe UI", 11, "bold"),
            bg=self.button_bg,
            fg=self.fg_color,
            anchor="w"
        )
        name_label.pack(anchor="w")
        
        desc_label = tk.Label(
            text_frame,
            text=description,
            font=("Segoe UI", 9),
            bg=self.button_bg,
            fg="#888888",
            anchor="w"
        )
        desc_label.pack(anchor="w")
        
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
            if improvement == "Custom":
                self._show_custom_input()
            else:
                self._select_improvement(improvement)
        
        for widget in [btn_frame, inner, icon_label, text_frame, name_label, desc_label]:
            widget.bind("<Enter>", on_enter)
            widget.bind("<Leave>", on_leave)
            widget.bind("<Button-1>", on_click)
        
        return btn_frame
    
    def _show_custom_input(self):
        """Show custom improvement input field."""
        input_dialog = tk.Toplevel(self.root)
        input_dialog.title("Custom Improvement")
        input_dialog.configure(bg=self.bg_color)
        input_dialog.resizable(False, False)
        
        x, y = self.root.winfo_x(), self.root.winfo_y()
        input_dialog.geometry(f"350x150+{x}+{y + 50}")
        
        label = tk.Label(
            input_dialog,
            text="How would you like to improve the text?",
            font=("Segoe UI", 10),
            bg=self.bg_color,
            fg=self.fg_color
        )
        label.pack(pady=(15, 5))
        
        entry = tk.Entry(
            input_dialog,
            font=("Segoe UI", 11),
            width=35,
            bg="#313244",
            fg=self.fg_color,
            insertbackground=self.fg_color
        )
        entry.pack(pady=10, padx=15)
        entry.focus_set()
        
        def submit():
            custom = entry.get().strip()
            if custom:
                self.custom_instruction = custom
                input_dialog.destroy()
                self._select_improvement("Custom")
        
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
        
        entry.bind("<Return>", lambda e: submit())
        input_dialog.bind("<Escape>", lambda e: input_dialog.destroy())
        
        input_dialog.transient(self.root)
        input_dialog.grab_set()
    
    def _select_improvement(self, improvement: str):
        """Handle improvement selection."""
        self.selected_improvement = improvement
        self.state.dialog_visible = False
        
        selected_text = getattr(self, '_selected_text', '')
        
        if self.root:
            self.root.destroy()
            self.root = None
        
        if self._on_select_callback:
            custom = self.custom_instruction if improvement == "Custom" else None
            self._on_select_callback(improvement, custom, selected_text)
    
    def _close(self):
        """Close without selection."""
        self.selected_improvement = None
        self.state.dialog_visible = False
        
        if self.root:
            self.root.destroy()
            self.root = None
    
    def show(self, selected_text: str = "") -> Optional[str]:
        """
        Show the improvement selection dialog.
        
        Args:
            selected_text: The selected text to improve
            
        Returns:
            Selected improvement or None if cancelled
        """
        with self._lock:
            if self.root:
                return None
            
            self.state.dialog_visible = True
            self.selected_improvement = None
            self.custom_instruction = None
            self._selected_text = selected_text
        
        self.root = tk.Toplevel()
        self.root.title("Improve Text")
        self.root.resizable(False, False)
        self.root.attributes("-topmost", True)
        
        try:
            self.root.overrideredirect(True)
        except:
            pass
        
        self._setup_styles(self.root)
        
        cursor_x, cursor_y = self._get_cursor_position()
        self.root.geometry(f"+{cursor_x + 20}+{cursor_y + 10}")
        
        # Main container
        main_frame = tk.Frame(self.root, bg=self.accent_color)
        main_frame.pack(fill="both", expand=True)
        
        inner_frame = tk.Frame(main_frame, bg=self.bg_color)
        inner_frame.pack(fill="both", expand=True, padx=2, pady=2)
        
        # Header
        header = tk.Frame(inner_frame, bg=self.bg_color)
        header.pack(fill="x", padx=10, pady=(10, 5))
        
        title = tk.Label(
            header,
            text="✨ Improve Selection",
            font=("Segoe UI", 12, "bold"),
            bg=self.bg_color,
            fg=self.fg_color
        )
        title.pack(side="left")
        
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
        
        # Selection preview
        if selected_text:
            preview_text = selected_text[:100] + "..." if len(selected_text) > 100 else selected_text
            preview = tk.Label(
                inner_frame,
                text=f'"{preview_text}"',
                font=("Segoe UI", 9, "italic"),
                bg=self.bg_color,
                fg="#666666",
                wraplength=280
            )
            preview.pack(padx=10, pady=(0, 10))
        
        # Improvement buttons
        buttons_frame = tk.Frame(inner_frame, bg=self.bg_color)
        buttons_frame.pack(fill="both", expand=True, padx=5, pady=(0, 10))
        buttons_frame.columnconfigure(0, weight=1)
        
        for i, (improvement, icon, desc) in enumerate(self.IMPROVEMENTS):
            self._create_improve_button(buttons_frame, improvement, icon, desc, i)
        
        # Keyboard shortcuts
        self.root.bind("1", lambda e: self._select_improvement("Shorter"))
        self.root.bind("2", lambda e: self._select_improvement("Clearer"))
        self.root.bind("3", lambda e: self._select_improvement("More formal"))
        self.root.bind("4", lambda e: self._select_improvement("Softer"))
        self.root.bind("5", lambda e: self._show_custom_input())
        self.root.bind("<Escape>", lambda e: self._close())
        
        self.root.focus_force()
        self.root.mainloop()
        
        return self.selected_improvement


def show_improve_dialog(state, config, selected_text: str = "",
                        callback: Optional[Callable] = None) -> Optional[str]:
    """
    Convenience function to show improve dialog.
    
    Args:
        state: WritingState instance
        config: WritingConfig instance
        selected_text: The text to improve
        callback: Optional callback for selection
        
    Returns:
        Selected improvement or None
    """
    dialog = ImproveDialog(state, config)
    if callback:
        dialog.set_on_select(callback)
    return dialog.show(selected_text)


# For testing
if __name__ == "__main__":
    from writing_mode.state import state
    from writing_mode.config import config
    
    def on_improvement(improvement, custom, text):
        print(f"Selected: {improvement}")
        if custom:
            print(f"Custom: {custom}")
        print(f"Text: {text[:50]}...")
    
    result = show_improve_dialog(
        state, config,
        selected_text="I would be happy to help you with this matter at your earliest convenience.",
        callback=on_improvement
    )
    print(f"Final result: {result}")
