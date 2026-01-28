# ============================================================
# PhantomKey - Code Extractor Module
# ============================================================
# Extracts code from web editors with whitespace markers
# for the Error Correction Pipeline
# ============================================================

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.common.exceptions import WebDriverException
import time
from typing import Optional, List
from dataclasses import dataclass


@dataclass
class ExtractionResult:
    """Result of code extraction."""
    success: bool
    marked_code: str           # Code with [SPACE][TAB][NEWLINE] markers
    original_code: str         # Raw code without markers
    method_used: str           # Monaco/CodeMirror/Ace/etc.
    platform: str              # leetcode/gfg/etc.
    error: Optional[str]       # Error message if failed


class CodeExtractor:
    """
    Extracts code from web-based IDEs using Selenium.
    
    Supported Platforms:
    - LeetCode (Monaco)
    - GeeksforGeeks (CodeMirror)
    - HackerRank (CodeMirror)
    - CodePen, JSFiddle, etc.
    
    Key Feature: Adds whitespace markers for precise position tracking
    """
    
    SUPPORTED_PLATFORMS = [
        'leetcode', 'geeksforgeeks', 'codepen', 
        'jsfiddle', 'repl.it', 'codesandbox', 'hackerrank'
    ]
    
    def __init__(self, port: int = 9222):
        """
        Initialize the code extractor.
        
        Args:
            port: Chrome remote debugging port
        """
        self.port = port
        self.driver: Optional[webdriver.Chrome] = None
    
    def connect(self) -> bool:
        """
        Connect to Chrome via remote debugging.
        
        Returns:
            True if connection successful, False otherwise
        """
        try:
            options = Options()
            options.add_experimental_option("debuggerAddress", f"127.0.0.1:{self.port}")
            
            print(f"[CodeExtractor] Connecting to Chrome on port {self.port}...")
            self.driver = webdriver.Chrome(options=options)
            print(f"[CodeExtractor] ✓ Connected successfully")
            return True
            
        except WebDriverException as e:
            print(f"[CodeExtractor] ✗ Connection failed: {e}")
            print(f"[CodeExtractor] Make sure Chrome is running with:")
            print(f"[CodeExtractor]   chrome.exe --remote-debugging-port={self.port}")
            return False
        except Exception as e:
            print(f"[CodeExtractor] ✗ Unexpected error: {e}")
            return False
    
    def find_coding_tab(self) -> Optional[str]:
        """
        Find and switch to coding platform tab.
        
        Searches through all open tabs for supported coding platforms.
        
        Returns:
            Platform name if found, None otherwise
        """
        if not self.driver:
            print("[CodeExtractor] Not connected to browser")
            return None
        
        try:
            original_window = self.driver.current_window_handle
            all_windows = self.driver.window_handles
            
            print(f"[CodeExtractor] Scanning {len(all_windows)} tabs...")
            
            for window in all_windows:
                self.driver.switch_to.window(window)
                current_url = self.driver.current_url.lower()
                
                # Check each supported platform
                for platform in self.SUPPORTED_PLATFORMS:
                    if platform in current_url:
                        print(f"[CodeExtractor] ✓ Found {platform} tab")
                        return platform
            
            # No coding platform found, return to original tab
            self.driver.switch_to.window(original_window)
            print("[CodeExtractor] ✗ No coding platform tab found")
            return None
            
        except Exception as e:
            print(f"[CodeExtractor] Error searching tabs: {e}")
            return None
    
    def extract(self, countdown: int = 3) -> ExtractionResult:
        """
        Main extraction method.
        
        Args:
            countdown: Seconds to wait before extraction (gives user time to switch)
            
        Returns:
            ExtractionResult with marked_code and original_code
        """
        # Step 1: Connect to Chrome
        if not self.driver:
            if not self.connect():
                return ExtractionResult(
                    success=False,
                    marked_code="",
                    original_code="",
                    method_used="",
                    platform="",
                    error="Failed to connect to Chrome"
                )
        
        # Step 2: Find coding platform tab
        platform = self.find_coding_tab()
        if not platform:
            return ExtractionResult(
                success=False,
                marked_code="",
                original_code="",
                method_used="",
                platform="",
                error="No coding platform tab found"
            )
        
        # Step 3: Countdown
        if countdown > 0:
            print(f"[CodeExtractor] Extracting in {countdown} seconds...")
            for i in range(countdown, 0, -1):
                print(f"  {i}...")
                time.sleep(1)
            print("  Extracting now!")
        
        # Step 4: Extract code based on editor type
        code, method = self._extract_code()
        
        if not code:
            return ExtractionResult(
                success=False,
                marked_code="",
                original_code="",
                method_used=method or "unknown",
                platform=platform,
                error="Failed to extract code from editor"
            )
        
        # Step 5: Add whitespace markers
        marked_code = self._add_markers(code)
        
        return ExtractionResult(
            success=True,
            marked_code=marked_code,
            original_code=code,
            method_used=method,
            platform=platform,
            error=None
        )
    
    def _extract_code(self) -> tuple[Optional[str], Optional[str]]:
        """
        Extract code using appropriate method for the editor.
        
        Returns:
            Tuple of (code, method_name) or (None, None) if failed
        """
        # Try Monaco first (most common - LeetCode)
        code = self._extract_monaco()
        if code:
            return code, "Monaco"
        
        # Try CodeMirror (GeeksforGeeks, HackerRank)
        code = self._extract_codemirror()
        if code:
            return code, "CodeMirror"
        
        # Try Ace Editor
        code = self._extract_ace()
        if code:
            return code, "Ace"
        
        return None, None
    
    def _extract_monaco(self) -> Optional[str]:
        """
        Extract from Monaco Editor (LeetCode, VS Code web).
        
        Returns:
            Code string or None if extraction failed
        """
        js_code = """
        try {
            // Method 1: Get first editor instance
            let editor = monaco.editor.getEditors()[0];
            
            if (!editor) {
                // Method 2: Try alternative approach
                editor = document.querySelector('.monaco-editor')?.__editor;
            }
            
            if (!editor) {
                return null;
            }
            
            // Get the code
            let model = editor.getModel();
            return model.getValue();
            
        } catch (e) {
            return null;
        }
        """
        
        try:
            result = self.driver.execute_script(js_code)
            if result:
                print(f"[CodeExtractor] ✓ Extracted {len(result)} chars via Monaco")
            return result
        except Exception as e:
            print(f"[CodeExtractor] Monaco extraction failed: {e}")
            return None
    
    def _extract_codemirror(self) -> Optional[str]:
        """
        Extract from CodeMirror (GFG, HackerRank).
        
        Returns:
            Code string or None if extraction failed
        """
        js_code = """
        try {
            // Find CodeMirror instance
            let cm = document.querySelector('.CodeMirror');
            if (!cm || !cm.CodeMirror) {
                return null;
            }
            
            // Get the code
            return cm.CodeMirror.getValue();
            
        } catch (e) {
            return null;
        }
        """
        
        try:
            result = self.driver.execute_script(js_code)
            if result:
                print(f"[CodeExtractor] ✓ Extracted {len(result)} chars via CodeMirror")
            return result
        except Exception as e:
            print(f"[CodeExtractor] CodeMirror extraction failed: {e}")
            return None
    
    def _extract_ace(self) -> Optional[str]:
        """
        Extract from Ace Editor.
        
        Returns:
            Code string or None if extraction failed
        """
        js_code = """
        try {
            // Find Ace editor
            let editorElement = document.querySelector('.ace_editor');
            if (!editorElement) {
                return null;
            }
            
            // Get editor instance
            let editor = ace.edit(editorElement);
            if (!editor) {
                return null;
            }
            
            // Get the code
            return editor.getValue();
            
        } catch (e) {
            return null;
        }
        """
        
        try:
            result = self.driver.execute_script(js_code)
            if result:
                print(f"[CodeExtractor] ✓ Extracted {len(result)} chars via Ace")
            return result
        except Exception as e:
            print(f"[CodeExtractor] Ace extraction failed: {e}")
            return None
    
    def _add_markers(self, code: str) -> str:
        """
        Add whitespace markers to code.
        
        This is the KEY functionality for the error correction pipeline.
        Converts invisible whitespace into visible markers that preserve
        exact position information.
        
        Conversions:
            ' '  → [SPACE]
            '\t' → [TAB]
            '\n' → [NEWLINE]\n  (marker + visual newline for readability)
        
        Args:
            code: Original code string
            
        Returns:
            Code with whitespace markers
        """
        processed = ""
        
        for char in code:
            if char == '\t':
                processed += "[TAB]"
            elif char == ' ':
                processed += "[SPACE]"
            elif char == '\n':
                # Add marker AND keep visual newline for readability
                processed += "[NEWLINE]\n"
            else:
                # Regular character - keep as-is
                processed += char
        
        return processed
    
    def disconnect(self):
        """Disconnect from Chrome (optional cleanup)."""
        if self.driver:
            # Note: We don't quit() because we're attached to existing Chrome
            self.driver = None
            print("[CodeExtractor] Disconnected")


