"""Debug script to analyze the exact positions of errors in the bipartite code."""

from utils.position_mapper import PositionMapper

# The exact code from the user (with markers to simulate extraction)
code_with_markers = """class Solution {
  public:
    bool isBipartite(int V, vector<vector<int>> &edges) {
        // Code here
        vector<int> color(V, -1);
        for (int i = 0; i < V; i++) {
            if (color[i] == -1) {
                queue<int> q‸
                q.pu‸;sh(i);
                color[i] = 0;
                whil‸;e (!q.empty()) {
                    int u = q.front();
                    q.pop();
                    for (int v : edges[u]) {
                        if (color[v] == -1) {
                            color[v] = 1 - color[u];
                            q.push(v);
                            
                        }
                        else if (color[v] == color[u]) {
                            return false;
                            
                        }
                        
                    }
                    
                }
                
            }
            
        }
        return true;
    }
};"""

# Create mapper and analyze
mapper = PositionMapper(code_with_markers)
clean_code = mapper.get_clean_code()

print("=" * 70)
print("BIPARTITE CODE ERROR POSITION ANALYSIS")
print("=" * 70)

# Find the three error lines
lines = clean_code.split('\n')

print(f"\nTotal lines: {len(lines)}")
print(f"Clean code length: {len(clean_code)}")

for i, line in enumerate(lines, 1):
    if 'queue<int> q' in line and ';' not in line:
        print(f"\n🔴 ERROR 1: Line {i}")
        print(f"Line content: '{line}'")
        print(f"Line length: {len(line)}")
        
        # Character by character
        print("\nCharacter-by-character breakdown:")
        for col, char in enumerate(line, 1):
            print(f"  Col {col:2d}: '{char}' (ASCII {ord(char)})")
        
        # Find the 'q' at the end
        q_position = line.rfind('q') + 1  # +1 for 1-indexing
        print(f"\n✓ Standalone 'q' is at column {q_position}")
        print(f"✓ To insert semicolon AFTER 'q', use column {q_position + 1}")
        
        # Calculate keystrokes
        keystroke_to_q = mapper.get_keystroke_count(i, q_position)
        keystroke_after_q = mapper.get_keystroke_count(i, q_position + 1)
        print(f"✓ Keystrokes to column {q_position} (AT 'q'): {keystroke_to_q}")
        print(f"✓ Keystrokes to column {q_position + 1} (AFTER 'q'): {keystroke_after_q}")
    
    elif 'q.push(i)' in line and 'pu;sh' not in line and ';' in line:
        # This is the line with the typo after markers removed
        print(f"\n🔴 ERROR 2: Line {i}")
        print(f"Line content: '{line}'")
        print(f"Line length: {len(line)}")
        
        # Character by character
        print("\nCharacter-by-character breakdown:")
        for col, char in enumerate(line, 1):
            print(f"  Col {col:2d}: '{char}' (ASCII {ord(char)})")
        
        # Find the semicolon in 'pu;sh'
        semicolon_pos = line.find(';') + 1  # +1 for 1-indexing
        print(f"\n✓ Semicolon in 'pu;sh' is at column {semicolon_pos}")
        print(f"✓ To delete this semicolon, use column {semicolon_pos}")
        
        keystroke_count = mapper.get_keystroke_count(i, semicolon_pos)
        print(f"✓ Keystrokes to column {semicolon_pos}: {keystroke_count}")
    
    elif 'whil;e (!q.empty())' in line:
        print(f"\n🔴 ERROR 3: Line {i}")
        print(f"Line content: '{line}'")
        print(f"Line length: {len(line)}")
        
        # Character by character
        print("\nCharacter-by-character breakdown:")
        for col, char in enumerate(line, 1):
            print(f"  Col {col:2d}: '{char}' (ASCII {ord(char)})")
        
        # Find the semicolon in 'whil;e'
        semicolon_pos = line.find(';') + 1  # +1 for 1-indexing
        print(f"\n✓ Semicolon in 'whil;e' is at column {semicolon_pos}")
        print(f"✓ To delete this semicolon, use column {semicolon_pos}")
        
        keystroke_count = mapper.get_keystroke_count(i, semicolon_pos)
        print(f"✓ Keystrokes to column {semicolon_pos}: {keystroke_count}")

print("\n" + "=" * 70)
print("SUMMARY: What GPT should report")
print("=" * 70)
print("Error 1: Missing semicolon after queue<int> q")
print(f"  → Report as: Line 8, Column {lines[7].rfind('q') + 1}")
print(f"  → Fix: insert ';'")
print()
print("Error 2: Extra semicolon in q.pu;sh")
print(f"  → Report as: Line 9, Column {lines[8].find(';') + 1}")
print(f"  → Fix: delete ''")
print()
print("Error 3: Extra semicolon in whil;e")
print(f"  → Report as: Line 11, Column {lines[10].find(';') + 1}")
print(f"  → Fix: delete ''")
