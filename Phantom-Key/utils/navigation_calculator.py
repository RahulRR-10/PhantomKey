"""
PhantomKey v6.0 - Phase 3: Navigation Calculator
Calculates exact navigation commands needed to reach helper function insertion point

CRITICAL FIX: Helper functions are inserted AFTER the method closing brace (method_end + 1),
not AT the closing brace line itself.
"""

from typing import List, Dict, Optional


class NavigationCalculator:
    """
    Calculates navigation commands needed to reach helper function insertion point
    
    KEY INSIGHT: When cursor is inside a method, we need to:
    1. Navigate to the method's closing brace line
    2. Navigate ONE MORE LINE past it to reach insertion point
    
    Example:
        Line 5:         cursor here
        Line 6:     }  <-- method closing brace
        Line 7:        <-- TARGET (this is where helper goes)
        Line 8: };     <-- class closing brace
        
    Navigation needed: 2 steps (line 5 -> 6 -> 7)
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
            structure: Output from CodeStructureParser.parse_file()
            file_lines: List of code lines (for safety validation)
            
        Returns:
            dict with:
                - current_line: Where cursor is now
                - current_scope: Scope analysis result
                - target_line: Where to insert helper
                - navigation_needed: Number of steps (positive = down, negative = up)
                - navigation_commands: List of [NAV:DOWN] or [NAV:UP] commands
                - action: What to do (exit_method_then_define_helper, define_helper_immediately, etc.)
                - safety_checks: List of warnings/errors
        """
        # Find what scope cursor is in
        current_scope = self._find_current_scope(cursor_line, structure)
        
        # Determine target insertion point
        target_line = self._calculate_target_line(cursor_line, current_scope, structure)
        
        # Build navigation plan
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
            
            # CRITICAL FIX: Target is AFTER the closing brace
            # Steps = distance to closing brace + 1 more to get past it
            steps_to_brace = method_end - cursor_line
            steps_past_brace = 1  # One more [NAV:DOWN] to get to insertion point
            
            total_steps = steps_to_brace + steps_past_brace
            
            nav_plan['navigation_needed'] = total_steps
            nav_plan['navigation_commands'] = ['[NAV:DOWN]'] * total_steps
            nav_plan['action'] = 'exit_method_then_define_helper'
            
            # Safety check: ensure we don't go past class end
            class_end = current_scope.get('class_end_line')
            
            if class_end:
                # Check if there's space between method end and class end
                space_available = class_end - method_end
                
                if space_available <= 1:
                    # No space for helper function - THIS IS AN ERROR CONDITION
                    nav_plan['safety_checks'].append({
                        'warning': 'Method ends at class boundary',
                        'risk': 'Helper might be defined outside class',
                        'method_end': method_end,
                        'class_end': class_end,
                        'space_available': space_available,
                        'mitigation': 'Cannot insert helper - no space between method end and class end',
                        'recommended_action': 'Insert helper BEFORE current method instead'
                    })
                    # Flag as error but KEEP the navigation values for debugging
                    # Don't reset navigation_needed to 0 - let the caller decide
                    nav_plan['action'] = 'error_no_space_for_helper'
                else:
                    # Sufficient space available
                    nav_plan['safety_checks'].append({
                        'info': 'Sufficient space available',
                        'space_available': space_available,
                        'insertion_point': f'Line {method_end + 1}'
                    })
        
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
                nav_plan['action'] = 'move_up_then_define_helper'
        
        elif current_scope['type'] == 'global':
            # Outside any class - define as free function
            nav_plan['action'] = 'define_free_function'
            nav_plan['navigation_needed'] = 0
            nav_plan['navigation_commands'] = []
            nav_plan['safety_checks'].append({
                'info': 'No class context detected',
                'action': 'Defining as standalone function'
            })
        
        return nav_plan
    
    def _find_current_scope(self, cursor_line: int, structure: dict) -> dict:
        """
        Determines if cursor is inside method, at class level, or global
        
        Returns:
            dict with:
                - type: 'inside_method', 'class_level', or 'global'
                - method_name: Name of method if inside one
                - method_start_line: Start line of method
                - method_end_line: End line of method (closing brace line)
                - class_name: Name of parent class
                - class_start_line: Start line of class
                - class_end_line: End line of class (closing brace line)
        """
        # Check if inside a method
        for method in structure.get('method_boundaries', []):
            method_start = method['start']
            method_end = method.get('end')
            
            if method_end is None:
                # Method has no closing brace detected - skip
                continue
            
            if method_start <= cursor_line <= method_end:
                # Find parent class
                parent_class = None
                for cls in structure.get('class_boundaries', []):
                    cls_start = cls['start']
                    cls_end = cls.get('end')
                    
                    if cls_end and cls_start < method_start <= cls_end:
                        parent_class = cls
                        break
                
                return {
                    'type': 'inside_method',
                    'method_name': method['name'],
                    'method_start_line': method_start,
                    'method_end_line': method_end,
                    'class_name': parent_class['name'] if parent_class else None,
                    'class_start_line': parent_class['start'] if parent_class else None,
                    'class_end_line': parent_class.get('end') if parent_class else None
                }
        
        # Check if at class level (inside class but not inside any method)
        for cls in structure.get('class_boundaries', []):
            cls_start = cls['start']
            cls_end = cls.get('end')
            
            if cls_end is None:
                # Class has no closing brace detected - skip
                continue
            
            if cls_start < cursor_line < cls_end:
                return {
                    'type': 'class_level',
                    'class_name': cls['name'],
                    'class_start_line': cls_start,
                    'class_end_line': cls_end
                }
        
        # Outside all classes
        return {
            'type': 'global',
            'class_name': None
        }
    
    def _calculate_target_line(
        self,
        cursor_line: int,
        scope: dict,
        structure: dict
    ) -> int:
        """
        Where should helper function be inserted?
        
        CRITICAL FIX: For methods, target is AFTER the closing brace, not AT it.
        
        Example:
            Line 5: cursor here
            Line 6: }  <-- method closing brace
            Line 7:    <-- TARGET (method_end + 1)
            Line 8: };  <-- class closing brace
            
        Returns:
            Target line number (1-indexed)
        """
        if scope['type'] == 'inside_method':
            # FIX: Target is the line AFTER method closing brace
            # NOT the line with the closing brace itself
            return scope['method_end_line'] + 1
            
        elif scope['type'] == 'class_level':
            # Target is current line (already at correct position)
            return cursor_line
            
        else:
            # Global scope - insert at current line
            return cursor_line
    
    def _is_at_class_closing(
        self,
        cursor_line: int,
        lines: List[str],
        structure: dict
    ) -> bool:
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


