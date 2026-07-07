"""
parser.py — Convert .doc/.docx/.pdf files to text and split into sections.

Supported formats:
  - .doc / .docx : text extracted via LibreOffice
                   (embedded images sent to Claude Vision if detected)
  - .pdf         : text-based PDFs via pdfplumber
                   scanned PDFs auto-detected and sent to Claude Vision

Dependencies:
  pip install pdfplumber pymupdf anthropic
"""

import base64
import os
import re
import subprocess
import zipfile
from pathlib import Path

# Minimum average characters per page to consider a PDF text-based.
# Below this threshold the PDF is treated as scanned.
SCANNED_THRESHOLD_CHARS_PER_PAGE = 100


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def doc_to_text(doc_path: str) -> str:
    """Convert a document file to plain text.

    Routing:
      .doc/.docx  → LibreOffice  (+ Claude Vision for embedded images)
      .pdf        → pdfplumber   (+ Claude Vision if scanned)

    Raises RuntimeError for unsupported file types or conversion failures.
    """
    doc_path = Path(doc_path)
    suffix = doc_path.suffix.lower()

    if suffix == ".pdf":
        return _pdf_to_text(doc_path)
    elif suffix in (".doc", ".docx"):
        return _doc_to_text(doc_path)
    else:
        raise RuntimeError(
            f"Unsupported file type: {suffix}. Supported: .doc, .docx, .pdf"
        )


def split_sections(text: str) -> dict:
    """Split document text into named sections.

    Returns a dict like:
      {"header": "...", "equipment": "...", "materials": "...", "procedure": "..."}
    """
    patterns = {
        "equipment": r"(?i)^(equipment|apparatus|instruments?)(\s|$)",
        "materials":  r"(?i)^(materials?|reagents?|chemicals?|supplies)(\s|$)",
        "procedure":  r"(?i)^(procedure|method|steps?|instructions?)(\s|$)",
        "safety":     r"(?i)^(safety|hazards?|precautions?|warnings?)(\s|$)",
        "references": r"(?i)^(references?|bibliography)(\s|$)",
    }

    sections: dict[str, list[str]] = {}
    current_section = "header"
    sections[current_section] = []

    for line in text.split("\n"):
        matched = False
        for section_name, pattern in patterns.items():
            if re.match(pattern, line.strip()):
                current_section = section_name
                sections.setdefault(current_section, [])
                matched = True
                break
        if not matched:
            sections.setdefault(current_section, []).append(line)

    return {k: "\n".join(v).strip() for k, v in sections.items()}


# ---------------------------------------------------------------------------
# .doc / .docx handling
# ---------------------------------------------------------------------------

def _get_libreoffice_cmd() -> str:
    """Return the LibreOffice executable path for the current OS."""
    import platform
    if platform.system() == "Windows":
        return r"C:\Program Files\LibreOffice\program\soffice.exe"
    return "libreoffice"  # Linux/macOS: assumed to be on PATH


def _doc_to_text(doc_path: Path) -> str:
    """Convert .doc/.docx to plain text via LibreOffice.

    For .docx files, also extracts any embedded images and appends
    Claude Vision text so image-based content is not lost.
    """
    output_dir = doc_path.parent

    result = subprocess.run(
        [
            _get_libreoffice_cmd(), "--headless", "--convert-to", "txt:Text",
            "--outdir", str(output_dir), str(doc_path),
        ],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"LibreOffice conversion failed: {result.stderr}")

    txt_path = output_dir / (doc_path.stem + ".txt")
    text = txt_path.read_text(encoding="utf-8", errors="ignore")

    # For .docx (which is a zip), also process embedded images via Vision
    if doc_path.suffix.lower() == ".docx":
        image_texts = _extract_docx_images_via_vision(doc_path)
        if image_texts:
            text += "\n\n[EXTRACTED FROM EMBEDDED IMAGES]\n" + "\n\n".join(image_texts)

    return text


