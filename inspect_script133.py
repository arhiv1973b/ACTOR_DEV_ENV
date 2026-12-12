import re
import json

with open('script_133.js', 'r', encoding='utf-8') as f:
    content = f.read()

# Search for any strings in quotes (Russian or English) or JSON-like structures
# Let's find all string literals
strings = re.findall(r'\"([^\"]{5,500})\"', content)
print(f"Total strings found: {len(strings)}")

# Filter for strings containing cyrillic or interesting legal words
interesting = []
for s in strings:
    if re.search(r'[а-яА-ЯёЁ]', s) or any(w in s.lower() for w in ['evolution', 'right', 'law', 'cogens', 'justice', 'prav']):
        interesting.append(s)

print(f"Interesting strings: {len(interesting)}")
for s in interesting[:50]:
    print("->", s)
