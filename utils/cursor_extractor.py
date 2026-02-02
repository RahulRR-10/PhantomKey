# ============================================================
# PhantomKey v6.0 - Web IDE Cursor Extractor
# ============================================================
# Extracts cursor position from web-based IDEs using JS injection
# Supports: Monaco (LeetCode), CodeMirror (GFG), Ace editors
# ============================================================

import sys
import os
from typing import Optional, Dict

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class WebIDECursorExtractor:
    """
    Extracts cursor position from web-based IDEs using JavaScript injection.
    Works for: LeetCode, GeeksforGeeks, CodeChef, HackerRank, etc.
    """
    
    def __init__(self, driver=None):
        """
        Initialize the cursor extractor.
        
        Args:
            driver: Selenium WebDriver instance (optional for now)
        """
        self.driver = driver
        self.enabled = driver is not None
    
    def get_cursor_position(self) -> Optional[Dict]:
        """
        Injects JS into the page to read Monaco/CodeMirror editor cursor.
        
        Returns:
            Dict with cursor info or None if extraction fails
        """
        if not self.enabled:
            print("[CursorExtractor] Selenium driver not available - skipping JS extraction")
            return None
        
        try:
            # Detect which editor framework is being used
            editor_type = self._detect_editor_type()
            print(f"[CursorExtractor] Detected editor type: {editor_type}")
            
            if editor_type == 'monaco':
                return self._extract_from_monaco()
            elif editor_type == 'codemirror':
                return self._extract_from_codemirror()
            elif editor_type == 'ace':
                return self._extract_from_ace()
            else:
                print(f"[CursorExtractor] Unsupported editor type: {editor_type}")
                return None
                
        except Exception as e:
            print(f"[CursorExtractor] Error extracting cursor: {e}")
            return None
    
    def _detect_editor_type(self) -> str:
        """
        Detect which code editor is used on the page.
        """
        js_detection = """
        if (window.monaco) return 'monaco';
        if (document.querySelector('.CodeMirror')) return 'codemirror';
        if (window.ace) return 'ace';
        return 'unknown';
        """
        return self.driver.execute_script(js_detection)
    
    def _extract_from_monaco(self) -> Dict:
        """
        Monaco Editor (used by LeetCode, VS Code web).
        """
        js_code = """
        // Get the Monaco editor instance
        let editor = monaco.editor.getEditors()[0];
        if (!editor) {
            // Try alternative method
            editor = document.querySelector('.monaco-editor')?.__editor;
        }
        
        if (!editor) {
            return {error: 'No Monaco editor found'};
        }
        
        // Get cursor position
        let position = editor.getPosition();
        let model = editor.getModel();
        
        // Get line content
        let lineContent = model.getLineContent(position.lineNumber);
        
        // Get total lines
        let totalLines = model.getLineCount();
        
        // Get entire code
        let fullCode = model.getValue();
        
        // Get visible range
        let visibleRanges = editor.getVisibleRanges();
        
        return {
            line: position.lineNumber,
            column: position.column,
            lineContent: lineContent,
            totalLines: totalLines,
            fullCode: fullCode,
            visibleRange: visibleRanges[0] || null,
            editorType: 'monaco'
        };
        """
        
        result = self.driver.execute_script(js_code)
        
        if 'error' in result:
            raise Exception(result['error'])
        
        print(f"[CursorExtractor] Monaco editor - Line {result['line']}, Column {result['column']}")
        return result
    
    def _extract_from_codemirror(self) -> Dict:
        """
        CodeMirror (used by GeeksforGeeks, HackerRank).
        """
        js_code = """
        // Get CodeMirror instance
        let cm = document.querySelector('.CodeMirror').CodeMirror;
        
        if (!cm) {
            return {error: 'No CodeMirror instance found'};
        }
        
        // Get cursor position
        let cursor = cm.getCursor();
        
        // Get line content
        let lineContent = cm.getLine(cursor.line);
        
        // Get total lines
        let totalLines = cm.lineCount();
        
        // Get entire code
        let fullCode = cm.getValue();
        
        return {
            line: cursor.line + 1,  // CodeMirror uses 0-indexed lines
            column: cursor.ch,
            lineContent: lineContent,
            totalLines: totalLines,
            fullCode: fullCode,
            editorType: 'codemirror'
        };
        """
        
        result = self.driver.execute_script(js_code)
        
        if 'error' in result:
            raise Exception(result['error'])
        
        print(f"[CursorExtractor] CodeMirror editor - Line {result['line']}, Column {result['column']}")
        return result
    
    def _extract_from_ace(self) -> Dict:
        """
        Ace Editor (used by some older platforms).
        """
        js_code = """
        // Get Ace editor instance
        let editor = ace.edit(document.querySelector('.ace_editor'));
        
        if (!editor) {
            return {error: 'No Ace editor found'};
        }
        
        // Get cursor position
        let cursor = editor.getCursorPosition();
        
        // Get line content
        let lineContent = editor.session.getLine(cursor.row);
        
        // Get total lines
        let totalLines = editor.session.getLength();
        
        // Get entire code
        let fullCode = editor.getValue();
        
        return {
            line: cursor.row + 1,  // Ace uses 0-indexed rows
            column: cursor.column,
            lineContent: lineContent,
            totalLines: totalLines,
            fullCode: fullCode,
            editorType: 'ace'
        };
        """
        
        result = self.driver.execute_script(js_code)
        
        if 'error' in result:
            raise Exception(result['error'])
        
        print(f"[CursorExtractor] Ace editor - Line {result['line']}, Column {result['column']}")
        return result

    # ============================================================
    # CURSOR TELEPORTATION - Set cursor position directly via JS
    # ============================================================
    
    def set_cursor_position(self, line: int, column: int) -> bool:
        """
        Teleport cursor directly to (line, column) using JavaScript injection.
        
        This bypasses arrow key navigation for instant, human-like cursor movement.
        The cursor appears at the target position immediately without visible
        traversal through intermediate positions.
        
        Args:
            line: 1-indexed line number
            column: 1-indexed column number
            
        Returns:
            True if cursor was set successfully, False otherwise
        """
        if not self.enabled:
            print("[CursorExtractor] Selenium driver not available - cannot teleport cursor")
            return False
        
        try:
            # Detect which editor framework is being used
            editor_type = self._detect_editor_type()
            print(f"[CursorExtractor] Teleporting cursor to ({line}, {column}) in {editor_type} editor...")
            
            if editor_type == 'monaco':
                return self._set_position_monaco(line, column)
            elif editor_type == 'codemirror':
                return self._set_position_codemirror(line, column)
            elif editor_type == 'ace':
                return self._set_position_ace(line, column)
            else:
                print(f"[CursorExtractor] Unsupported editor type for teleport: {editor_type}")
                return False
                
        except Exception as e:
            print(f"[CursorExtractor] Error teleporting cursor: {e}")
            return False
    
    def _set_position_monaco(self, line: int, column: int) -> bool:
        """
        Set cursor position in Monaco Editor (LeetCode, VS Code web).
        
        Uses Monaco's setPosition() and revealPosition() APIs for instant teleport.
        """
        js_code = f"""
        // Get the Monaco editor instance
        let editor = monaco.editor.getEditors()[0];
        if (!editor) {{
            editor = document.querySelector('.monaco-editor')?.__editor;
        }}
        
        if (!editor) {{
            return {{success: false, error: 'No Monaco editor found'}};
        }}
        
        // Create position object (Monaco uses 1-indexed positions)
        let targetPosition = {{
            lineNumber: {line},
            column: {column}
        }};
        
        // Set cursor position
        editor.setPosition(targetPosition);
        
        // Reveal the position (scroll into view if needed)
        editor.revealPositionInCenter(targetPosition);
        
        // Focus the editor to ensure it's active
        editor.focus();
        
        // Verify position was set
        let newPos = editor.getPosition();
        
        return {{
            success: true,
            line: newPos.lineNumber,
            column: newPos.column
        }};
        """
        
        result = self.driver.execute_script(js_code)
        
        if result is None:
            print(f"[CursorExtractor] ✗ Monaco teleport returned None")
            return False
        
        if result.get('success'):
            print(f"[CursorExtractor] ✓ Monaco cursor teleported to ({result['line']}, {result['column']})")
            return True
        else:
            print(f"[CursorExtractor] ✗ Monaco teleport failed: {result.get('error', 'Unknown error')}")
            return False
    
    def _set_position_codemirror(self, line: int, column: int) -> bool:
        """
        Set cursor position in CodeMirror (GeeksforGeeks, HackerRank).
        
        Uses CodeMirror's setCursor() API for instant teleport.
        Note: CodeMirror uses 0-indexed line numbers internally.
        """
        js_code = f"""
        // Get CodeMirror instance
        let cm = document.querySelector('.CodeMirror').CodeMirror;
        
        if (!cm) {{
            return {{success: false, error: 'No CodeMirror instance found'}};
        }}
        
        // CodeMirror uses 0-indexed lines, so subtract 1
        let targetLine = {line} - 1;
        let targetColumn = {column} - 1;  // Also 0-indexed for ch
        
        // Set cursor position
        cm.setCursor({{line: targetLine, ch: targetColumn}});
        
        // Scroll cursor into view
        cm.scrollIntoView(null, 50);  // 50px margin
        
        // Focus the editor
        cm.focus();
        
        // Verify position
        let newPos = cm.getCursor();
        
        return {{
            success: true,
            line: newPos.line + 1,  // Convert back to 1-indexed
            column: newPos.ch + 1
        }};
        """
        
        result = self.driver.execute_script(js_code)
        
        if result.get('success'):
            print(f"[CursorExtractor] ✓ CodeMirror cursor teleported to ({result['line']}, {result['column']})")
            return True
        else:
            print(f"[CursorExtractor] ✗ CodeMirror teleport failed: {result.get('error', 'Unknown error')}")
            return False
    
    def _set_position_ace(self, line: int, column: int) -> bool:
        """
        Set cursor position in Ace Editor.
        
        Uses Ace's gotoLine() and navigateTo() APIs for instant teleport.
        Note: Ace uses 0-indexed rows internally.
        """
        js_code = f"""
        // Get Ace editor instance
        let editor = ace.edit(document.querySelector('.ace_editor'));
        
        if (!editor) {{
            return {{success: false, error: 'No Ace editor found'}};
        }}
        
        // Ace uses 0-indexed rows, so subtract 1
        let targetRow = {line} - 1;
        let targetColumn = {column} - 1;  // Also 0-indexed
        
        // Navigate to position (this also scrolls into view)
        editor.gotoLine({line}, targetColumn, true);  // true = animate scroll
        
        // Alternative: more precise positioning
        // editor.navigateTo(targetRow, targetColumn);
        
        // Focus the editor
        editor.focus();
        
        // Verify position
        let newPos = editor.getCursorPosition();
        
        return {{
            success: true,
            line: newPos.row + 1,  // Convert back to 1-indexed
            column: newPos.column + 1
        }};
        """
        
        result = self.driver.execute_script(js_code)
        
        if result.get('success'):
            print(f"[CursorExtractor] ✓ Ace cursor teleported to ({result['line']}, {result['column']})")
            return True
        else:
            print(f"[CursorExtractor] ✗ Ace teleport failed: {result.get('error', 'Unknown error')}")
            return False


