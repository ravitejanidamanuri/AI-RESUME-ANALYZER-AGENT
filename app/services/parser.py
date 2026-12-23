"""Document parsing service for PDF and DOCX resumes."""

import io
import re
from typing import Any, Dict, List, Tuple

from docx import Document
from pypdf import PdfReader


class ResumeParseError(ValueError):
    """Raised when an uploaded resume cannot be parsed or is empty."""


EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s.\-]?)?(?:\(?\d{3}\)?[\s.\-]?)\d{3}[\s.\-]?\d{4}")
URL_RE = re.compile(r"(?:https?://)?(?:www\.)?(?:linkedin\.com/in/[^\s,|]+|github\.com/[^\s,|]+|[a-zA-Z0-9\-]+\.[a-zA-Z]{2,}/[^\s,|]*)")

SECTION_PATTERNS = {
    "Summary / Objective": re.compile(r"^\s*(?:professional\s+)?(?:summary|profile|objective|about\s+me)\s*:?\s*$", re.I),
    "Experience": re.compile(r"^\s*(?:work\s+|professional\s+)?(?:experience|employment(?:\s+history)?|career\s+history)\s*:?\s*$", re.I),
    "Education": re.compile(r"^\s*(?:education|academic\s+background|qualifications)\s*:?\s*$", re.I),
    "Skills": re.compile(r"^\s*(?:technical\s+|core\s+)?(?:skills|competencies|technologies|tech\s+stack)\s*:?\s*$", re.I),
    "Projects": re.compile(r"^\s*(?:key\s+|selected\s+|academic\s+)?projects\s*:?\s*$", re.I),
    "Certifications": re.compile(r"^\s*(?:certifications?|licenses?(?:\s+&\s+certifications?)?|credentials)\s*:?\s*$", re.I),
    "Awards / Achievements": re.compile(r"^\s*(?:awards?|honors?|achievements?)\s*:?\s*$", re.I),
}


def extract_text_from_pdf(file_bytes: bytes) -> Tuple[str, int]:
    """Extract text and page count from a PDF byte stream."""
    try:
        reader = PdfReader(io.BytesIO(file_bytes))
    except Exception as exc:
        raise ResumeParseError(f"Could not read PDF file: {exc}") from exc

    pages_text: List[str] = []
    for page in reader.pages:
        try:
            text = page.extract_text() or ""
        except Exception:
            text = ""
        if text.strip():
            pages_text.append(text.strip())

    full_text = "\n\n".join(pages_text).strip()
    if not full_text:
        raise ResumeParseError(
            "No extractable text was found in this PDF. If it is a scanned image PDF, please upload a text-based PDF or DOCX."
        )
    return full_text, max(len(reader.pages), 1)


def extract_text_from_docx(file_bytes: bytes) -> Tuple[str, int]:
    """Extract text from paragraphs and tables in a DOCX byte stream."""
    try:
        doc = Document(io.BytesIO(file_bytes))
    except Exception as exc:
        raise ResumeParseError(f"Could not read DOCX file: {exc}") from exc

    blocks: List[str] = []
    for para in doc.paragraphs:
        text = para.text.strip()
        if text:
            blocks.append(text)

    for table in doc.tables:
        for row in table.rows:
            row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if row_cells:
                # Deduplicate adjacent merged cells
                deduped: List[str] = []
                for cell in row_cells:
                    if not deduped or deduped[-1] != cell:
                        deduped.append(cell)
                blocks.append(" | ".join(deduped))

    full_text = "\n".join(blocks).strip()
    if not full_text:
        raise ResumeParseError("The uploaded DOCX file appears to be empty.")

    # Approximate page count (~450 words per page)
    word_count = len(full_text.split())
    approx_pages = max(1, (word_count + 449) // 450)
    return full_text, approx_pages


def extract_resume_metadata(text: str) -> Dict[str, Any]:
    """Extract contact details, links, detected sections, and structural stats."""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    candidate_name = ""
    for line in lines[:5]:
        if (
            not EMAIL_RE.search(line)
            and not PHONE_RE.search(line)
            and "http" not in line.lower()
            and len(line.split()) <= 5
            and len(line) <= 60
        ):
            candidate_name = line
            break

    emails = sorted(set(EMAIL_RE.findall(text)))
    phones = sorted(set(PHONE_RE.findall(text)))
    links = sorted(set(URL_RE.findall(text)))

    sections_detected: List[str] = []
    for line in lines:
        cleaned = re.sub(r"[|_=\-•*]+", " ", line).strip()
        for section_name, pattern in SECTION_PATTERNS.items():
            if pattern.match(cleaned) and section_name not in sections_detected:
                sections_detected.append(section_name)

    bullet_lines = sum(
        1 for line in lines if re.match(r"^(?:[-•*▪◦‣]|\d+\.)\s+", line)
    )
    words = text.split()

    return {
        "candidate_name": candidate_name or "Candidate",
        "emails": emails,
        "phones": phones,
        "links": links,
        "sections_detected": sections_detected,
        "bullet_count": bullet_lines,
        "line_count": len(lines),
        "word_count": len(words),
        "char_count": len(text),
    }


def parse_resume_file(filename: str, file_bytes: bytes) -> Dict[str, Any]:
    """Validate and parse a PDF or DOCX resume into text and metadata."""
    if not filename:
        raise ResumeParseError("Missing filename.")

    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in {"pdf", "docx"}:
        raise ResumeParseError("Unsupported file format. Please upload a PDF or DOCX file.")

    if not file_bytes:
        raise ResumeParseError("Uploaded file is empty.")

    if ext == "pdf":
        text, page_count = extract_text_from_pdf(file_bytes)
    else:
        text, page_count = extract_text_from_docx(file_bytes)

    metadata = extract_resume_metadata(text)
    return {
        "file_type": ext,
        "file_size": len(file_bytes),
        "extracted_text": text,
        "word_count": metadata["word_count"],
        "char_count": metadata["char_count"],
        "page_count": page_count,
        "metadata": metadata,
    }
