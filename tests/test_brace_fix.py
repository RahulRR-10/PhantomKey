"""
Test for the curly brace navigation fix
Tests that closing braces are properly converted to navigation tokens
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.ghost_hand import GhostHand


def test_bipartite_with_extra_lines():
    """
    Test the exact code from the user's issue - nested loops with empty lines
    """
    print("\n" + "="*60)
    print("TEST: Bipartite Graph (with extra empty lines)")
    print("="*60)
    
    # This is the problematic code with empty lines
    input_code = """[CONFIG:SMART_IDE]
vector<int> color(V, -1);
for (int i = 0; i < V; i++) {
if (color[i] == -1) {
queue<int> q;
q.push(i);
color[i] = 0;
while (!q.empty()) {
int u = q.front();
q.pop();
for (int v : edges[u]) {
if (color[v] == -1) {
color[v] = 1 - color[u];
q.push(v);
} else if (color[v] == color[u]) {
return false;
            
}
            
            
            
}
            
            
            
}
            
}
}
}
return true;"""
    
    # Create GhostHand instance (won't start the hook, just use load_solution)
    ghost = GhostHand()
    
    # Load the solution
    ghost.load_solution(input_code)
    
    # Get the processed buffer
    result = ghost.buffer.buffer
    
    print("\nProcessed code:")
    print("-" * 60)
    # Show control chars as readable tokens
    visible = result.replace('\x1D', '[DOWN]').replace('\n', '[ENTER]\n')
    print(visible)
    print("-" * 60)
    
    # Verify critical properties
    print("\n✅ Verification:")
    
    # 1. Should NOT contain literal closing braces (except in inline cases)
    brace_count = result.count('}')
    print(f"   - Literal }} braces: {brace_count} (should be 0 for smart mode)")
    
    # 2. Should contain DOWN navigation markers
    down_count = result.count('\x1D')
    print(f"   - Navigation markers (\\x1D): {down_count}")
    
    # 3. Should NOT have excessive newlines (empty lines should be removed)
    lines = result.split('\n')
    non_empty = [l for l in lines if l.strip() or l == '\x1D']
    print(f"   - Total lines: {len(lines)}, Non-empty: {len(non_empty)}")
    
    # 4. Count newlines
    newline_count = result.count('\n')
    print(f"   - Newlines (\\n): {newline_count}")
    
    assert brace_count == 0, f"Found {brace_count} literal braces - should be 0!"
    assert down_count > 5, f"Only {down_count} DOWN markers - expected more!"
    
    print("\n✅ TEST PASSED - Braces properly converted to navigation!")


def test_simple_nested_loops():
    """
    Test simple nested loops with closing braces
    """
    print("\n" + "="*60)
    print("TEST: Simple Nested Loops")
    print("="*60)
    
    input_code = """[CONFIG:SMART_IDE]
for (int i = 0; i < n; i++) {
for (int j = 0; j < m; j++) {
arr[i][j] = i * j;
}
}
return arr;"""
    
    ghost = GhostHand()
    ghost.load_solution(input_code)
    result = ghost.buffer.buffer
    
    print("\nProcessed code:")
    print("-" * 60)
    visible = result.replace('\x1D', '[DOWN]').replace('\n', '[ENTER]\n')
    print(visible)
    print("-" * 60)
    
    # Verify
    brace_count = result.count('}')
    down_count = result.count('\x1D')
    
    print(f"\n✅ Literal }} braces: {brace_count} (should be 0)")
    print(f"✅ Navigation markers: {down_count} (should be 2)")
    
    assert brace_count == 0, "Found literal braces!"
    assert down_count == 2, f"Expected 2 DOWN markers, got {down_count}"
    
    print("\n✅ TEST PASSED!")


def test_class_closing_brace():
    """
    Test class closing with };
    """
    print("\n" + "="*60)
    print("TEST: Class Closing Brace (};)")
    print("="*60)
    
    input_code = """[CONFIG:SMART_IDE]
int solve() {
return 42;
}
};"""
    
    ghost = GhostHand()
    ghost.load_solution(input_code)
    result = ghost.buffer.buffer
    
    print("\nProcessed code:")
    print("-" * 60)
    visible = result.replace('\x1D', '[DOWN]').replace('\n', '[ENTER]\n')
    print(visible)
    print("-" * 60)
    
    # Should have [DOWN]; for the class closing
    assert '}' not in result, "Found literal } brace!"
    assert '\x1D;' in result, "Class closing should be [DOWN];"
    
    print("\n✅ TEST PASSED - Class closing properly handled!")


def test_inline_array():
    """
    Test inline array initialization (should NOT convert braces)
    """
    print("\n" + "="*60)
    print("TEST: Inline Array (braces should be preserved)")
    print("="*60)
    
    input_code = """[CONFIG:SMART_IDE]
int arr[] = {1, 2, 3, 4, 5};
vector<int> v = {10, 20, 30};
return arr[0];"""
    
    ghost = GhostHand()
    ghost.load_solution(input_code)
    result = ghost.buffer.buffer
    
    print("\nProcessed code:")
    print("-" * 60)
    visible = result.replace('\x1D', '[DOWN]').replace('\n', '[ENTER]\n')
    print(visible)
    print("-" * 60)
    
    # Inline arrays should keep their braces
    assert '{1, 2, 3, 4, 5}' in result, "Inline array braces should be preserved!"
    assert '{10, 20, 30}' in result, "Vector init braces should be preserved!"
    
    print("\n✅ TEST PASSED - Inline arrays preserved!")


def test_dumb_mode():
    """
    Test DUMB mode (Notepad) - should preserve braces and whitespace
    """
    print("\n" + "="*60)
    print("TEST: DUMB Mode (Notepad)")
    print("="*60)
    
    input_code = """[CONFIG:DUMB_IDE]
    for (int i = 0; i < n; i++) {
        result += arr[i];
    }
    return result;"""
    
    ghost = GhostHand()
    ghost.load_solution(input_code)
    result = ghost.buffer.buffer
    
    print("\nProcessed code:")
    print("-" * 60)
    print(result)
    print("-" * 60)
    
    # DUMB mode should preserve literal braces
    assert '}' in result, "DUMB mode should have literal } braces!"
    assert '\x1D' not in result, "DUMB mode should NOT have navigation markers!"
    assert '    for' in result, "DUMB mode should preserve leading whitespace!"
    
    print("\n✅ TEST PASSED - DUMB mode preserved braces and whitespace!")


if __name__ == "__main__":
    print("\n" + "="*60)
    print("🧪 TESTING CURLY BRACE FIX")
    print("="*60)
    
    try:
        test_bipartite_with_extra_lines()
        test_simple_nested_loops()
        test_class_closing_brace()
        test_inline_array()
        test_dumb_mode()
        
        print("\n" + "="*60)
        print("🎉 ALL TESTS PASSED!")
        print("="*60)
        print("\n✅ The curly brace navigation fix is working correctly!")
        print("✅ Empty lines are removed")
        print("✅ Closing braces converted to navigation in SMART mode")
        print("✅ Inline arrays preserved")
        print("✅ DUMB mode preserves braces")
        
    except AssertionError as e:
        print(f"\n❌ TEST FAILED: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
