import urllib.request
import json
import re
from html.parser import HTMLParser

class MLStripper(HTMLParser):
    def __init__(self):
        super().__init__()
        self.reset()
        self.strict = False
        self.convert_charrefs = True
        self.text = []

    def handle_data(self, d):
        self.text.append(d)

    def get_data(self):
        return ''.join(self.text)

def strip_tags(html):
    s = MLStripper()
    s.feed(html)
    return s.get_data()

req = urllib.request.Request('https://grok.com/share/c2hhcmQtNA_1254a6dc-01c6-4403-bc54-e5d4b376b05c', headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})
html = urllib.request.urlopen(req).read().decode('utf-8')

# Let's search for json objects or script tags containing post/message data
scripts = re.findall(r'<script[^>]*>(.*?)</script>', html, re.DOTALL)
print(f"Found {len(scripts)} scripts")

for i, script in enumerate(scripts):
    if 'message' in script or 'content' in script or 'prompt' in script or 'grok' in script.lower():
        print(f"Script {i} length: {len(script)}")
        if len(script) < 50000:
            print(script[:1000])

# Also check for __NEXT_DATA__
match = re.search(r'id=\"__NEXT_DATA__\"[^>]*>(.*?)</script>', html, re.DOTALL)
if match:
    try:
        ndata = json.loads(match.group(1))
        print("Found __NEXT_DATA__ keys:", list(ndata.keys()))
        with open('grok_next_data.json', 'w', encoding='utf-8') as f:
            json.dump(ndata, f, ensure_ascii=False, indent=2)
        print("Saved grok_next_data.json")
    except Exception as e:
        print("Error parsing __NEXT_DATA__:", e)
else:
    print("__NEXT_DATA__ not found by regex")
