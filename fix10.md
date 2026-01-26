# LLM Code Injection System - 5 Phase Implementation

## 📋 **Context & Goals**

We're building a system that injects LLM-generated code into IDEs via keyboard simulation. Current issue: the LLM can't reliably detect cursor position from screenshots, causing it to:
- Define helper functions in wrong locations (inside methods instead of at class level)
- Use incorrect navigation commands ([NAV:DOWN] counts)
- Repeat existing code or skip necessary code

**Solution:** Extract cursor position + code structure programmatically, then feed it to the LLM as pre-computed analysis.

**Critical Requirements:**
- Preserve existing indentation exactly
- Preserve existing bracket structure
- Never break auto-formatting in smart IDEs (LeetCode, GFG, VS Code)
- Keep the cursor detection analysis visible in prompts for debugging

---

## 🔧 **PHASE 1: Cursor Extraction (Clipboard Method)**

### **Goal:**
Get exact cursor line number without relying on screenshot analysis.
when i run main.py that analysis part was there right let the cursor position and all in that come from this new method not the red box one- but don't delete the red box code yet
For web-based IDEs, you need to **inject JavaScript directly into the browser** to extract cursor position.

### **New Approach:**

```python
from selenium import webdriver
from selenium.webdriver.common.by import By
import json

class WebIDECursorExtractor:
    """
    Extracts cursor position from web-based IDEs using JavaScript injection
    Works for: LeetCode, GeeksforGeeks, CodeChef, HackerRank, etc.
    """
    
    def __init__(self, driver: webdriver.Chrome):
        """
        Requires an active Selenium WebDriver session
        """
        self.driver = driver
    
    def get_cursor_position(self) -> dict:
        """
        Injects JS into the page to read Monaco/CodeMirror editor cursor
        """
        # Detect which editor framework is being used
        editor_type = self._detect_editor_type()
        
        if editor_type == 'monaco':
            return self._extract_from_monaco()
        elif editor_type == 'codemirror':
            return self._extract_from_codemirror()
        elif editor_type == 'ace':
            return self._extract_from_ace()
        else:
            raise Exception(f"Unsupported editor type: {editor_type}")
    
    def _detect_editor_type(self) -> str:
        """
        Detect which code editor is used on the page
        """
        js_detection = """
        if (window.monaco) return 'monaco';
        if (document.querySelector('.CodeMirror')) return 'codemirror';
        if (window.ace) return 'ace';
        return 'unknown';
        """
        return self.driver.execute_script(js_detection)
    
    def _extract_from_monaco(self) -> dict:
        """
        Monaco Editor (used by LeetCode, VS Code web)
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
            visibleRange: visibleRanges[0] || null
        };
        """
        
        result = self.driver.execute_script(js_code)
        
        if 'error' in result:
            raise Exception(result['error'])
        
        return result
    
    def _extract_from_codemirror(self) -> dict:
        """
        CodeMirror (used by GeeksforGeeks, HackerRank)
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
            fullCode: fullCode
        };
        """
        
        result = self.driver.execute_script(js_code)
        
        if 'error' in result:
            raise Exception(result['error'])
        
        return result
    
    def _extract_from_ace(self) -> dict:
        """
        Ace Editor (used by some older platforms)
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
            fullCode: fullCode
        };
        """
        
        result = self.driver.execute_script(js_code)
        
        if 'error' in result:
            raise Exception(result['error'])
        
        return result
```

---

## 🔧 **Integration with Your Existing Code**

Update your `ContextBrain` class:

```python
class ContextBrain:
    def __init__(self, driver: webdriver.Chrome):
        self.driver = driver
        self.cursor_extractor = WebIDECursorExtractor(driver)
        self.structure_parser = CodeStructureParser()
        self.nav_calculator = NavigationCalculator()
        self.prompt_builder = StructuredPromptBuilder()
    
    def extract_context(self):
        """
        Phase 1: Extract cursor using JavaScript injection
        """
        print("[ContextBrain] Extracting cursor position via JavaScript...")
        
        try:
            cursor_data = self.cursor_extractor.get_cursor_position()
            
            print(f"[ContextBrain] ✓ Cursor detected at line {cursor_data['line']}, column {cursor_data['column']}")
            print(f"[ContextBrain] ✓ Line content: '{cursor_data['lineContent']}'")
            
            # Now you have the FULL CODE from the editor
            file_content = cursor_data['fullCode']
            
            # Continue with Phase 2-5 using this data
            structure = self.structure_parser.parse_file(file_content)
            nav_plan = self.nav_calculator.calculate_navigation(
                cursor_data['line'], 
                structure, 
                file_content.split('\n')
            )
            
            return {
                'cursor_info': cursor_data,
                'structure': structure,
                'nav_plan': nav_plan
            }
            
        except Exception as e:
            print(f"[ContextBrain] ✗ Error extracting cursor: {e}")
            # Fallback to old method or raise error
            raise
```