# ============================================================
# Testing & Demo
# ============================================================

def test_extraction():
    """
    Test the code extractor.
    
    Usage:
        1. Start Chrome with: chrome.exe --remote-debugging-port=9222
        2. Open a coding platform (LeetCode, GFG, etc.)
        3. Run this test
    """
    print("\n" + "="*70)
    print("🧪 PhantomKey Code Extractor Test")
    print("="*70)
    
    extractor = CodeExtractor(port=9222)
    result = extractor.extract(countdown=3)
    
    print("\n" + "="*70)
    print("📊 EXTRACTION RESULT")
    print("="*70)
    
    if result.success:
        print(f"✅ Success: {result.success}")
        print(f"📍 Platform: {result.platform}")
        print(f"🔧 Method: {result.method_used}")
        print(f"📏 Original Length: {len(result.original_code)} chars")
        print(f"📏 Marked Length: {len(result.marked_code)} chars")
        
        print("\n" + "-"*70)
        print("📄 ORIGINAL CODE (first 200 chars):")
        print("-"*70)
        print(result.original_code[:200])
        
        print("\n" + "-"*70)
        print("🏷️  MARKED CODE (first 300 chars):")
        print("-"*70)
        print(result.marked_code[:300])
        
        print("\n" + "-"*70)
        print("📊 MARKER STATISTICS:")
        print("-"*70)
        print(f"  [SPACE]   count: {result.marked_code.count('[SPACE]')}")
        print(f"  [TAB]     count: {result.marked_code.count('[TAB]')}")
        print(f"  [NEWLINE] count: {result.marked_code.count('[NEWLINE]')}")
        
    else:
        print(f"❌ Success: {result.success}")
        print(f"❌ Error: {result.error}")
    
    print("\n" + "="*70)


if __name__ == "__main__":
    """Run test when executed directly."""
    test_extraction()
