from PyPDF2 import PdfReader

class Parser:
    # extract text from pdf file
    @staticmethod
    def process_pdf(pdf: bytes):
        reader = PdfReader(pdf)
        text = ""
        for page in reader.pages:
            text += page.extract_text()
        return text
