from io import BytesIO
import zipfile

import pytest
from docx import Document
from pypdf import PdfWriter

from backend.services.resume_extraction import extract_resume_text


def test_extract_resume_text_from_docx():
    buffer = BytesIO()
    document = Document()
    document.add_paragraph("Built SQL reports using Python.")
    document.add_paragraph("Presented findings to a student team.")
    document.save(buffer)

    text = extract_resume_text("resume.docx", buffer.getvalue())

    assert "Built SQL reports using Python." in text
    assert "Presented findings to a student team." in text


@pytest.mark.parametrize("filename", ["resume.txt", "resume.exe"])
def test_extract_resume_text_rejects_unsupported_file(filename):
    with pytest.raises(ValueError, match="Unsupported"):
        extract_resume_text(filename, b"plain text")


@pytest.mark.parametrize(
    ("filename", "content"),
    [
        ("resume.exe", b"%PDF-1.7\n"),
        ("resume.pdf", b"not a pdf"),
        ("resume.docx", b"PK\x03\x04not-a-document"),
    ],
)
def test_extract_resume_text_rejects_files_without_matching_content(filename, content):
    with pytest.raises(ValueError, match="PDF or DOCX|PDF|DOCX"):
        extract_resume_text(filename, content)


def test_extract_resume_text_rejects_empty_docx():
    buffer = BytesIO()
    Document().save(buffer)

    with pytest.raises(ValueError, match="No extractable text"):
        extract_resume_text("resume.docx", buffer.getvalue())


def test_extract_resume_text_rejects_blank_pdf():
    buffer = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=300, height=300)
    writer.write(buffer)

    with pytest.raises(ValueError, match="Scanned|No extractable text"):
        extract_resume_text("resume.pdf", buffer.getvalue())


def test_extract_resume_text_rejects_corrupt_pdf():
    with pytest.raises(ValueError, match="Corrupt"):
        extract_resume_text("resume.pdf", b"%PDF-1.7\nbroken")


def test_extract_resume_text_rejects_password_protected_pdf():
    buffer = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=300, height=300)
    writer.encrypt("secret")
    writer.write(buffer)

    with pytest.raises(ValueError, match="password"):
        extract_resume_text("resume.pdf", buffer.getvalue())


def test_extract_resume_text_rejects_too_many_pdf_pages():
    buffer = BytesIO()
    writer = PdfWriter()
    for _ in range(101):
        writer.add_blank_page(width=300, height=300)
    writer.write(buffer)

    with pytest.raises(ValueError, match="Too many PDF pages"):
        extract_resume_text("resume.pdf", buffer.getvalue())


def test_extract_resume_text_rejects_docx_decompression_bomb():
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", "x" * (64 * 1024 * 1024 + 1))

    with pytest.raises(ValueError, match="expanded size|too large"):
        extract_resume_text("resume.docx", buffer.getvalue())
