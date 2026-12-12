import re

with open('script_133.js', 'r', encoding='utf-8') as f:
    content = f.read()

urls = re.findall(r'https?://[^\s\"\'<>]+', content)
print("URLs found:", len(urls))
for u in set(urls):
    if 'api' in u or 'share' in u or 'grok' in u:
        print(" -", u)
