"""Extract page and section aware chunks from supported documents."""

import io
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path

from docx import Document as DocxDocument
from docx.table import Table
from pypdf import PdfReader


SUPPORTED = {".pdf", ".docx", ".txt", ".md", ".markdown"}


@dataclass(frozen=True)
class Segment:
    text: str
    page_number: int | None
    section: str | None


def validate_file(filename: str, data: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix not in SUPPORTED:
        raise ValueError("Only PDF, DOCX, TXT, and Markdown files are supported")
    if not data:
        raise ValueError("The uploaded file is empty")
    if suffix == ".pdf" and not data.startswith(b"%PDF-"):
        raise ValueError("The PDF file signature is invalid")
    if suffix == ".docx":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                if "word/document.xml" not in archive.namelist():
                    raise ValueError("The DOCX file is invalid")
                if sum(member.file_size for member in archive.infolist()) > 40 * 1024 * 1024:
                    raise ValueError("The DOCX file expands beyond the processing limit")
        except zipfile.BadZipFile as exc:
            raise ValueError("The DOCX file is invalid") from exc
    if suffix in {".txt", ".md", ".markdown"}:
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("Text and Markdown files must use UTF-8") from exc
    return "md" if suffix == ".markdown" else suffix[1:]


NUMBERED_HEADING = re.compile(r"^\d+(?:\.\d+)*[.)]\s+[A-Z][^.!?]{2,85}$")


def likely_heading(line: str) -> bool:
    line = line.strip()
    return len(line.split()) <= 12 and bool(NUMBERED_HEADING.fullmatch(line) or
                                               (line.isupper() and line.replace(" ", "").isalpha()
                                                and len(line) >= 4))


def pdf_headings(page) -> set[str]:
    """Use PDF typography to distinguish headings from addresses and list items."""
    bold_fragments: set[str] = set()

    def collect(value, _cm, _tm, font, _size):
        if font and "bold" in str(font.get("/BaseFont", "")).lower():
            candidate = value.strip()
            if (candidate and "\n" not in candidate
                    and (candidate[0].isupper() or NUMBERED_HEADING.fullmatch(candidate))
                    and not candidate.endswith((":", ".", "!", "?", "”"))):
                bold_fragments.add(candidate)

    page.extract_text(visitor_text=collect)
    return bold_fragments


def text_segments(text: str, page_number: int | None, section: str | None = None,
                  heading_lines: set[str] | None = None) -> list[Segment]:
    segments = []
    body = []
    def flush():
        if body:
            segments.append(Segment("\n".join(body).strip(), page_number, section))
            body.clear()
    for raw in text.splitlines():
        line = raw.strip()
        is_heading = line in heading_lines if heading_lines is not None else likely_heading(line)
        if not line:
            flush()
        elif is_heading:
            flush()
            section = line
            body.append(raw.rstrip())
        else:
            body.append(raw.rstrip())
    flush()
    return [segment for segment in segments if segment.text]


def extract(data: bytes, file_type: str) -> list[Segment]:
    if file_type == "pdf":
        reader = PdfReader(io.BytesIO(data))
        segments = []
        section = None
        for page_number, page in enumerate(reader.pages, 1):
            page_text = page.extract_text() or ""
            headings = pdf_headings(page)
            lines = [line.strip() for line in page_text.splitlines()]
            heading_lines = {line for line in lines if line in headings and len(line.split()) <= 12}
            # Adjacent bold table-column labels are not section boundaries.
            for start in range(len(lines)):
                if start and lines[start - 1] in heading_lines:
                    continue
                end = start
                while end < len(lines) and lines[end] in heading_lines:
                    end += 1
                if end - start >= 3:
                    keep_first = bool(NUMBERED_HEADING.fullmatch(lines[start]))
                    heading_lines.difference_update(lines[start + int(keep_first):end])
            extracted = text_segments(page_text, page_number, section, heading_lines)
            segments.extend(extracted)
            if heading_lines:
                section = next((line.strip() for line in reversed(page_text.splitlines())
                                if line.strip() in heading_lines), section)
        return segments
    if file_type == "txt":
        return text_segments(data.decode("utf-8"), None)
    if file_type == "md":
        return markdown_segments(data.decode("utf-8"))
    document = DocxDocument(io.BytesIO(data))
    segments = []
    section = None
    for block in document.iter_inner_content():
        if isinstance(block, Table):
            for row in block.rows:
                value = " | ".join(cell.text.strip().replace("\n", " ") for cell in row.cells)
                if value.strip(" |"):
                    segments.append(Segment(value, None, section))
            continue
        value = block.text.strip()
        if not value:
            continue
        if block.style and block.style.name.lower().startswith("heading"):
            section = value
            segments.append(Segment(value, None, section))
        else:
            segments.append(Segment(value, None, section))
    return segments


def markdown_segments(text: str) -> list[Segment]:
    """Preserve Markdown code fences and tables while tracking heading paths."""
    result: list[Segment] = []
    body: list[str] = []
    headings: list[str] = []
    fence: str | None = None

    def flush():
        value = "\n".join(body).strip()
        if value:
            result.append(Segment(value, None, " / ".join(headings) or None))
        body.clear()

    for line in text.splitlines():
        stripped = line.lstrip()
        marker = re.match(r"^(`{3,}|~{3,})", stripped)
        if marker:
            token = marker.group(1)[0]
            if fence is None:
                fence = token
            elif fence == token:
                fence = None
            body.append(line)
            continue
        heading = re.match(r"^(#{1,6})\s+(.+?)\s*#*\s*$", stripped) if fence is None else None
        if heading:
            flush()
            level = len(heading.group(1))
            headings = headings[:level - 1] + [heading.group(2)]
        body.append(line)
    flush()
    return result


def chunks(segments: list[Segment], size: int, overlap: int) -> list[Segment]:
    result = []
    for segment in segments:
        # Every chunk stays within one original page and section.
        text = segment.text
        start = 0
        while start < len(text):
            end = min(start + size, len(text))
            if end < len(text):
                boundary = text.rfind(" ", start + size // 2, end)
                if boundary > start:
                    end = boundary
            part = text[start:end].strip()
            if part:
                result.append(Segment(part, segment.page_number, segment.section))
            if end == len(text):
                break
            start = max(start + 1, end - overlap)
    return result

