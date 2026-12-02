"""Extract unverified résumé text from an in-memory upload."""

import logging
from io import BytesIO
from pathlib import Path

from docx import Document
from pypdf import PdfReader

MAX_RESUME_MB = 5

# PDF parser diagnostics can include fragments of the uploaded document.
logging.getLogger("pypdf").setLevel(logging.CRITICAL + 1)


class ResumeReadError(ValueError):
    """A safe, user-facing upload error."""


def extract_resume_text(filename, content):
    extension = Path(filename).suffix.lower()
    if extension not in {".pdf", ".docx"}:
        raise ResumeReadError("Choose a PDF or DOCX résumé.")
    if len(content) > MAX_RESUME_MB * 1024 * 1024:
        raise ResumeReadError(f"Choose a résumé that is {MAX_RESUME_MB} MB or smaller.")

    try:
        source = BytesIO(content)
        if extension == ".pdf":
            reader = PdfReader(source)
            if reader.is_encrypted:
                raise ResumeReadError("Choose a PDF without password protection.")
            sections = [page.extract_text() for page in reader.pages]
        else:
            document = Document(source)
            sections = [paragraph.text for paragraph in document.paragraphs]
            sections.extend(
                cell.text for table in document.tables for row in table.rows for cell in row.cells
            )
    except ResumeReadError:
        raise
    except Exception:
        # Parser exceptions may contain text from the file.
        raise ResumeReadError("We couldn’t read this résumé. Try another PDF or DOCX.") from None

    text = "\n".join(section.strip() for section in sections if section and section.strip())
    if not text:
        raise ResumeReadError("This résumé has no readable text. Try a text-based PDF or DOCX.")
    return text
