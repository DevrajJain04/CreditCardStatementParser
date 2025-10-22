import sys
import pdfplumber

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python dev/peek_pdf.py <pdf_path>")
        sys.exit(1)
    path = sys.argv[1]
    pages_text = []
    with pdfplumber.open(path) as pdf:
        for idx, page in enumerate(pdf.pages, start=1):
            txt = page.extract_text() or ""
            pages_text.append(f"\n\n--- PAGE {idx} ---\n" + txt)
    text = "".join(pages_text)
    print(text[:4000])
