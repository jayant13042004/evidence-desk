import csv, io, os, zipfile
from pathlib import Path
from docx import Document
from pypdf import PdfReader


def sections(name, data):
    ext = Path(name).suffix.lower()
    stream = io.BytesIO(data)
    if ext == ".pdf" and data.startswith(b"%PDF"):
        pages = PdfReader(stream).pages
        for i, page in enumerate(pages, 1):
            text = page.extract_text() or ""
            if not text.strip():
                raise ValueError(f"Page {i} has no text. Scans require OCR.")
            yield f"page {i}", text
    elif ext == ".docx":
        with zipfile.ZipFile(stream) as archive:
            if sum(x.file_size for x in archive.infolist()) > 30_000_000:
                raise ValueError("Expanded file too large")
        doc = Document(stream)
        for i, p in enumerate(doc.paragraphs, 1):
            yield f"paragraph {i}", p.text
        for i, t in enumerate(doc.tables, 1):
            for j, row in enumerate(t.rows, 1):
                yield f"table {i} row {j}", " | ".join(c.text for c in row.cells)
    elif ext in (".txt", ".csv") and b"\0" not in data:
        text = data.decode("utf-8-sig")
        if ext == ".txt":
            for i, p in enumerate(text.replace("\r\n", "\n").split("\n\n"), 1):
                yield f"section {i}", p
        else:
            rows = csv.reader(io.StringIO(text), strict=True)
            header = next(rows)
            for i, row in enumerate(rows, 2):
                yield f"row {i}", " | ".join(
                    f"{h}: {v}" for h, v in zip(header, row, strict=True)
                )
    else:
        raise ValueError("Expected PDF, DOCX, UTF-8 TXT or CSV")


def chunks(
    name,
    data,
    size=int(os.getenv("CHUNK_WORDS", 140)),
    overlap=int(os.getenv("OVERLAP", 25)),
):
    if not 0 <= overlap < size:
        raise ValueError("Invalid overlap")
    out = []
    for location, text in sections(name, data):
        words = text.split()
        for start in range(0, len(words), size - overlap):
            out.append(
                dict(location=location, text=" ".join(words[start : start + size]))
            )
            if len(out) > 2000:
                raise ValueError("Split file into smaller documents")
            if start + size >= len(words):
                break
    if not out:
        raise ValueError("No usable text. Scans require OCR.")
    return out