---

## 🚀 **How to Set This Up**

### **Step 1: Install Selenium**

```bash
pip install selenium webdriver-manager
```

### **Step 2: Initialize Browser Driver**

```python
from selenium import webdriver
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.service import Service

# Create a Chrome instance (or attach to existing one)
options = webdriver.ChromeOptions()

# If you want to attach to an existing browser session:
options.add_experimental_option("debuggerAddress", "127.0.0.1:9222")

# Or start a new browser:
service = Service(ChromeDriverManager().install())
driver = webdriver.Chrome(service=service, options=options)

# Navigate to LeetCode/GFG
driver.get("https://leetcode.com/problems/...")

# Wait for editor to load
import time
time.sleep(2)
```

### **Step 3: Extract Cursor**

```python
# Initialize the extractor
context_brain = ContextBrain(driver)

# Extract cursor and context
context = context_brain.extract_context()

print("Cursor at:", context['cursor_info'])
print("Navigation plan:", context['nav_plan'])
```

---

## 🎯 **Alternative: Attach to Existing Browser**

If you're already browsing LeetCode manually:

### **Step 1: Start Chrome with Remote Debugging**

```bash
# Windows
chrome.exe --remote-debugging-port=9222 --user-data-dir="C:\selenium\ChromeProfile"

# Mac
/Applications/Google\ Chrome.app/Contents/MacOS/Google\ Chrome --remote-debugging-port=9222 --user-data-dir="/tmp/chrome_dev"

# Linux
google-chrome --remote-debugging-port=9222 --user-data-dir="/tmp/chrome_dev"
```

### **Step 2: Connect from Python**

```python
from selenium import webdriver

options = webdriver.ChromeOptions()
options.add_experimental_option("debuggerAddress", "127.0.0.1:9222")

driver = webdriver.Chrome(options=options)

# Now you can control your existing browser!
extractor = WebIDECursorExtractor(driver)
cursor_info = extractor.get_cursor_position()
```

---

## 🧪 **Quick Test Script**

```python
# test_cursor_extraction.py

from selenium import webdriver
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.chrome.service import Service
import time

# Setup
options = webdriver.ChromeOptions()
service = Service(ChromeDriverManager().install())
driver = webdriver.Chrome(service=service, options=options)

# Navigate to LeetCode problem (replace with your URL)
driver.get("https://leetcode.com/problems/graph-valid-tree/")

# Wait for page load
time.sleep(3)

# Extract cursor
extractor = WebIDECursorExtractor(driver)

try:
    cursor_data = extractor.get_cursor_position()
    
    print("✓ Cursor extraction successful!")
    print(f"  Line: {cursor_data['line']}")
    print(f"  Column: {cursor_data['column']}")
    print(f"  Line content: '{cursor_data['lineContent']}'")
    print(f"  Total lines: {cursor_data['totalLines']}")
    print(f"  Code preview: {cursor_data['fullCode'][:200]}...")
    
except Exception as e:
    print(f"✗ Error: {e}")

# Cleanup
driver.quit()
```

---

### **Phase 1: JavaScript Cursor Extraction** ✅
- [ ] Install Selenium
- [ ] Setup Chrome driver (new session or attach to existing)
- [ ] Implement `WebIDECursorExtractor` class
- [ ] Test on LeetCode (Monaco editor)
- [ ] Test on GeeksforGeeks (CodeMirror)
- [ ] Verify `fullCode` extraction works
- [ ] Handle editor not found errors


## 🔧 **PHASE 2: Code Structure Parser**

### **Goal:**
Analyze the code file to determine scope boundaries without breaking existing indentation.

### **Technical Implementation:**

