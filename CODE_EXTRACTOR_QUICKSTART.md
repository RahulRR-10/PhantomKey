# Quick Start: Code Extractor Module

## Installation
Already installed! Selenium is in `requirements.txt`.

## Usage

### Method 1: Interactive Test
```bash
# 1. Start Chrome with debugging
chrome.exe --remote-debugging-port=9222

# 2. Open LeetCode/GFG/etc and write some code

# 3. Run the extractor
python utils\code_extractor.py

# 4. Wait 3 seconds (countdown)

# 5. View extracted code with markers!
```

### Method 2: Python Script
```python
from utils.code_extractor import CodeExtractor

# Create extractor
extractor = CodeExtractor(port=9222)

# Extract with countdown
result = extractor.extract(countdown=3)

# Check result
if result.success:
    print(f"Platform: {result.platform}")
    print(f"Method: {result.method_used}")
    print(f"\nMarked code:\n{result.marked_code[:200]}...")
else:
    print(f"Error: {result.error}")
```

### Method 3: As Library
```python
from utils.code_extractor import CodeExtractor, ExtractionResult

def my_error_correction():
    extractor = CodeExtractor()
    result = extractor.extract(countdown=0)  # No countdown
    
    if result.success:
        # Use marked_code for position mapping
        # Use original_code for GPT analysis
        return result.marked_code, result.original_code
    return None, None
```

## Testing
```bash
# Run unit tests
python tests\test_code_extractor.py
```

## Output Example
```
======================================================================
🧪 PhantomKey Code Extractor Test
======================================================================
[CodeExtractor] Connecting to Chrome on port 9222...
[CodeExtractor] ✓ Connected successfully
[CodeExtractor] Scanning 5 tabs...
[CodeExtractor] ✓ Found leetcode tab
[CodeExtractor] Extracting in 3 seconds...
  3...
  2...
  1...
  Extracting now!
[CodeExtractor] ✓ Extracted 156 chars via Monaco

======================================================================
📊 EXTRACTION RESULT
======================================================================
✅ Success: True
📍 Platform: leetcode
🔧 Method: Monaco
📏 Original Length: 156 chars
📏 Marked Length: 423 chars

----------------------------------------------------------------------
📄 ORIGINAL CODE (first 200 chars):
----------------------------------------------------------------------
class Solution {
public:
    bool validTree(int n, vector<vector<int>>& edges) {
        // Your code here
    }
};

----------------------------------------------------------------------
🏷️  MARKED CODE (first 300 chars):
----------------------------------------------------------------------
class[SPACE]Solution[SPACE]{[NEWLINE]
public:[NEWLINE]
[SPACE][SPACE][SPACE][SPACE]bool[SPACE]validTree(int[SPACE]n,[SPACE]vector<vector<int>>&[SPACE]edges)[SPACE]{[NEWLINE]
[SPACE][SPACE][SPACE][SPACE][SPACE][SPACE][SPACE][SPACE]//[SPACE]Your[SPACE]code[SPACE]here[NEWLINE]
[SPACE][SPACE][SPACE][SPACE]}[NEWLINE]
};

----------------------------------------------------------------------
📊 MARKER STATISTICS:
----------------------------------------------------------------------
  [SPACE]   count: 34
  [TAB]     count: 0
  [NEWLINE] count: 6

======================================================================
```

## Troubleshooting

### Error: "Connection failed"
**Solution:** Start Chrome with debugging:
```bash
chrome.exe --remote-debugging-port=9222
```

### Error: "No coding platform tab found"
**Solution:** Open a supported platform:
- LeetCode.com
- GeeksforGeeks.org
- HackerRank.com
- etc.

### Error: "Failed to extract code from editor"
**Possible causes:**
1. Editor not fully loaded (wait a few seconds)
2. Unsupported editor type (add support)
3. JavaScript blocked (check browser settings)

## Next: Phase 2
See `ERROR_CORRECTION_PIPELINE.md` for Phase 2: Position Mapper
