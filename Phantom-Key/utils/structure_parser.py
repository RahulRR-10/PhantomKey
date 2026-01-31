# ============================================================
# PhantomKey v6.0 - Code Structure Parser
# ============================================================
# Analyzes code structure to determine scope boundaries
# Preserves indentation and bracket structure exactly
# ============================================================

import sys
import os
import re
from dataclasses import dataclass
from typing import List, Optional
from collections import Counter

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@dataclass
class Scope:
    """Represents a code scope (class, method, block)."""
    type: str  # 'class', 'method', 'block'
    name: str
    start_line: int
    end_line: Optional[int]
    indent_level: int


class CodeStructureParser:
    """
    Lightweight parser for C++/Java code structure.
    Preserves original formatting, only reads structure.
    
    Features:
    - Detects class and method boundaries
    - Tracks scope nesting
    - Identifies indentation style (tabs vs spaces)
    - Never modifies the original code
    """
    
    def __init__(self):
        """Initialize the structure parser."""
        self.scopes: List[Scope] = []
    
    def parse_file(self, file_content: str) -> dict:
        """
        Parse file structure without modifying content.
        
        Args:
            file_content: The complete source code as a string
            
        Returns:
            Dictionary with structure information:
            - total_lines: Number of lines in file
            - class_boundaries: List of class info dicts
            - method_boundaries: List of method info dicts
            - indent_style: Indentation character and size
            - scope_stack: Current unclosed scopes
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
            # Matches: public: int solve(...), bool isCyclic(...), etc.
            # Also handles C++ methods without visibility (just return type and name)
            # Avoid false positives like: vector<int> var(...)
            if not re.match(r'^(if|for|while|switch)\s*\(', stripped):  # Skip control structures
                method_match = re.match(
                    r'^(?:public:|private:|protected:)?\s*(\w+(?:\s*<[^>]+>)?)\s+(\w+)\s*\([^)]*\)\s*(?:\{|$)',
                    stripped
                )
                if method_match:
                    method_name = method_match.group(2)
                    # Filter out variable declarations (they don't start with lowercase after type)
                    # Real methods usually have { or are on their own line
                    if '{' in stripped or stripped.endswith(')'):
                        scope = Scope(
                            type='method',
                            name=method_name,
                            start_line=i,
                            end_line=None,
                            indent_level=indent
                        )
                        scope_stack.append(scope)
                        structure['method_boundaries'].append({
                            'name': method_name,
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
        Detect if file uses tabs or spaces, and how many.
        CRITICAL: Never modify this - only observe.
        
        Args:
            lines: List of code lines
            
        Returns:
            Dict with 'char' (tab or space), 'size' (indent width), and 'note'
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
        
        # Most common indent character
        char_counts = Counter(s['char'] for s in indent_samples)
        indent_char = char_counts.most_common(1)[0][0]
        
        # Most common size for that character
        sizes = [s['size'] for s in indent_samples if s['char'] == indent_char]
        indent_size = Counter(sizes).most_common(1)[0][0] if sizes else 4
        
        return {
            'char': indent_char,
            'size': indent_size,
            'note': 'NEVER modify - for LLM reference only'
        }
    
    def get_scope_at_line(self, line_number: int, structure: dict) -> dict:
        """
        Determine what scope a specific line is in.
        
        Args:
            line_number: The line number to check (1-indexed)
            structure: Structure dict from parse_file()
            
        Returns:
            Dict describing the scope at that line
        """
        # Check if inside a method
        for method in structure['method_boundaries']:
            if method['start'] <= line_number <= method.get('end', float('inf')):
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
            if cls['start'] < line_number < cls.get('end', float('inf')):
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


# ============================================================
# Utility Functions
# ============================================================

def test_structure_parser(file_path: str):
    """
    Test the structure parser on a file.
    
    Args:
        file_path: Path to C++ or Java file to parse
    """
    print("\n" + "="*60)
    print("🧪 Testing Code Structure Parser")
    print("="*60)
    
    try:
        # Read file
        with open(file_path, 'r') as f:
            content = f.read()
        
        # Parse structure
        parser = CodeStructureParser()
        structure = parser.parse_file(content)
        
        # Display results
        print(f"\n📄 File: {file_path}")
        print(f"📊 Total Lines: {structure['total_lines']}")
        
        print(f"\n🔍 Indentation Style:")
        indent = structure['indent_style']
        char_name = 'TAB' if indent['char'] == '\t' else 'SPACE'
        print(f"   Character: {char_name}")
        print(f"   Size: {indent['size']}")
        
        print(f"\n🏛 Classes Found: {len(structure['class_boundaries'])}")
        for cls in structure['class_boundaries']:
            end = cls.get('end', 'UNCLOSED')
            print(f"   - {cls['name']} (lines {cls['start']}-{end})")
        
        print(f"\n⚙️ Methods Found: {len(structure['method_boundaries'])}")
        for method in structure['method_boundaries']:
            end = method.get('end', 'UNCLOSED')
            print(f"   - {method['name']} (lines {method['start']}-{end})")
        
        # Test scope detection at various lines
        print(f"\n🎯 Scope Testing:")
        test_lines = [1, 5, 10, 15, 20]
        for line_num in test_lines:
            if line_num <= structure['total_lines']:
                scope = parser.get_scope_at_line(line_num, structure)
                print(f"   Line {line_num}: {scope['type']}")
                if scope['type'] == 'inside_method':
                    print(f"      → Method: {scope['method_name']}")
                elif scope['type'] == 'class_level':
                    print(f"      → Class: {scope['class_name']}")
        
        print("\n" + "="*60)
        print("✅ Structure parsing complete!")
        print("="*60)
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    """Test the structure parser directly."""
    import sys
    
    if len(sys.argv) > 1:
        test_structure_parser(sys.argv[1])
    else:
        # Test with sample C++ code
        sample_code = """class Solution {
public:
    bool isCyclic(int V, vector<vector<int>>& edges) {
        vector<int> color(V, -1);
        for (int i = 0; i < V; i++) {
            if (color[i] == -1) {
                if (!bfsCheck(i, edges, color)) return false;
            }
        }
        return true;
    }
    
    bool bfsCheck(int start, vector<vector<int>>& edges, vector<int>& color) {
        queue<int> q;
        q.push(start);
        color[start] = 0;
        
        while (!q.empty()) {
            int node = q.front();
            q.pop();
            
            for (int neighbor : edges[node]) {
                if (color[neighbor] == -1) {
                    color[neighbor] = 1 - color[node];
                    q.push(neighbor);
                } else if (color[neighbor] == color[node]) {
                    return false;
                }
            }
        }
        return true;
    }
};"""
        
        parser = CodeStructureParser()
        structure = parser.parse_file(sample_code)
        
        print("\n" + "="*60)
        print("🧪 Testing with Sample C++ Code")
        print("="*60)
        print(f"\n✓ Total Lines: {structure['total_lines']}")
        print(f"✓ Classes: {[c['name'] for c in structure['class_boundaries']]}")
        print(f"✓ Methods: {[m['name'] for m in structure['method_boundaries']]}")
        print(f"✓ Indent Style: {structure['indent_style']}")
        
        print("\n📋 Class Boundaries:")
        for cls in structure['class_boundaries']:
            print(f"   {cls['name']}: lines {cls['start']}-{cls.get('end', 'UNCLOSED')}")
        
        print("\n📋 Method Boundaries:")
        for method in structure['method_boundaries']:
            print(f"   {method['name']}: lines {method['start']}-{method.get('end', 'UNCLOSED')}")
        
        print("\n" + "="*60)