```python
import re
from dataclasses import dataclass
from typing import List, Optional

@dataclass
class Scope:
    type: str  # 'class', 'method', 'block'
    name: str
    start_line: int
    end_line: Optional[int]
    indent_level: int
    
class CodeStructureParser:
    """
    Lightweight parser for C++/Java code structure
    Preserves original formatting, only reads structure
    """
    
    def __init__(self):
        self.scopes: List[Scope] = []
    
    def parse_file(self, file_content: str) -> dict:
        """
        Returns structure info without modifying content
        """
        lines = file_content.split('\n')
        scope_stack = []
        brace_stack = []
        
        structure = {
            'total_lines': len(lines),
            'class_boundaries': [],
            'method_boundaries': [],
            'indent_style': self._detect_indent_style(lines),
        }
        
        for i, line in enumerate(lines, start=1):
            stripped = line.strip()
            indent = len(line) - len(line.lstrip())
            
            # Detect class definition
            class_match = re.match(r'^class\s+(\w+)\s*\{?', stripped)
            if class_match:
                scope = Scope(
                    type='class',
                    name=class_match.group(1),
                    start_line=i,
                    end_line=None,
                    indent_level=indent
                )
                scope_stack.append(scope)
                structure['class_boundaries'].append({
                    'name': class_match.group(1),
                    'start': i,
                    'indent': indent
                })
            
            # Detect method definition (handles visibility modifiers)
            method_match = re.match(
                r'^(?:public:|private:|protected:)?\s*(\w+)\s+(\w+)\s*\([^)]*\)\s*\{?',
                stripped
            )
            if method_match and scope_stack:
                scope = Scope(
                    type='method',
                    name=method_match.group(2),
                    start_line=i,
                    end_line=None,
                    indent_level=indent
                )
                scope_stack.append(scope)
                structure['method_boundaries'].append({
                    'name': method_match.group(2),
                    'start': i,
                    'indent': indent
                })
            
            # Track braces for scope closing
            opens = stripped.count('{')
            closes = stripped.count('}')
            
            for _ in range(opens):
                brace_stack.append(i)
            
            for _ in range(closes):
                if brace_stack:
                    open_line = brace_stack.pop()
                    # Match closing brace to scope
                    if scope_stack and scope_stack[-1].end_line is None:
                        scope_stack[-1].end_line = i
                        
                        # Update boundaries
                        if scope_stack[-1].type == 'class':
                            for cls in structure['class_boundaries']:
                                if cls['start'] == scope_stack[-1].start_line:
                                    cls['end'] = i
                        elif scope_stack[-1].type == 'method':
                            for method in structure['method_boundaries']:
                                if method['start'] == scope_stack[-1].start_line:
                                    method['end'] = i
                        
                        scope_stack.pop()
        
        structure['scope_stack'] = scope_stack
        return structure
    
    def _detect_indent_style(self, lines: List[str]) -> dict:
        """
        Detect if file uses tabs or spaces, and how many
        CRITICAL: Never modify this - only observe
        """
        indent_samples = []
        
        for line in lines:
            if line and line[0] in [' ', '\t']:
                stripped = line.lstrip()
                indent_size = len(line) - len(stripped)
                indent_char = '\t' if line[0] == '\t' else ' '
                indent_samples.append({
                    'char': indent_char,
                    'size': indent_size
                })
        
        if not indent_samples:
            return {'char': ' ', 'size': 4}  # default
        
        # Most common indent
        from collections import Counter
        char_counts = Counter(s['char'] for s in indent_samples)
        indent_char = char_counts.most_common(1)[0][0]
        
        # Most common size for that char
        sizes = [s['size'] for s in indent_samples if s['char'] == indent_char]
        indent_size = Counter(sizes).most_common(1)[0][0] if sizes else 4
        
        return {
            'char': indent_char,
            'size': indent_size,
            'note': 'NEVER modify - for LLM reference only'
        }
```

### **Deliverables:**
- [ ] Implement `CodeStructureParser` class
- [ ] Test on files with nested classes/methods
- [ ] Verify indent detection (tabs vs spaces)
- [ ] Handle edge cases: empty methods, inline braces

### **Validation Test:**
```python
# Test script
parser = CodeStructureParser()
structure = parser.parse_file(open('Solution.cpp').read())
print("Classes found:", structure['class_boundaries'])
print("Methods found:", structure['method_boundaries'])
print("Indent style:", structure['indent_style'])
# Manually verify against actual file structure
```

---

# PHASE 3: Navigation Calculator (FIXED VERSION)

## 🔧 **Goal:**
Determine exact navigation needed based on cursor position and code structure.

**CRITICAL FIX:** Target line is AFTER the closing brace (method_end + 1), not AT the closing brace.

---

## 📝 **Technical Implementation:**

