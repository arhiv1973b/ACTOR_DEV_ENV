import pypdf
import os

print("CWD:", os.getcwd())
pdf_path = r"actual\Cerere_Demers_Hodataistvo_Dosar_3_2917_2026.pdf"
out_path = r"actual\extracted_doc.txt"

reader = pypdf.PdfReader(pdf_path)
print("Pages:", len(reader.pages))
full_text = ""
for i, page in enumerate(reader.pages):
    t = page.extract_text()
    full_text += f"\n=== PAGE {i + 1} ===\n" + (t or "")

with open(out_path, "w", encoding="utf-8") as f:
    f.write(full_text)

print("Wrote to", os.path.abspath(out_path), "chars:", len(full_text))
