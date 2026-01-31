"""
Style Upload Dialog

Optional dialog on Writing Mode startup for uploading sample documents
to learn user's writing style.
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from typing import Optional, List, Callable
import os
import threading


class StyleUploadDialog:
    """
    Style upload dialog for learning user's writing patterns.
    
    Features:
    - File picker for emails/documents
    - Multiple file selection
    - Skip button available
    - Preview of loaded files
    """
    
    SUPPORTED_EXTENSIONS = [
        ("Text files", "*.txt"),
        ("Email files", "*.eml"),
        ("All files", "*.*"),
    ]
    
    def __init__(self, state=None, config=None):
        """
        Initialize style upload dialog.
        
        Args:
            state: WritingState instance (optional)
            config: WritingConfig instance (optional)
        """
        self.state = state
        self.config = config
        self.root: Optional[tk.Toplevel] = None
        self.uploaded_files: List[str] = []
        self.skipped: bool = False
        self._on_complete_callback: Optional[Callable] = None
        self._file_listbox: Optional[tk.Listbox] = None
    
    def set_on_complete(self, callback: Callable[[List[str], bool], None]):
        """Set callback for when dialog completes. Args: (files, skipped)"""
        self._on_complete_callback = callback
    
    def _setup_styles(self, root: tk.Toplevel):
        """Configure modern styling."""
        self.bg_color = "#1e1e2e"
        self.fg_color = "#cdd6f4"
        self.accent_color = "#a6e3a1"  # Green for success/upload
        self.secondary_color = "#89b4fa"
        self.button_bg = "#45475a"
        self.hover_color = "#585b70"
        
        root.configure(bg=self.bg_color)
    
    def _center_window(self, root: tk.Toplevel, width: int, height: int):
        """Center window on screen."""
        screen_width = root.winfo_screenwidth()
        screen_height = root.winfo_screenheight()
        x = (screen_width - width) // 2
        y = (screen_height - height) // 2
        root.geometry(f"{width}x{height}+{x}+{y}")
    
    def _add_files(self):
        """Open file picker and add selected files."""
        files = filedialog.askopenfilenames(
            title="Select Writing Samples",
            filetypes=self.SUPPORTED_EXTENSIONS,
            parent=self.root
        )
        
        for file_path in files:
            if file_path not in self.uploaded_files:
                self.uploaded_files.append(file_path)
        
        # Update list after adding all files
        if files:
            self._update_file_list()
    
    def _remove_selected(self):
        """Remove selected file from list."""
        if not self.uploaded_files:
            return  # Nothing to remove (placeholder only)
        
        selection = self._file_listbox.curselection()
        if selection:
            index = selection[0]
            if index < len(self.uploaded_files):
                self.uploaded_files.pop(index)
                self._update_file_list()
    
    def _update_file_list(self):
        """Update the file listbox."""
        self._file_listbox.delete(0, tk.END)
        
        if not self.uploaded_files:
            # Show placeholder
            self._file_listbox.insert(tk.END, "No files added yet...")
            self._file_listbox.itemconfig(0, fg="#666666")
        else:
            # Show actual files
            for file_path in self.uploaded_files:
                filename = os.path.basename(file_path)
                self._file_listbox.insert(tk.END, filename)
    
    def _skip(self):
        """Skip style upload."""
        self.skipped = True
        self._complete()
    
    def _analyze(self):
        """Analyze uploaded files."""
        if not self.uploaded_files:
            messagebox.showinfo(
                "No Files", 
                "Please add at least one writing sample, or click Skip.",
                parent=self.root
            )
            return
        
        # Start analysis in background
        self._show_analyzing()
    
    def _show_analyzing(self):
        """Show analyzing progress."""
        # Disable buttons
        for widget in self.root.winfo_children():
            if isinstance(widget, tk.Button):
                widget.configure(state="disabled")
        
        # Show progress
        progress_label = tk.Label(
            self.root,
            text="Analyzing writing style...",
            font=("Segoe UI", 10),
            bg=self.bg_color,
            fg=self.accent_color
        )
        progress_label.pack(pady=10)
        
        # Run analysis
        def run_analysis():
            try:
                from writing_mode.context.style_summarizer import StyleSummarizer
                
                summarizer = StyleSummarizer()
                summarizer.load_samples_from_files(self.uploaded_files)
                profile = summarizer.analyze()
                
                # Update state if available
                if self.state:
                    from writing_mode.state import WritingStyleSummary
                    self.state.writing_style_summary = WritingStyleSummary(
                        tone=profile.tone,
                        avg_sentence_length=profile.avg_sentence_length,
                        common_greetings=profile.common_greetings,
                        common_closings=profile.common_closings,
                        vocabulary_level=profile.vocabulary_level,
                        use_contractions=profile.use_contractions,
                        use_emojis=profile.use_emojis,
                        signature=profile.signature
                    )
                
                # Complete
                self.root.after(0, self._complete)
                
            except Exception as e:
                print(f"Style analysis error: {e}")
                self.root.after(0, self._complete)
        
        thread = threading.Thread(target=run_analysis, daemon=True)
        thread.start()
    
    def _complete(self):
        """Complete the dialog."""
        if self.root:
            self.root.destroy()
            self.root = None
        
        if self._on_complete_callback:
            self._on_complete_callback(self.uploaded_files, self.skipped)
    
    def show(self) -> tuple:
        """
        Show the style upload dialog.
        
        Returns:
            Tuple of (uploaded_files, skipped)
        """
        self.root = tk.Tk()
        self.root.title("Writing Style Setup")
        self.root.resizable(False, False)
        
        self._setup_styles(self.root)
        self._center_window(self.root, 450, 480)  # Increased height for buttons
        
        # Header
        header_frame = tk.Frame(self.root, bg=self.bg_color)
        header_frame.pack(fill="x", padx=20, pady=(20, 10))
        
        title = tk.Label(
            header_frame,
            text="📝 Learn Your Writing Style",
            font=("Segoe UI", 16, "bold"),
            bg=self.bg_color,
            fg=self.fg_color
        )
        title.pack(anchor="w")
        
        subtitle = tk.Label(
            header_frame,
            text="Upload sample emails or documents to personalize your writing assistant.",
            font=("Segoe UI", 10),
            bg=self.bg_color,
            fg="#888888",
            wraplength=400,
            justify="left"
        )
        subtitle.pack(anchor="w", pady=(5, 0))
        
        # File list frame
        list_frame = tk.Frame(self.root, bg=self.bg_color)
        list_frame.pack(fill="both", expand=True, padx=20, pady=10)
        
        # Listbox with scrollbar
        list_container = tk.Frame(list_frame, bg=self.button_bg)
        list_container.pack(fill="both", expand=True)
        
        scrollbar = tk.Scrollbar(list_container)
        scrollbar.pack(side="right", fill="y")
        
        self._file_listbox = tk.Listbox(
            list_container,
            font=("Segoe UI", 10),
            bg="#313244",
            fg=self.fg_color,
            selectbackground=self.secondary_color,
            selectforeground="#1e1e2e",
            relief="flat",
            yscrollcommand=scrollbar.set
        )
        self._file_listbox.pack(fill="both", expand=True, padx=2, pady=2)
        scrollbar.config(command=self._file_listbox.yview)
        
        # Show placeholder text initially
        self._update_file_list()
        
        # File buttons
        file_btn_frame = tk.Frame(list_frame, bg=self.bg_color)
        file_btn_frame.pack(fill="x", pady=(10, 0))
        
        add_btn = tk.Button(
            file_btn_frame,
            text="➕ Add Files",
            font=("Segoe UI", 10),
            bg=self.secondary_color,
            fg="#1e1e2e",
            relief="flat",
            padx=15,
            pady=5,
            cursor="hand2",
            command=self._add_files
        )
        add_btn.pack(side="left")
        
        remove_btn = tk.Button(
            file_btn_frame,
            text="Remove",
            font=("Segoe UI", 10),
            bg=self.button_bg,
            fg=self.fg_color,
            relief="flat",
            padx=15,
            pady=5,
            cursor="hand2",
            command=self._remove_selected
        )
        remove_btn.pack(side="left", padx=(10, 0))
        
        # Bottom buttons
        bottom_frame = tk.Frame(self.root, bg=self.bg_color)
        bottom_frame.pack(fill="x", padx=20, pady=20)
        
        skip_btn = tk.Button(
            bottom_frame,
            text="Skip for Now",
            font=("Segoe UI", 10),
            bg=self.button_bg,
            fg=self.fg_color,
            relief="flat",
            padx=20,
            pady=8,
            cursor="hand2",
            command=self._skip
        )
        skip_btn.pack(side="left")
        
        analyze_btn = tk.Button(
            bottom_frame,
            text="Analyze Style ✨",
            font=("Segoe UI", 10, "bold"),
            bg=self.accent_color,
            fg="#1e1e2e",
            relief="flat",
            padx=20,
            pady=8,
            cursor="hand2",
            command=self._analyze
        )
        analyze_btn.pack(side="right")
        
        # Handle close
        self.root.protocol("WM_DELETE_WINDOW", self._skip)
        self.root.bind("<Escape>", lambda e: self._skip())
        
        # Focus
        self.root.focus_force()
        
        # Run
        self.root.mainloop()
        
        return (self.uploaded_files, self.skipped)


def show_style_upload_dialog(state=None, config=None,
                             callback: Optional[Callable] = None) -> tuple:
    """
    Convenience function to show style upload dialog.
    
    Args:
        state: WritingState instance (optional)
        config: WritingConfig instance (optional)
        callback: Optional callback for completion
        
    Returns:
        Tuple of (uploaded_files, skipped)
    """
    dialog = StyleUploadDialog(state, config)
    if callback:
        dialog.set_on_complete(callback)
    return dialog.show()


# For testing
if __name__ == "__main__":
    def on_complete(files, skipped):
        if skipped:
            print("User skipped style upload")
        else:
            print(f"Uploaded {len(files)} files:")
            for f in files:
                print(f"  - {f}")
    
    files, skipped = show_style_upload_dialog(callback=on_complete)
    print(f"\nResult: {len(files)} files, skipped={skipped}")