```python
class NavigationCalculator:
    """
    Calculates navigation commands needed to reach helper function insertion point
    
    KEY FIX: Helper functions are inserted AFTER the method closing brace,
    not AT the closing brace line itself.
    """
    
    def calculate_navigation(
        self,
        cursor_line: int,
        structure: dict,
        file_lines: List[str]
    ) -> dict:
        """
        Returns navigation plan with safety checks
        
        Args:
            cursor_line: Current cursor position (1-indexed)
            structure: Output from CodeStructureParser
            file_lines: List of code lines
            
        Returns:
            dict with navigation plan and safety checks
        """
        # Find what scope cursor is in
        current_scope = self._find_current_scope(cursor_line, structure)
        
        # Determine target insertion point
        target_line = self._calculate_target_line(cursor_line, current_scope, structure)
        
        # Calculate navigation
        nav_plan = {
            'current_line': cursor_line,
            'current_scope': current_scope,
            'target_line': target_line,
            'navigation_needed': 0,
            'navigation_commands': [],
            'action': '',
            'safety_checks': []
        }
        
        if current_scope['type'] == 'inside_method':
            # Need to exit method to reach class level
            method_end = current_scope['method_end_line']
            
            # FIX: We need to go PAST the closing brace, not just TO it
            # Steps = distance to closing brace + 1 more to get past it
            steps_to_brace = method_end - cursor_line
            steps_past_brace = 1  # One more [NAV:DOWN] to get to insertion point
            
            total_steps = steps_to_brace + steps_past_brace
            
            nav_plan['navigation_needed'] = total_steps
            nav_plan['navigation_commands'] = ['[NAV:DOWN]'] * total_steps
            nav_plan['action'] = 'exit_method_then_define_helper'
            
            # Safety check: ensure we don't go past class end
            class_end = current_scope['class_end_line']
            
            # If method closing brace is right before class closing brace
            if method_end + 1 >= class_end:
                nav_plan['safety_checks'].append({
                    'warning': 'Method ends at class boundary',
                    'risk': 'Helper might be defined outside class',
                    'mitigation': 'Cannot insert helper - no space between method end and class end',
                    'recommended_action': 'Insert helper BEFORE current method instead'
                })
                # In this case, don't navigate - flag as error
                nav_plan['navigation_needed'] = 0
                nav_plan['navigation_commands'] = []
                nav_plan['action'] = 'error_no_space_for_helper'
        
        elif current_scope['type'] == 'class_level':
            # Already at class level - no navigation needed
            nav_plan['navigation_needed'] = 0
            nav_plan['navigation_commands'] = []
            nav_plan['action'] = 'define_helper_immediately'
            
            # Safety check: ensure we're not at class closing line
            if self._is_at_class_closing(cursor_line, file_lines, structure):
                nav_plan['safety_checks'].append({
                    'warning': 'Cursor at class closing brace',
                    'risk': 'Helper will be outside class',
                    'mitigation': 'Move up 1 line before defining'
                })
                nav_plan['navigation_commands'] = ['[NAV:UP]']
                nav_plan['navigation_needed'] = -1  # Indicates upward movement
        
        elif current_scope['type'] == 'global':
            # Outside any class - define as free function
            nav_plan['action'] = 'define_free_function'
            nav_plan['navigation_needed'] = 0
            nav_plan['navigation_commands'] = []
        
        return nav_plan
    
    def _find_current_scope(self, cursor_line: int, structure: dict) -> dict:
        """
        Determines if cursor is inside method, at class level, or global
        
        Returns:
            dict with scope type and boundaries
        """
        # Check if inside a method
        for method in structure['method_boundaries']:
            if method['start'] <= cursor_line <= method.get('end', float('inf')):
                # Find parent class
                parent_class = None
                for cls in structure['class_boundaries']:
                    if cls['start'] < method['start'] <= cls.get('end', float('inf')):
                        parent_class = cls
                        break
                
                return {
                    'type': 'inside_method',
                    'method_name': method['name'],
                    'method_start_line': method['start'],
                    'method_end_line': method.get('end'),
                    'class_name': parent_class['name'] if parent_class else None,
                    'class_end_line': parent_class.get('end') if parent_class else None
                }
        
        # Check if at class level (between methods)
        for cls in structure['class_boundaries']:
            if cls['start'] < cursor_line < cls.get('end', float('inf')):
                return {
                    'type': 'class_level',
                    'class_name': cls['name'],
                    'class_start_line': cls['start'],
                    'class_end_line': cls.get('end')
                }
        
        # Outside all classes
        return {
            'type': 'global',
            'class_name': None
        }
    
    def _calculate_target_line(self, cursor_line: int, scope: dict, structure: dict) -> int:
        """
        Where should helper function be inserted?
        
        CRITICAL FIX: For methods, target is AFTER the closing brace, not AT it.
        
        Example:
            Line 5: cursor here
            Line 6: }  <-- method closing brace
            Line 7:    <-- TARGET (this is where helper goes)
            Line 8: };  <-- class closing brace
            
        Returns:
            Target line number (1-indexed)
        """
        if scope['type'] == 'inside_method':
            # FIX: Target is the line AFTER method closing brace
            # NOT the line with the closing brace itself
            return scope['method_end_line'] + 1
            
        elif scope['type'] == 'class_level':
            # Target is current line (already correct position)
            return cursor_line
            
        else:
            # Global scope
            return cursor_line
    
    def _is_at_class_closing(self, cursor_line: int, lines: List[str], structure: dict) -> bool:
        """
        Check if cursor is on a line containing '};' (class closing)
        
        Args:
            cursor_line: Current cursor position (1-indexed)
            lines: List of code lines
            structure: Parsed code structure
            
        Returns:
            True if cursor is at class closing brace
        """
        if cursor_line > len(lines) or cursor_line < 1:
            return False
            
        line = lines[cursor_line - 1].strip()
        
        # Check if this line is just a closing brace
        if line not in ['}', '};']:
            return False
        
        # Verify this brace belongs to a class (not a method)
        for cls in structure.get('class_boundaries', []):
            if cls.get('end') == cursor_line:
                return True
        
        return False
```