def _extract_docx_images_via_vision(docx_path: Path) -> list[str]:
    """Unzip a .docx and send any embedded images to Claude Vision.

    Returns a list of extracted text strings (one per image).
    Silently skips images that fail.
    """
    extracted = []
    try:
        with zipfile.ZipFile(docx_path, "r") as z:
            image_files = [
                f for f in z.namelist()
                if f.startswith("word/media/")
                and f.lower().endswith((".png", ".jpg", ".jpeg", ".tiff", ".bmp"))
            ]
            for img_name in image_files:
                img_bytes = z.read(img_name)
                suffix = Path(img_name).suffix.lower().lstrip(".")
                media_type = "image/jpeg" if suffix in ("jpg", "jpeg") else f"image/{suffix}"
                text = _vision_extract_text(img_bytes, media_type, source=img_name)
                if text.strip():
                    extracted.append(f"[Image: {Path(img_name).name}]\n{text}")
    except Exception as e:
        print(f"Warning: could not extract images from {docx_path.name}: {e}")
    return extracted


# ---------------------------------------------------------------------------
# PDF handling
# ---------------------------------------------------------------------------

def _pdf_to_text(pdf_path: Path) -> str:
    """Extract text from a PDF.

    1. Try pdfplumber for text-based PDFs.
    2. If extracted text is too sparse (scanned PDF), fall back to
       Claude Vision on each page image rendered by pymupdf.
    """
    try:
        import pdfplumber
    except ImportError:
        raise RuntimeError("pdfplumber is not installed. Run: pip install pdfplumber")

    pages_text: list[str] = []
    with pdfplumber.open(pdf_path) as pdf:
        total_pages = len(pdf.pages)
        for page in pdf.pages:
            pages_text.append(page.extract_text() or "")

    total_chars = sum(len(t) for t in pages_text)
    avg_chars = total_chars / max(total_pages, 1)

    if avg_chars >= SCANNED_THRESHOLD_CHARS_PER_PAGE:
        # Text-based PDF — good to go
        return "\n\n".join(t for t in pages_text if t)

    # Scanned PDF — render pages as images and use Claude Vision
    print(
        f"  → '{pdf_path.name}' appears to be a scanned PDF "
        f"(avg {avg_chars:.0f} chars/page). Using Claude Vision..."
    )
    return _scanned_pdf_to_text(pdf_path)


def _scanned_pdf_to_text(pdf_path: Path) -> str:
    """Render each PDF page as an image and extract text via Claude Vision."""
    try:
        import fitz  # pymupdf
    except ImportError:
        raise RuntimeError("pymupdf is not installed. Run: pip install pymupdf")

    doc = fitz.open(str(pdf_path))
    extracted_pages: list[str] = []

    for page_num, page in enumerate(doc, start=1):
        print(f"  → Processing page {page_num}/{len(doc)} with Claude Vision...")
        mat = fitz.Matrix(2.0, 2.0)  # 2x zoom → ~150 DPI, good balance of quality/cost
        pix = page.get_pixmap(matrix=mat)
        img_bytes = pix.tobytes("png")
        text = _vision_extract_text(img_bytes, "image/png", source=f"page {page_num}")
        if text.strip():
            extracted_pages.append(f"[Page {page_num}]\n{text}")

    doc.close()

    if not extracted_pages:
        raise RuntimeError(f"Claude Vision returned no text for '{pdf_path.name}'.")

    return "\n\n".join(extracted_pages)


# ---------------------------------------------------------------------------
# Claude Vision helper
# ---------------------------------------------------------------------------

def _vision_extract_text(image_bytes: bytes, media_type: str, source: str = "") -> str:
    """Send an image to Claude Vision and return the extracted text."""
    try:
        from anthropic import Anthropic
    except ImportError:
        raise RuntimeError("anthropic is not installed. Run: pip install anthropic")

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY environment variable is not set.")

    client = Anthropic(api_key=api_key)
    b64 = base64.standard_b64encode(image_bytes).decode("utf-8")

    message = client.messages.create(
        model="claude-haiku-4-5-20251001",   # cheapest vision model — sufficient for OCR
        max_tokens=2048,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": media_type,
                            "data": b64,
                        },
                    },
                    {
                        "type": "text",
                        "text": (
                            "This is a page from a pharmaceutical method document. "
                            "Extract ALL text exactly as it appears, preserving structure. "
                            "Include table contents, headers, labels, and any values. "
                            "Return only the extracted text, no commentary."
                        ),
                    },
                ],
            }
        ],
    )
    return message.content[0].text


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python parser.py <path_to_doc_or_pdf>")
        sys.exit(1)

    text = doc_to_text(sys.argv[1])
    sections = split_sections(text)
    for name, content in sections.items():
        print(f"\n=== {name.upper()} ===")
        print(content[:500])
