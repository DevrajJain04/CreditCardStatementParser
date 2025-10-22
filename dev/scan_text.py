import re
import pdfplumber

KEYS = [
    r"Fällig",
    r"Mindest",
    r"Zahlung",
    r"Gesamtbetrag",
    r"Zu zahlender",
    r"Rechnungsbetrag",
]


def main():
    with pdfplumber.open("deutsche.pdf") as pdf:
        text = "\n".join(page.extract_text() or "" for page in pdf.pages)
    lines = text.splitlines()
    for i, line in enumerate(lines, 1):
        if any(re.search(k, line, re.IGNORECASE) for k in KEYS):
            print(f"{i:04d}: {line}")


if __name__ == "__main__":
    main()