---

## 📋 **Deliverables:**

- [ ] Implement `NavigationCalculator` class with the fixed `_calculate_target_line` method
- [ ] Add safety checks for class boundary violations
- [ ] Test with cursor at: inside method, at class level, at class closing
- [ ] Verify navigation commands reach the correct insertion point (AFTER closing brace)

---

## 🧪 **Validation Test:**

```python
# Test script to verify the fix
from typing import List

# Mock data for testing
structure = {
    'class_boundaries': [
        {'name': 'Solution', 'start': 1, 'end': 7}
    ],
    'method_boundaries': [
        {'name': 'isBipartite', 'start': 3, 'end': 6}
    ],
    'indent_style': {'char': ' ', 'size': 4}
}

file_lines = [
    'class Solution {',
    '  public:',
    '    bool isBipartite(int V, vector<vector<int>> &edges) {',
    '        // Code here',
    '        |',  # Cursor at line 5
    '    }',      # Line 6: method closing
    '};'          # Line 7: class closing
]

# Test Case 1: Cursor inside method at line 5
calculator = NavigationCalculator()
nav_plan = calculator.calculate_navigation(5, structure, file_lines)

print("=" * 60)
print("TEST CASE: Cursor at line 5 (inside method)")
print("=" * 60)
print(f"Current line: {nav_plan['current_line']}")
print(f"Current scope: {nav_plan['current_scope']['type']}")
print(f"Method end line: {nav_plan['current_scope']['method_end_line']}")
print(f"Target line: {nav_plan['target_line']}")
print(f"Navigation needed: {nav_plan['navigation_needed']}")
print(f"Navigation commands: {nav_plan['navigation_commands']}")
print(f"Action: {nav_plan['action']}")
print(f"Safety checks: {nav_plan['safety_checks']}")

# EXPECTED OUTPUT:
# Current line: 5
# Current scope: inside_method
# Method end line: 6
# Target line: 7  <-- FIX: Should be 7 (not 6)
# Navigation needed: 2  <-- FIX: Should be 2 (not 1)
# Navigation commands: ['[NAV:DOWN]', '[NAV:DOWN]']
# Action: exit_method_then_define_helper

print("\n" + "=" * 60)
print("VALIDATION:")
print("=" * 60)
assert nav_plan['target_line'] == 7, "❌ Target line should be 7 (after method closing brace)"
assert nav_plan['navigation_needed'] == 2, "❌ Should need 2 navigation steps (to brace + past brace)"
assert len(nav_plan['navigation_commands']) == 2, "❌ Should have 2 [NAV:DOWN] commands"
print("✅ All validations passed!")

# Test Case 2: Cursor at class level (line 7 - empty line between method and class end)
nav_plan2 = calculator.calculate_navigation(7, structure, file_lines)
print("\n" + "=" * 60)
print("TEST CASE: Cursor at line 7 (class level)")
print("=" * 60)
print(f"Current scope: {nav_plan2['current_scope']['type']}")
print(f"Navigation needed: {nav_plan2['navigation_needed']}")
print(f"Action: {nav_plan2['action']}")

# EXPECTED: Already at class level, no navigation needed
assert nav_plan2['current_scope']['type'] == 'class_level', "❌ Should be at class level"
assert nav_plan2['navigation_needed'] == 0, "❌ Should need 0 navigation"
assert nav_plan2['action'] == 'define_helper_immediately', "❌ Should define helper immediately"
print("✅ Class level test passed!")
```

---

## 🎯 **Key Changes from Buggy Version:**

### **Before (Buggy):**
```python
# WRONG: Targets the closing brace line itself
if current_scope['type'] == 'inside_method':
    method_end = current_scope['method_end_line']
    steps_needed = method_end - cursor_line  # 6 - 5 = 1
    nav_plan['navigation_needed'] = steps_needed  # Wrong: only 1 step
    nav_plan['target_line'] = method_end  # Wrong: targets line 6 (the } line)
```

**Result:** Helper gets inserted ON line 6 where `}` is, causing chaos.

---

### **After (Fixed):**
```python
# CORRECT: Targets the line AFTER the closing brace
if current_scope['type'] == 'inside_method':
    method_end = current_scope['method_end_line']
    steps_to_brace = method_end - cursor_line  # 6 - 5 = 1
    steps_past_brace = 1  # One more to get PAST the }
    
    total_steps = steps_to_brace + steps_past_brace  # 1 + 1 = 2
    nav_plan['navigation_needed'] = total_steps  # Correct: 2 steps
    nav_plan['target_line'] = method_end + 1  # Correct: targets line 7 (after })
```

**Result:** Helper gets inserted on line 7, between `}` and `};` ✅

---

## 🚨 **Important Notes:**

