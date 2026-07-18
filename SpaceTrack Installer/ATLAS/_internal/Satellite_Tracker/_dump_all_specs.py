from pypdf import PdfReader
PDF = r'C:\Users\TEMP.AI-4\Desktop\08052026\Reference Book  May_2026_P2.pdf'
reader = PdfReader(PDF)
print(f'Total pages: {len(reader.pages)}')
# print all pages to find satellite specs
for i, page in enumerate(reader.pages):
    text = page.extract_text() or ''
    if 'Satellite Name' in text and 'Spatial Resolution' in text:
        print(f'=== PAGE {i+1} ===')
        print(text[:2500])
        print()
