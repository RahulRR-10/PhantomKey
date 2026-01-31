"""
PhantomKey Application Entry Point

Main entry point that shows the mode selector and launches
either Coding Mode or Writing Mode based on user selection.

Usage:
    python app.py
"""

import sys
import os

# Add project root to path
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_root)


def main():
    """Main entry point for PhantomKey."""
    from ui.mode_selector import select_mode
    
    print("=" * 50)
    print("  PhantomKey - AI-Powered Assistant")
    print("=" * 50)
    print()
    
    # Show mode selector
    selected_mode = select_mode()
    
    if selected_mode is None:
        print("No mode selected. Exiting.")
        sys.exit(0)
    
    print(f"Selected mode: {selected_mode.upper()}")
    print()
    
    if selected_mode == "coding":
        # Launch Coding Mode (existing PhantomKey)
        print("Launching Coding Mode...")
        print("-" * 50)
        
        # Import and run the existing main.py from Phantom-Key
        phantom_key_path = os.path.join(project_root, "Phantom-Key")
        sys.path.insert(0, phantom_key_path)
        
        try:
            # Change to Phantom-Key directory for proper imports
            os.chdir(phantom_key_path)
            from main import main as coding_main
            coding_main()
        except ImportError as e:
            print(f"Error: Could not import Coding Mode: {e}")
            print("Make sure the Phantom-Key directory exists with main.py")
            sys.exit(1)
        except Exception as e:
            print(f"Error launching Coding Mode: {e}")
            sys.exit(1)
            
    elif selected_mode == "writing":
        # Launch Writing Mode
        print("Launching Writing Mode...")
        print("-" * 50)
        
        try:
            from writing_mode.writing_launcher import launch_writing_mode
            launch_writing_mode()
        except ImportError as e:
            print(f"Error: Could not import Writing Mode: {e}")
            print("Make sure writing_mode package is properly set up")
            sys.exit(1)
        except Exception as e:
            print(f"Error launching Writing Mode: {e}")
            sys.exit(1)
    
    else:
        print(f"Unknown mode: {selected_mode}")
        sys.exit(1)


if __name__ == "__main__":
    main()
