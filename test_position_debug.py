"""Debug script to test position mapping for line 8 scenario."""

from utils.position_mapper import PositionMapper

# Simulate line 8 from the screenshot
# "        queue<int> q"
code = '[SPACE]' * 8 + 'queue<int>[SPACE]q[NEWLINE]\n'

mapper = PositionMapper(code)
clean = mapper.get_clean_code()

print('Clean code:', repr(clean))
print('Length:', len(clean))
print()

lines = clean.split('\n')
print('Line 1:', repr(lines[0]))
print('Line 1 length:', len(lines[0]))
print()

print('Character positions:')
for i, ch in enumerate(lines[0], 1):
    print(f'  Col {i}: {repr(ch)}')
print()

# Find where the standalone 'q' is (the variable name, not in 'queue')
q_col = lines[0].rindex('q') + 1  # rindex finds the LAST occurrence
print(f'Standalone q is at column {q_col}')
print(f'To insert AFTER q, use column {q_col + 1}')
print()

print(f'Keystroke count to column {q_col} (AT q):', mapper.get_keystroke_count(1, q_col))
print(f'Keystroke count to column {q_col + 1} (AFTER q):', mapper.get_keystroke_count(1, q_col + 1))
print()

# If GPT said column 29, what would that map to?
print(f'If GPT says column 29:')
print(f'  Keystroke count:', mapper.get_keystroke_count(1, 29))
