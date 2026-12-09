from io import BytesIO
import zipfile

from docx import Document
from pypdf import PdfReader
from pypdf.errors import FileNotDecryptedError, PdfReadError, PdfStreamError

from backend.utils.text_cleaning import clean_job_description

MAX_PDF_PAGES = 100
MAX_DOCX_EXPANDED_BYTES = 64 * 1024 * 1024


def extract_resume_text(filename: str, content: bytes) -> str:
    lower_filename = (filename or "").lower()
    if lower_filename.endswith(".pdf"):
        if not content.startswith(b"%PDF-"):
            raise ValueError("Invalid PDF file. Upload a valid PDF resume.")
        try:
            reader = PdfReader(BytesIO(content))
            if reader.is_encrypted:
                raise ValueError("This PDF is password-protected. Upload an unlocked PDF.")
            if len(reader.pages) > MAX_PDF_PAGES:
                raise ValueError("Too many PDF pages. Upload a resume with 100 pages or fewer.")
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        except ValueError:
            raise
        except (PdfReadError, PdfStreamError, FileNotDecryptedError) as exc:
            raise ValueError("Corrupt PDF file. Upload a readable PDF resume.") from exc
    elif lower_filename.endswith(".docx"):
        if not content.startswith(b"PK"):
            raise ValueError("Invalid DOCX file. Upload a valid DOCX resume.")
        try:
            with zipfile.ZipFile(BytesIO(content), "r") as archive:
                if "word/document.xml" not in archive.namelist():
                    raise ValueError("Invalid DOCX file. Upload a valid DOCX resume.")
                expanded_size = sum(entry.file_size for entry in archive.infolist())
                if expanded_size > MAX_DOCX_EXPANDED_BYTES:
                    raise ValueError("DOCX expanded size is too large. Upload a smaller resume.")
        except zipfile.BadZipFile as exc:
            raise ValueError("Invalid DOCX file. Upload a valid DOCX resume.") from exc
        document = Document(BytesIO(content))
        text = "\n".join(
            paragraph.text
            for paragraph in document.paragraphs
            if paragraph.text
        )
    else:
        raise ValueError("Unsupported resume file type. Upload a PDF or DOCX.")
    cleaned = clean_job_description(text)
    if not cleaned:
        if lower_filename.endswith(".pdf"):
            raise ValueError("Scanned PDF or PDF with no extractable text. OCR is not supported.")
        raise ValueError("No extractable text found in the DOCX resume.")
    return cleaned
