"""
parser.py — Convert .doc files to text and split into sections.
"""

import subprocess
import re
from pathlib import Path


def doc_to_text(doc_path: str) -> str:
    """Convert .doc file to plain text using LibreOffice."""
    doc_path = Path(doc_path)
    output_dir = doc_path.parent

    result = subprocess.run(
        ["libreoffice", "--headless", "--convert-to", "txt:Text", "--outdir", str(output_dir), str(doc_path)],
        capture_output=True, text=True
    )
    if result.returncode != 0:
        raise RuntimeError(f"LibreOffice conversion failed: {result.stderr}")

    txt_path = output_dir / (doc_path.stem + ".txt")
    return txt_path.read_text(encoding="utf-8", errors="ignore")


def split_sections(text: str) -> dict:
    """
    Split document text into named sections.
    Returns a dict like: {"equipment": "...", "materials": "...", "procedure": "..."}
    """
    sections = {}

    # Common section headers in pharmaceutical method docs
    patterns = {
        "equipment": r"(?i)(equipment|apparatus|instruments?)",
        "materials": r"(?i)(materials?|reagents?|chemicals?|supplies)",
        "procedure": r"(?i)(procedure|method|steps?|instructions?)",
        "safety": r"(?i)(safety|hazards?|precautions?|warnings?)",
        "references": r"(?i)(references?|bibliography)",
    }

    lines = text.split("\n")
    current_section = "header"
    sections[current_section] = []

    for line in lines:
        matched = False
        for section_name, pattern in patterns.items():
            if re.match(pattern, line.strip()):
                current_section = section_name
                sections[current_section] = []
                matched = True
                break
        if not matched:
            sections.setdefault(current_section, []).append(line)

    # Join lines back into strings
    return {k: "\n".join(v).strip() for k, v in sections.items()}


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python parser.py <path_to_doc>")
        sys.exit(1)

    text = doc_to_text(sys.argv[1])
    sections = split_sections(text)
    for name, content in sections.items():
        print(f"\n=== {name.upper()} ===")
        print(content[:300])  # preview first 300 chars
