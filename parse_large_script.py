import urllib.request
import re
import json

req = urllib.request.Request('https://grok.com/share/c2hhcmQtNA_1254a6dc-01c6-4403-bc54-e5d4b376b05c', headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})
html = urllib.request.urlopen(req).read().decode('utf-8')

scripts = re.findall(r'<script[^>]*>(.*?)</script>', html, re.DOTALL)
for i, s in enumerate(scripts):
    if len(s) > 50000:
        print(f"Large script {i}: {len(s)}")
        # Let's write it to a file and parse
        with open(f'script_{i}.js', 'w', encoding='utf-8') as f:
            f.write(s)
        # Search for message texts or JSON inside it
        matches = re.findall(r'\"message\"[:\s]*\"([^\"]{10,200})\"', s)
        print(f"Found {len(matches)} message matches")
        for m in matches[:10]:
            print(" -", m)