# ============================================================
# Utility Functions
# ============================================================

def create_selenium_driver(attach_to_existing: bool = False, debug_port: int = 9222):
    """
    Create a Selenium WebDriver for browser automation.
    
    Args:
        attach_to_existing: If True, attach to existing Chrome with debugging enabled
        debug_port: Port for Chrome remote debugging
        
    Returns:
        WebDriver instance
    """
    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.service import Service
        from webdriver_manager.chrome import ChromeDriverManager
    except ImportError:
        print("⚠ Selenium not installed. Run: pip install selenium webdriver-manager")
        return None
    
    options = webdriver.ChromeOptions()
    
    if attach_to_existing:
        # Attach to existing Chrome instance
        options.add_experimental_option("debuggerAddress", f"127.0.0.1:{debug_port}")
        print(f"[CursorExtractor] Attaching to existing Chrome on port {debug_port}")
        driver = webdriver.Chrome(options=options)
    else:
        # Start new Chrome instance
        service = Service(ChromeDriverManager().install())
        driver = webdriver.Chrome(service=service, options=options)
        print("[CursorExtractor] Started new Chrome instance")
    
    return driver


def test_cursor_extraction(url: str = "https://leetcode.com/problems/graph-valid-tree/"):
    """
    Test cursor extraction on a given URL.
    
    Args:
        url: URL of the coding platform to test
    """
    import time
    
    print("\n" + "="*60)
    print("🧪 Testing Cursor Extraction")
    print("="*60)
    
    # Create driver
    driver = create_selenium_driver()
    if not driver:
        return
    
    try:
        # Navigate to URL
        print(f"\n📍 Navigating to: {url}")
        driver.get(url)
        
        # Wait for page load
        print("⏳ Waiting for editor to load...")
        time.sleep(5)
        
        # Extract cursor
        extractor = WebIDECursorExtractor(driver)
        cursor_data = extractor.get_cursor_position()
        
        if cursor_data:
            print("\n✅ Cursor extraction successful!")
            print("="*60)
            print(f"📍 Line: {cursor_data['line']}")
            print(f"📍 Column: {cursor_data['column']}")
            print(f"📍 Editor Type: {cursor_data['editorType']}")
            print(f"📍 Line Content: '{cursor_data['lineContent']}'")
            print(f"📍 Total Lines: {cursor_data['totalLines']}")
            print(f"\n📄 Code Preview (first 300 chars):")
            print(cursor_data['fullCode'][:300])
            print("="*60)
        else:
            print("\n❌ Cursor extraction failed")
    
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
    
    finally:
        # Cleanup
        input("\n⏸ Press Enter to close browser...")
        driver.quit()


if __name__ == "__main__":
    """Test the cursor extractor directly."""
    test_cursor_extraction()