1. **Line numbering is 1-indexed** (line 1 is first line, not line 0)
2. **Navigation steps must include the final step** to reach insertion point
3. **Target line is where code will START typing**, not where cursor currently is
4. **Safety check for class boundary** prevents helpers being defined outside class

---

## ✅ **Success Criteria:**

After implementing this fix:
- Cursor at line 5 inside method → navigation = 2, target = 7
- Cursor at line 7 at class level → navigation = 0, target = 7
- No helper functions defined on the same line as closing braces
- Analysis output shows correct target line (after method end, before class end)

---

## 🔄 **Next Steps After This Fix:**

1. Run the validation test above
2. Verify output matches expected values
3. Test with the actual LeetCode screenshot (cursor at line 5)
4. Confirm analysis now shows: "Navigation needed: 2, Target line: 7"
5. Then proceed to Phase 4 (Prompt Builder) with confidence

**Once this is working, Phase 4-5 will work perfectly because they'll be using correct numbers.**
## 🔧 **PHASE 4: Structured Prompt Builder**

### **Goal:**
Build LLM prompt with pre-computed analysis, keeping analysis visible for debugging.

### **Technical Implementation:**

```python
class StructuredPromptBuilder:
    """
    Builds prompts with programmatic analysis embedded
    Analysis is human-readable for debugging
    """
    
    def build_prompt(
        self,
        cursor_info: dict,
        structure: dict,
        nav_plan: dict,
        file_content: str,
        user_instruction: str
    ) -> str:
        """
        Creates prompt with embedded analysis
        """
        prompt = f"""
### 🔍 PROGRAMMATIC CURSOR ANALYSIS (100% ACCURATE - DO NOT OVERRIDE)

**CURSOR POSITION:**
- Line Number: {cursor_info['line_number']}
- Column: {cursor_info['column']}
- Line Content: "{cursor_info['line_content']}"
- Is Empty Line: {cursor_info['line_content'].strip() == ''}

**SCOPE ANALYSIS:**
- Current Scope Type: {nav_plan['current_scope']['type']}
- Scope Details: {self._format_scope_details(nav_plan['current_scope'])}
- Inside Function: {nav_plan['current_scope']['type'] == 'inside_method'}
- Inside Class: {nav_plan['current_scope'].get('class_name') is not None}

**CODE STRUCTURE:**
- Total Lines in File: {structure['total_lines']}
- Indentation Style: {structure['indent_style']['char']} × {structure['indent_style']['size']}
  ⚠️ CRITICAL: You MUST preserve this exact indentation style
- Classes Found: {[c['name'] for c in structure['class_boundaries']]}
- Methods Found: {[m['name'] for m in structure['method_boundaries']]}

**NAVIGATION PLAN (PRE-COMPUTED):**
- Navigation Needed: {nav_plan['navigation_needed']} steps
- Commands: {' '.join(nav_plan['navigation_commands']) if nav_plan['navigation_commands'] else 'NONE'}
- Action: {nav_plan['action']}
- Target Line: {nav_plan['target_line']}

**SAFETY CHECKS:**
{self._format_safety_checks(nav_plan['safety_checks'])}

---

### 📸 SCREENSHOT
[Screenshot is attached for CODE CONTENT reference only]
DO NOT analyze cursor position from screenshot - use the data above.

---

### 📋 USER INSTRUCTION
{user_instruction}

---

### ⚡ EXECUTION RULES

1. **CURSOR POSITION**: Use line {cursor_info['line_number']} as provided above
2. **NAVIGATION**: Execute exactly {nav_plan['navigation_needed']} × [NAV:DOWN] commands
3. **INDENTATION**: Preserve {structure['indent_style']['char']} × {structure['indent_style']['size']}
4. **BRACKETS**: Never add/remove {{ or }} - IDE handles auto-closing
5. **ACTION**: {self._get_action_instruction(nav_plan['action'])}

### 🚨 CRITICAL REMINDERS

- DO NOT count braces yourself - navigation is pre-calculated
- DO NOT analyze the screenshot for cursor position
- DO NOT modify indentation style
- DO NOT add brackets if IDE auto-closes them
- DO follow the navigation plan exactly as specified

---

### 📤 OUTPUT FORMAT

First, acknowledge the analysis:
```
[ANALYSIS_CONFIRMED]
Cursor at line: {cursor_info['line_number']}
Scope: {nav_plan['current_scope']['type']}
Navigation: {nav_plan['navigation_needed']} steps
Action: {nav_plan['action']}
[/ANALYSIS_CONFIRMED]
```

Then output the code with navigation commands.
"""
        return prompt
    
    def _format_scope_details(self, scope: dict) -> str:
        """Format scope info for readability"""
        if scope['type'] == 'inside_method':
            return f"Inside method '{scope['method_name']}' (lines {scope['method_start_line']}-{scope['method_end_line']}) of class '{scope['class_name']}'"
        elif scope['type'] == 'class_level':
            return f"At class level of '{scope['class_name']}' (lines {scope['class_start_line']}-{scope['class_end_line']})"
        else:
            return "Global scope (outside all classes)"
    
    def _format_safety_checks(self, checks: List[dict]) -> str:
        """Format safety warnings"""
        if not checks:
            return "✅ No safety concerns detected"
        
        output = ""
        for i, check in enumerate(checks, 1):
            output += f"""
⚠️ Safety Check #{i}:
   Warning: {check['warning']}
   Risk: {check['risk']}
   Mitigation: {check['mitigation']}
"""
        return output
    
    def _get_action_instruction(self, action: str) -> str:
        """Convert action code to instruction"""
        instructions = {
            'exit_method_then_define_helper': 
                'Complete current line, execute navigation commands, then define helper function',
            'define_helper_immediately': 
                'Define helper function immediately at current position (no navigation needed)',
            'define_free_function': 
                'Define as standalone function (not inside any class)'
        }
        return instructions.get(action, action)
```

