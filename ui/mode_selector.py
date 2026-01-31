"""
PhantomKey Mode Selector UI

A clean, modern UI for selecting between Coding and Writing modes.
Uses tkinter for cross-platform compatibility.
"""

import tkinter as tk
from tkinter import ttk
import sys
from typing import Optional


class ModeSelector:
    """
    Modern mode selection dialog for PhantomKey.
    
    Displays two prominent buttons for Coding and Writing mode selection.
    Returns the selected mode as a string.
    """
    
    def __init__(self):
        self.selected_mode: Optional[str] = None
        self.root: Optional[tk.Tk] = None
        
    def _setup_styles(self):
        """Configure modern styling for the UI."""
        style = ttk.Style()
        
        # Configure dark theme colors
        self.bg_color = "#1a1a2e"
        self.fg_color = "#eaeaea"
        self.accent_coding = "#4a90d9"
        self.accent_writing = "#6c5ce7"
        self.hover_coding = "#5aa0e9"
        self.hover_writing = "#7c6cf7"
        
        # Configure root window
        self.root.configure(bg=self.bg_color)
        
    def _create_button(self, parent, text: str, icon: str, color: str, 
                       hover_color: str, command) -> tk.Frame:
        """Create a styled mode button."""
        # Button container
        btn_frame = tk.Frame(parent, bg=color, cursor="hand2")
        btn_frame.pack(side=tk.LEFT, padx=20, pady=10)
        
        # Add padding frame
        inner_frame = tk.Frame(btn_frame, bg=color)
        inner_frame.pack(padx=30, pady=25)
        
        # Icon label
        icon_label = tk.Label(
            inner_frame,
            text=icon,
            font=("Segoe UI Emoji", 36),
            bg=color,
            fg=self.fg_color
        )
        icon_label.pack(pady=(0, 10))
        
        # Text label
        text_label = tk.Label(
            inner_frame,
            text=text,
            font=("Segoe UI", 16, "bold"),
            bg=color,
            fg=self.fg_color
        )
        text_label.pack()
        
        # Bind hover effects and click
        def on_enter(e):
            btn_frame.configure(bg=hover_color)
            inner_frame.configure(bg=hover_color)
            icon_label.configure(bg=hover_color)
            text_label.configure(bg=hover_color)
            
        def on_leave(e):
            btn_frame.configure(bg=color)
            inner_frame.configure(bg=color)
            icon_label.configure(bg=color)
            text_label.configure(bg=color)
        
        def on_click(e):
            command()
        
        # Bind events to all widgets
        for widget in [btn_frame, inner_frame, icon_label, text_label]:
            widget.bind("<Enter>", on_enter)
            widget.bind("<Leave>", on_leave)
            widget.bind("<Button-1>", on_click)
        
        return btn_frame
    
    def _select_coding(self):
        """Handle Coding mode selection."""
        self.selected_mode = "coding"
        self.root.destroy()
    
    def _select_writing(self):
        """Handle Writing mode selection."""
        self.selected_mode = "writing"
        self.root.destroy()
    
    def _center_window(self, width: int, height: int):
        """Center the window on screen."""
        screen_width = self.root.winfo_screenwidth()
        screen_height = self.root.winfo_screenheight()
        x = (screen_width - width) // 2
        y = (screen_height - height) // 2
        self.root.geometry(f"{width}x{height}+{x}+{y}")
    
    def show(self) -> Optional[str]:
        """
        Display the mode selector dialog and wait for user selection.
        
        Returns:
            str: "coding" or "writing" based on user selection,
                 None if dialog was closed without selection.
        """
        self.root = tk.Tk()
        self.root.title("PhantomKey - Select Mode")
        self.root.resizable(False, False)
        
        # Remove window decorations for cleaner look (optional)
        # self.root.overrideredirect(True)
        
        self._setup_styles()
        self._center_window(500, 280)
        
        # Title
        title_label = tk.Label(
            self.root,
            text="⚡ PhantomKey",
            font=("Segoe UI", 24, "bold"),
            bg=self.bg_color,
            fg=self.fg_color
        )
        title_label.pack(pady=(25, 5))
        
        # Subtitle
        subtitle_label = tk.Label(
            self.root,
            text="Select your mode",
            font=("Segoe UI", 12),
            bg=self.bg_color,
            fg="#888888"
        )
        subtitle_label.pack(pady=(0, 20))
        
        # Button container
        button_container = tk.Frame(self.root, bg=self.bg_color)
        button_container.pack(expand=True)
        
        # Coding button
        self._create_button(
            button_container,
            text="Coding",
            icon="💻",
            color=self.accent_coding,
            hover_color=self.hover_coding,
            command=self._select_coding
        )
        
        # Writing button
        self._create_button(
            button_container,
            text="Writing",
            icon="✍️",
            color=self.accent_writing,
            hover_color=self.hover_writing,
            command=self._select_writing
        )
        
        # Handle window close
        self.root.protocol("WM_DELETE_WINDOW", self.root.destroy)
        
        # Keyboard shortcuts
        self.root.bind("c", lambda e: self._select_coding())
        self.root.bind("C", lambda e: self._select_coding())
        self.root.bind("w", lambda e: self._select_writing())
        self.root.bind("W", lambda e: self._select_writing())
        self.root.bind("<Escape>", lambda e: self.root.destroy())
        
        # Focus the window
        self.root.focus_force()
        
        # Run the dialog
        self.root.mainloop()
        
        return self.selected_mode


def select_mode() -> Optional[str]:
    """
    Convenience function to show mode selector and return selection.
    
    Returns:
        str: "coding" or "writing" based on user selection,
             None if dialog was closed without selection.
    """
    selector = ModeSelector()
    return selector.show()


# For testing
if __name__ == "__main__":
    mode = select_mode()
    if mode:
        print(f"Selected mode: {mode}")
    else:
        print("No mode selected")
        sys.exit(1)
