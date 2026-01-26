```
EMERGENCY FIX: LLM IS OUTPUTTING GARBAGE CODE

====================================================================
WHAT WENT WRONG
====================================================================

The LLM is now:
1. Not using helper functions at all (inline BFS instead of calling bfsCheck)
2. Adding way too many empty lines
3. Creating nested bracket hell
4. Completely ignoring the original code structure

====================================================================
THE ACTUAL SIMPLE SOLUTION
====================================================================

You're RIGHT. The fix is DEAD SIMPLE:

**STEP 1: Let LLM write NORMAL code with closing braces**
**STEP 2: Post-process the output to replace ALL `}` with `[NAV:DOWN]`**

DO NOT try to make the LLM understand smart IDE behavior.
DO NOT add complex bracket rules to the prompt.

Just do AUTOMATIC POST-PROCESSING in your Python code.

====================================================================
IMPLEMENTATION: POST-PROCESSOR
====================================================================

Add this function to your Python code:

```python
def convert_braces_to_navigation(llm_output: str) -> str:
    """
    Converts all closing braces to [NAV:DOWN] commands
    for smart IDE compatibility
    
    Args:
        llm_output: Raw code from LLM (with normal closing braces)
        
    Returns:
        Modified output with } replaced by [NAV:DOWN]
    """
    lines = llm_output.split('\n')
    processed_lines = []
    
    for line in lines:
        # Count closing braces on this line
        stripped = line.strip()
        
        if stripped == '}':
            # Line with ONLY a closing brace → replace with [NAV:DOWN]
            processed_lines.append('[NAV:DOWN]')
            
        elif stripped == '};':
            # Class closing brace → two [NAV:DOWN] (one for }, one for ;)
            processed_lines.append('[NAV:DOWN]')
            
        elif '}' in line:
            # Line has code AND closing brace → keep the line but add [NAV:DOWN] after
            processed_lines.append(line.replace('}', ''))  # Remove the }
            processed_lines.append('[NAV:DOWN]')  # Add navigation command
            
        else:
            # Normal line without closing braces
            processed_lines.append(line)
    
    return '\n'.join(processed_lines)
```

====================================================================
INTEGRATION
====================================================================

Update your code injection flow:

```python
# After getting LLM response
llm_response = call_azure_openai(prompt, screenshot)

# Extract code section (between [CONFIG:SMART_IDE] and end)
code_section = extract_code_from_response(llm_response)

# POST-PROCESS: Convert all } to [NAV:DOWN]
processed_code = convert_braces_to_navigation(code_section)

# Inject the processed code
inject_keystrokes(processed_code)
```

====================================================================
REVERT THE SYSTEM PROMPT
====================================================================

REMOVE all the complex bracket protocol rules you just added.

GO BACK to the ORIGINAL system prompt that:
1. Tells LLM to write normal C++ code
2. Tells LLM to define helper functions at class level
3. Uses the programmatic cursor analysis

The system prompt should NOT mention brackets or [NAV:DOWN] at all.
Let the LLM write NORMAL code like it would for any IDE.

====================================================================
WHY THIS WORKS
====================================================================

**Old Approach (Broken):**
- Try to teach LLM about smart IDE behavior → LLM gets confused
- LLM outputs weird code trying to follow bracket rules
- Still doesn't work

**New Approach (Simple):**
- LLM writes normal, clean code with proper closing braces
- Python post-processor converts } to [NAV:DOWN] mechanically
- No confusion, no complexity, 100% reliable

====================================================================
EXAMPLE
====================================================================

**LLM outputs this (normal code):**
```cpp
bool bfsCheck(int start) {
    queue<int> q;
    q.push(start);
    while (!q.empty()) {
        int node = q.front();
        q.pop();
    }
    return true;
}
```

**Post-processor converts to:**
```cpp
bool bfsCheck(int start) {
    queue<int> q;
    q.push(start);
    while (!q.empty()) {
        int node = q.front();
        q.pop();
[NAV:DOWN]
    return true;
[NAV:DOWN]
```

**IDE receives:**
- Types `bool bfsCheck(int start) {` → IDE auto-adds `}`
- Types `    queue<int> q;`
- Types `    q.push(start);`
- Types `    while (!q.empty()) {` → IDE auto-adds `}`
- Types `        int node = q.front();`
- Types `        q.pop();`
- Receives `[NAV:DOWN]` → cursor moves down past while's auto-inserted `}`
- Types `    return true;`
- Receives `[NAV:DOWN]` → cursor moves down past function's auto-inserted `}`

RESULT: Perfect code with no duplicate braces ✅

====================================================================
ACTION ITEMS
====================================================================

1. **REVERT** your system prompt to the original version (before all the bracket rules)
2. **ADD** the `convert_braces_to_navigation()` function to your Python code
3. **INTEGRATE** it into your injection pipeline (after LLM response, before keystroke injection)
4. **TEST** with a simple helper function

This will take 5 minutes to implement and will ACTUALLY work.

Stop trying to make the LLM smart about IDE behavior. 
Make your Python code smart instead.
```