### **Deliverables:**
- [ ] Implement `StructuredPromptBuilder` class
- [ ] Ensure analysis section is clearly formatted for human reading
- [ ] Test prompt readability with various scenarios
- [ ] Verify all safety warnings are included

### **Validation Test:**
```python
# Test script
builder = StructuredPromptBuilder()
prompt = builder.build_prompt(cursor_info, structure, nav_plan, file_content, "Implement DFS helper")
print(prompt)
# Manually verify analysis is clear and complete
```

---

## 🔧 **PHASE 5: LLM System Prompt Update**

### **Goal:**
Update the LLM's system prompt to respect programmatic analysis and preserve formatting.

### **Technical Implementation:**

```python
UPDATED_SYSTEM_PROMPT = """
You are a code injection assistant. Output ONLY raw code with navigation commands.

### 🎯 INPUT FORMAT
You will receive:
1. PROGRAMMATIC CURSOR ANALYSIS - 100% accurate cursor position and scope info
2. NAVIGATION PLAN - Pre-computed navigation commands
3. INDENTATION RULES - Exact style to preserve
4. Screenshot - For code context only (DO NOT analyze cursor from it)

### ✅ EXECUTION PROTOCOL

**STEP 1: ACKNOWLEDGE ANALYSIS**
Output:
```
[ANALYSIS_CONFIRMED]
Cursor at line: <number>
Scope: <type>
Navigation: <steps> steps
Action: <action>
[/ANALYSIS_CONFIRMED]
```

**STEP 2: FOLLOW NAVIGATION PLAN EXACTLY**
- If navigation_needed = 0: Start typing immediately
- If navigation_needed > 0: Output exactly that many [NAV:DOWN] commands first
- DO NOT count braces yourself - trust the pre-computed plan

**STEP 3: PRESERVE FORMATTING**
- Use the EXACT indentation style provided (tabs or spaces, exact count)
- DO NOT add opening { if cursor is already past it
- DO NOT add closing } if IDE auto-closes
- Match the indentation of surrounding code exactly

**STEP 4: DEFINE HELPERS AT CORRECT SCOPE**
- If action = 'define_helper_immediately': Type helper directly (already at class level)
- If action = 'exit_method_then_define_helper': First navigate, THEN define helper
- NEVER define helper inside another function

### 🚫 FORBIDDEN ACTIONS

❌ Analyzing cursor position from screenshot
❌ Counting braces to calculate navigation
❌ Changing indentation style (tabs ↔ spaces)
❌ Adding brackets that IDE will auto-insert
❌ Defining functions inside other functions
❌ Ignoring the pre-computed navigation plan

### ✅ ALLOWED ACTIONS

✓ Using the programmatic analysis as-is
✓ Following the navigation plan exactly
✓ Preserving indentation character-for-character
✓ Trusting the scope analysis provided
✓ Asking for clarification if analysis conflicts with screenshot

### 📤 OUTPUT FORMAT

```
[ANALYSIS_CONFIRMED]
Cursor at line: X
Scope: Y
Navigation: Z steps
Action: W
[/ANALYSIS_CONFIRMED]

[CONFIG:SMART_IDE]
<navigation commands if needed>
<code to inject>
```

### 🔍 DEBUGGING

If output doesn't work:
1. Check if you followed navigation plan exactly
2. Check if you preserved indentation exactly
3. Check if you acknowledged the analysis
4. Check if you added brackets that IDE already added

The programmatic analysis is ALWAYS correct. If something seems wrong, the issue is in execution, not analysis.
"""
```

### **Integration Code:**

