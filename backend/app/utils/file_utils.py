"""
Extract raw text from uploaded script files (.docx, .pdf, .txt/.fountain).
"""
import io
import docx
import fitz  # PyMuPDF


def extract_text_from_docx(file_bytes: bytes) -> str:
    document = docx.Document(io.BytesIO(file_bytes))
    parts = [p.text for p in document.paragraphs]
    return "\n".join(parts)


def extract_text_from_pdf(file_bytes: bytes) -> str:
    text_parts = []
    with fitz.open(stream=file_bytes, filetype="pdf") as pdf:
        for page in pdf:
            text_parts.append(page.get_text())
    return "\n".join(text_parts)


def extract_text(filename: str, file_bytes: bytes) -> str:
    lower = filename.lower()
    if lower.endswith(".docx"):
        return extract_text_from_docx(file_bytes)
    if lower.endswith(".pdf"):
        return extract_text_from_pdf(file_bytes)
    # Fallback: treat as plain text (.txt, .fountain, .fdx-as-text, etc.)
    return file_bytes.decode("utf-8", errors="ignore")
