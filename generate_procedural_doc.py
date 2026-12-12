#!/usr/bin/env python3
"""
Convert CASE-MACHERET-1997-2026_Procedural_Annex.md to a professional HTML document ready for court submission.
"""

from pathlib import Path
import markdown

md_path = Path("CASE-MACHERET-1997-2026_Procedural_Annex.md")
html_path = Path("CASE-MACHERET-1997-2026_Procedural_Annex.html")

if not md_path.exists():
    print(f"Error: {md_path} not found.")
    exit(1)

md_content = md_path.read_text(encoding="utf-8")
html_body = markdown.markdown(md_content, extensions=["tables", "fenced_code"])

html_template = f"""<!DOCTYPE html>
<html lang="ro">
<head>
    <meta charset="UTF-8">
    <title>Anexă la Demersul / Cererea în Contencios Administratif - Dosar nr. 3-2917/2026</title>
    <style>
        body {{
            font-family: "Times New Roman", Times, serif, Arial, sans-serif;
            font-size: 14pt;
            line-height: 1.5;
            color: #000;
            max-width: 900px;
            margin: 40px auto;
            padding: 20px;
        }}
        h1, h2, h3 {{
            text-align: center;
            color: #111;
        }}
        h1 {{ font-size: 16pt; margin-bottom: 5px; }}
        h2 {{ font-size: 15pt; margin-bottom: 5px; }}
        h3 {{ font-size: 14pt; margin-bottom: 15px; }}
        hr {{
            border: none;
            border-top: 1px solid #333;
            margin: 20px 0;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 20px;
            margin-bottom: 20px;
            font-size: 12pt;
        }}
        th, td {{
            border: 1px solid #333;
            padding: 8px 10px;
            vertical-align: top;
            text-align: left;
        }}
        th {{
            background-color: #f2f2f2;
            text-align: center;
        }}
        tr:nth-child(even) {{
            background-color: #fcfcfc;
        }}
        .tech-note {{
            background-color: #f8f9fa;
            border: 1px solid #ccc;
            padding: 15px;
            margin-top: 30px;
            font-size: 11pt;
        }}
    </style>
</head>
<body>
{html_body}
</body>
</html>
"""

html_path.write_text(html_template, encoding="utf-8")
print(f"[+] HTML court document generated successfully: {html_path.resolve()}")
