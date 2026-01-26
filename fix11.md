```
SMALL FIX: Remove Random Empty Lines During Bracket Conversion

====================================================================
THE ISSUE
====================================================================

The bracket swap is working perfectly ✅ (KEEP IT AS IS!)

But it's creating empty lines like line 9, which throws off line number calculations.

This happens because when you replace `}` with `[NAV:DOWN]`, you're keeping the original line as empty.

====================================================================
THE FIX: UPDATE POST-PROCESSOR
====================================================================

Modify the `convert_braces_to_navigation()` function:

```python
def convert_braces_to_navigation(llm_output: str) -> str:
    """
    Converts all closing braces to [NAV:DOWN] commands
    WITHOUT creating empty lines
    
    Args:
        llm_output: Raw code from LLM (with normal closing braces)
        
    Returns:
        Modified output with } replaced by [NAV:DOWN], no empty lines
    """
    lines = llm_output.split('\n')
    processed_lines = []
    
    for line in lines:
        stripped = line.strip()
        
        if stripped == '}':
            # Line with ONLY a closing brace → replace with [NAV:DOWN]
            processed_lines.append('[NAV:DOWN]')
            
        elif stripped == '};':
            # Class closing brace
            processed_lines.append('[NAV:DOWN]')
            
        elif '}' in line:
            # Line has code AND closing brace
            # Keep the code part, add [NAV:DOWN] on SAME line (no newline)
            code_part = line.replace('}', '').rstrip()
            if code_part.strip():  # Only add if there's actual code
                processed_lines.append(code_part)
            processed_lines.append('[NAV:DOWN]')
            
        elif stripped == '':
            # SKIP EMPTY LINES - don't add them
            continue
            
        else:
            # Normal line without closing braces
            processed_lines.append(line)
    
    return '\n'.join(processed_lines)
```

The key changes:
1. When line is empty (`stripped == ''`) → **SKIP IT** (use `continue`)
2. This removes ALL empty lines from the output
3. Keeps bracket conversion working perfectly

====================================================================
ALTERNATIVE: SMARTER EMPTY LINE REMOVAL
====================================================================

If you want to keep SOME empty lines (for readability) but not random ones:

```python
def convert_braces_to_navigation(llm_output: str) -> str:
    """
    Converts closing braces to [NAV:DOWN] and removes excessive empty lines
    """
    lines = llm_output.split('\n')
    processed_lines = []
    prev_was_empty = False  # Track consecutive empty lines
    
    for line in lines:
        stripped = line.strip()
        
        if stripped == '}':
            processed_lines.append('[NAV:DOWN]')
            prev_was_empty = False
            
        elif stripped == '};':
            processed_lines.append('[NAV:DOWN]')
            prev_was_empty = False
            
        elif '}' in line:
            code_part = line.replace('}', '').rstrip()
            if code_part.strip():
                processed_lines.append(code_part)
            processed_lines.append('[NAV:DOWN]')
            prev_was_empty = False
            
        elif stripped == '':
            # Only allow ONE consecutive empty line
            if not prev_was_empty:
                processed_lines.append(line)
                prev_was_empty = True
            # If prev was already empty, skip this one
            
        else:
            processed_lines.append(line)
            prev_was_empty = False
    
    return '\n'.join(processed_lines)
```

This version:
- Allows 1 empty line between sections (for readability)
- Prevents 2+ consecutive empty lines
- Still converts braces perfectly

====================================================================
RECOMMENDED APPROACH
====================================================================

Use the **FIRST VERSION** (remove ALL empty lines) because:
1. Smart IDEs auto-format anyway
2. Simpler = fewer bugs
3. Line number calculations stay accurate
4. You can always press Ctrl+Shift+F (format document) after injection

====================================================================
IMPLEMENTATION
====================================================================

1. Replace your current `convert_braces_to_navigation()` function with the first version above
2. Test with the same code
3. Verify: No empty lines, no extra brackets, clean output

====================================================================
VALIDATION
====================================================================

After the fix, the output should be:

```cpp
bool isBipartite(vector<vector<int>>& graph) {
int n = graph.size();
vector<int> color(n, 0);
for (int i = 0; i < n; ++i) {
if (color[i] == 0 && !dfs(graph, color, i, 1)) return false;
[NAV:DOWN]
return true;
[NAV:DOWN]
```

✅ No empty lines
✅ No duplicate braces
✅ Clean, working code

DO NOT TOUCH THE BRACKET CONVERSION LOGIC - IT'S WORKING!
ONLY ADD THE EMPTY LINE SKIP.
```