```python
class SmartCodeInjector:
    """
    Main orchestrator that ties all phases together
    """
    
    def __init__(self):
        self.cursor_extractor = CursorExtractor()
        self.structure_parser = CodeStructureParser()
        self.nav_calculator = NavigationCalculator()
        self.prompt_builder = StructuredPromptBuilder()
    
    def inject_code(self, file_path: str, user_instruction: str, screenshot_path: str):
        """
        Complete injection pipeline
        """
        # Phase 1: Extract cursor
        print("Phase 1: Extracting cursor position...")
        file_content = open(file_path).read()
        cursor_info = self.cursor_extractor.get_cursor_line(file_content)
        print(f"✓ Cursor detected at line {cursor_info['line_number']}")
        
        # Phase 2: Parse structure
        print("Phase 2: Parsing code structure...")
        structure = self.structure_parser.parse_file(file_content)
        print(f"✓ Found {len(structure['class_boundaries'])} classes, {len(structure['method_boundaries'])} methods")
        
        # Phase 3: Calculate navigation
        print("Phase 3: Calculating navigation...")
        file_lines = file_content.split('\n')
        nav_plan = self.nav_calculator.calculate_navigation(cursor_info['line_number'], structure, file_lines)
        print(f"✓ Navigation plan: {nav_plan['navigation_needed']} steps, action: {nav_plan['action']}")
        
        if nav_plan['safety_checks']:
            print(f"⚠️ Safety warnings: {len(nav_plan['safety_checks'])}")
            for check in nav_plan['safety_checks']:
                print(f"  - {check['warning']}")
        
        # Phase 4: Build prompt
        print("Phase 4: Building structured prompt...")
        prompt = self.prompt_builder.build_prompt(
            cursor_info, structure, nav_plan, file_content, user_instruction
        )
        
        # Phase 5: Send to LLM
        print("Phase 5: Sending to LLM...")
        llm_response = self.call_llm(prompt, screenshot_path)
        
        # Validate LLM acknowledged the analysis
        if '[ANALYSIS_CONFIRMED]' not in llm_response:
            print("⚠️ Warning: LLM did not acknowledge analysis")
        
        # Inject keystrokes
        print("Injecting code...")
        self.inject_keystrokes(llm_response)
        
        print("✓ Injection complete")
        
        return {
            'cursor_info': cursor_info,
            'structure': structure,
            'nav_plan': nav_plan,
            'prompt': prompt,
            'llm_response': llm_response
        }
    
    def call_llm(self, prompt: str, screenshot_path: str) -> str:
        """
        Call your Azure OpenAI API with updated system prompt
        """
        # Your existing API call code, but use UPDATED_SYSTEM_PROMPT
        pass
    
    def inject_keystrokes(self, llm_response: str):
        """
        Your existing keystroke injection code
        """
        pass
```

### **Deliverables:**
- [ ] Update system prompt with new rules
- [ ] Implement `SmartCodeInjector` orchestrator
- [ ] Add logging/debugging output for each phase
- [ ] Test end-to-end with 5+ scenarios

### **Validation Test:**
```python
# Test script
injector = SmartCodeInjector()
result = injector.inject_code(
    'Solution.cpp',
    'Implement BFS helper function',
    'screenshot.png'
)

# Verify each phase output
print("Cursor:", result['cursor_info'])
print("Structure:", result['structure'])
print("Navigation:", result['nav_plan'])
print("LLM acknowledged:", '[ANALYSIS_CONFIRMED]' in result['llm_response'])
```

---

## 📋 **IMPLEMENTATION CHECKLIST**

### Phase 1: Cursor Extraction
- [ ] Implement clipboard method
- [ ] Test on empty lines
- [ ] Test on lines with code
- [ ] Verify clipboard restoration
- [ ] Handle duplicate line content

### Phase 2: Structure Parser
- [ ] Implement scope detection
- [ ] Detect indentation style (preserve it!)
- [ ] Track class boundaries
- [ ] Track method boundaries
- [ ] Test with nested structures

### Phase 3: Navigation Calculator
- [ ] Implement scope finder
- [ ] Calculate navigation steps
- [ ] Add safety checks
- [ ] Test inside method scenario
- [ ] Test at class level scenario

### Phase 4: Prompt Builder
- [ ] Format analysis clearly
- [ ] Include all safety warnings
- [ ] Make debugging info visible
- [ ] Test prompt readability
- [ ] Verify all data is included

### Phase 5: System Prompt Update
- [ ] Update system prompt
- [ ] Integrate all phases
- [ ] Add acknowledgment validation
- [ ] Test end-to-end
- [ ] Verify indentation preservation

---

## 🎯 **SUCCESS CRITERIA**

After implementation, the system should:
1. ✅ Correctly detect cursor line 100% of the time
2. ✅ Calculate navigation without LLM guessing
3. ✅ Preserve indentation exactly
4. ✅ Never define helpers inside methods
5. ✅ Show clear debugging info in prompts
6. ✅ Handle edge cases (class boundaries, empty lines)

