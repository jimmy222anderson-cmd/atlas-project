"""Read the Reference Book PDF and extract all satellite entries."""
from pypdf import PdfReader
import re

PDF = r"C:\Users\TEMP.AI-4\Desktop\08052026\Reference Book  May_2026_P2.pdf"

reader = PdfReader(PDF)
print(f"Total pages: {len(reader.pages)}")
print()

# Print first 15 pages to understand structure
for i, page in enumerate(reader.pages[:15]):
    text = page.extract_text() or ""
    if text.strip():
        print(f"{'='*60}")
        print(f"PAGE {i+1}")
        print('='*60)
        print(text[:3000])
        print()