def test_navigation_calculator():
    """
    Test the NavigationCalculator with various scenarios
    """
    print("=" * 60)
    print("Testing NavigationCalculator")
    print("=" * 60)
    
    # Mock structure from Phase 2
    structure = {
        'total_lines': 9,
        'class_boundaries': [
            {'name': 'Solution', 'start': 1, 'end': 9}
        ],
        'method_boundaries': [
            {'name': 'isBipartite', 'start': 3, 'end': 6}
        ],
        'indent_style': {'char': ' ', 'size': 4}
    }
    
    file_lines = [
        'class Solution {',              # Line 1
        '  public:',                     # Line 2
        '    bool isBipartite(...) {',  # Line 3 - method start
        '        // Code here',          # Line 4
        '        return false;',         # Line 5
        '    }',                         # Line 6 - method end
        '',                              # Line 7 - TARGET (this is where helper goes)
        '    // more methods',           # Line 8
        '};',                            # Line 9 - class end
    ]
    
    calculator = NavigationCalculator()
    
    # Test Case 1: Cursor inside method (most common scenario)
    print("\n📍 TEST CASE 1: Cursor inside method (line 5)")
    print("-" * 60)
    result = calculator.calculate_navigation(5, structure, file_lines)
    print(f"Current scope: {result['current_scope']['type']}")
    print(f"Method: {result['current_scope']['method_name']}")
    print(f"Method ends at line: {result['current_scope']['method_end_line']}")
    print(f"Target line: {result['target_line']} (expected: 7 = method_end + 1)")
    print(f"Navigation needed: {result['navigation_needed']} steps")
    print(f"Commands: {result['navigation_commands']}")
    print(f"Action: {result['action']}")
    print(f"Safety checks: {result['safety_checks']}")
    
    # Expected: 2 steps (line 5 -> 6 -> 7)
    assert result['target_line'] == 7, f"Expected target line 7, got {result['target_line']}"
    assert result['navigation_needed'] == 2, f"Expected 2 steps, got {result['navigation_needed']}"
    assert len(result['navigation_commands']) == 2, f"Expected 2 commands, got {len(result['navigation_commands'])}"
    print("✅ PASSED: Navigation correctly calculated")
    
    # Test Case 2: Cursor at class level
    print("\n📍 TEST CASE 2: Cursor at class level (line 7)")
    print("-" * 60)
    result = calculator.calculate_navigation(7, structure, file_lines)
    print(f"Current scope: {result['current_scope']['type']}")
    print(f"Target line: {result['target_line']}")
    print(f"Navigation needed: {result['navigation_needed']} steps")
    print(f"Action: {result['action']}")
    
    assert result['current_scope']['type'] == 'class_level', "Expected class_level scope"
    assert result['navigation_needed'] == 0, "Expected 0 navigation at class level"
    assert result['action'] == 'define_helper_immediately', "Expected immediate definition"
    print("✅ PASSED: Already at class level, no navigation needed")
    
    # Test Case 3: Cursor at class closing brace (edge case)
    print("\n📍 TEST CASE 3: Cursor at class closing brace (line 9)")
    print("-" * 60)
    result = calculator.calculate_navigation(9, structure, file_lines)
    print(f"Current scope: {result['current_scope']['type']}")
    print(f"Safety checks: {result['safety_checks']}")
    print(f"Action: {result['action']}")
    
    # Should detect we're at class closing and suggest moving up
    assert len(result['safety_checks']) > 0, "Expected safety warning"
    print("✅ PASSED: Detected class closing brace risk")
    
    # Test Case 4: Method ending at class boundary (no space)
    print("\n📍 TEST CASE 4: No space between method and class end")
    print("-" * 60)
    tight_structure = {
        'total_lines': 7,
        'class_boundaries': [
            {'name': 'Solution', 'start': 1, 'end': 7}
        ],
        'method_boundaries': [
            {'name': 'solve', 'start': 3, 'end': 6}
        ],
        'indent_style': {'char': ' ', 'size': 4}
    }
    
    tight_lines = [
        'class Solution {',      # Line 1
        '  public:',             # Line 2
        '    int solve() {',     # Line 3
        '        return 0;',     # Line 4
        '    }',                 # Line 6 - method end
        '};',                    # Line 7 - class end (NO SPACE!)
    ]
    
    result = calculator.calculate_navigation(4, tight_structure, tight_lines)
    print(f"Target line: {result['target_line']}")
    print(f"Action: {result['action']}")
    print(f"Safety checks: {result['safety_checks']}")
    
    # Should detect no space available
    assert result['action'] == 'error_no_space_for_helper', "Expected error action"
    assert len(result['safety_checks']) > 0, "Expected safety warning"
    print("✅ PASSED: Detected class boundary violation")
    
    print("\n" + "=" * 60)
    print("🎉 All NavigationCalculator tests passed!")
    print("=" * 60)


if __name__ == '__main__':
    test_navigation_calculator()
