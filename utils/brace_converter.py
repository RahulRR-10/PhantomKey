"""
PhantomKey v6.0 - Brace to Navigation Converter
Post-processes LLM output to replace closing braces with [NAV:DOWN] commands
for smart IDE compatibility (auto-closing brackets)
"""


def convert_braces_to_navigation(llm_output: str) -> str:
    """
    Converts all closing braces to [NAV:DOWN] commands for smart IDE compatibility.
    
    Smart IDEs (LeetCode, VS Code) auto-insert closing `}` when you type opening `{`.
    The LLM writes normal code with closing braces, but we need to convert them
    to navigation commands to avoid duplicates.
    
    Args:
        llm_output: Raw code from LLM (with normal closing braces)
        
    Returns:
        Modified output with } replaced by [NAV:DOWN]
        
    Example:
        Input:
            bool bfsCheck() {
                return true;
            }
            
        Output:
            bool bfsCheck() {
                return true;
            [NAV:DOWN]
    """
    lines = llm_output.split('\n')
    processed_lines = []
    
    for line in lines:
        # Check what's on this line
        stripped = line.strip()
        
        # Case 1: Line with ONLY a closing brace
        if stripped == '}':
            processed_lines.append('[NAV:DOWN]')
            
        # Case 2: Class closing brace (}; or };)
        elif stripped in ['};', '} ;']:
            processed_lines.append('[NAV:DOWN]')
            
        # Case 3: Line has code AND closing brace(s)
        elif '}' in line:
            # Count closing braces
            brace_count = line.count('}')
            
            # Remove all closing braces from the line
            clean_line = line.replace('}', '').replace(';', '').rstrip()
            
            # Only add the line if there's actual content (not just whitespace)
            if clean_line.strip():
                processed_lines.append(clean_line)
            
            # Add [NAV:DOWN] for each closing brace we removed
            for _ in range(brace_count):
                processed_lines.append('[NAV:DOWN]')
            
        else:
            # Normal line without closing braces
            processed_lines.append(line)
    
    return '\n'.join(processed_lines)


def test_brace_converter():
    """
    Test the brace converter with various code patterns
    """
    print("=" * 60)
    print("Testing Brace Converter")
    print("=" * 60)
    
    # Test Case 1: Simple function with nested loop
    print("\n📍 TEST CASE 1: Simple function with nested loop")
    print("-" * 60)
    
    input_code = """bool bfsCheck(int start) {
    queue<int> q;
    q.push(start);
    while (!q.empty()) {
        int node = q.front();
        q.pop();
    }
    return true;
}"""
    
    expected_output = """bool bfsCheck(int start) {
    queue<int> q;
    q.push(start);
    while (!q.empty()) {
        int node = q.front();
        q.pop();
[NAV:DOWN]
    return true;
[NAV:DOWN]"""
    
    result = convert_braces_to_navigation(input_code)
    
    print("Input:")
    print(input_code)
    print("\nOutput:")
    print(result)
    print("\nExpected:")
    print(expected_output)
    
    if result == expected_output:
        print("✅ PASSED")
    else:
        print("❌ FAILED")
        print(f"\nDifference detected:")
        print(f"Got {result.count('[NAV:DOWN]')} [NAV:DOWN] commands")
        print(f"Expected {expected_output.count('[NAV:DOWN]')} [NAV:DOWN] commands")
    
    # Test Case 2: Multiple functions
    print("\n📍 TEST CASE 2: Multiple helper functions")
    print("-" * 60)
    
    input_code2 = """int solve() {
    return helper1() + helper2();
}
int helper1() {
    return 42;
}
int helper2() {
    return 100;
}"""
    
    result2 = convert_braces_to_navigation(input_code2)
    print("Input:")
    print(input_code2)
    print("\nOutput:")
    print(result2)
    
    # Should have 3 closing braces → 3 [NAV:DOWN]
    nav_count = result2.count('[NAV:DOWN]')
    print(f"\n[NAV:DOWN] count: {nav_count} (expected: 3)")
    
    if nav_count == 3 and '}' not in result2:
        print("✅ PASSED")
    else:
        print("❌ FAILED")
    
    # Test Case 3: Inline closing brace (edge case)
    print("\n📍 TEST CASE 3: Inline closing brace")
    print("-" * 60)
    
    input_code3 = """if (x == 0) { return 0; }
else { return 1; }"""
    
    result3 = convert_braces_to_navigation(input_code3)
    print("Input:")
    print(input_code3)
    print("\nOutput:")
    print(result3)
    
    # Should remove } and add [NAV:DOWN]
    if '}' not in result3 and '[NAV:DOWN]' in result3:
        print("✅ PASSED")
    else:
        print("❌ FAILED")
    
    # Test Case 4: Class closing (};)
    print("\n📍 TEST CASE 4: Class closing brace")
    print("-" * 60)
    
    input_code4 = """class Solution {
    bool solve() {
        return true;
    }
};"""
    
    result4 = convert_braces_to_navigation(input_code4)
    print("Input:")
    print(input_code4)
    print("\nOutput:")
    print(result4)
    
    # Should have 2 closing braces → 2 [NAV:DOWN]
    nav_count = result4.count('[NAV:DOWN]')
    print(f"\n[NAV:DOWN] count: {nav_count} (expected: 2)")
    
    if nav_count == 2 and '}' not in result4:
        print("✅ PASSED")
    else:
        print("❌ FAILED")
    
    print("\n" + "=" * 60)
    print("🎉 Brace Converter Testing Complete")
    print("=" * 60)


if __name__ == '__main__':
    test_brace_converter()
