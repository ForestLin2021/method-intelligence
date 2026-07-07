"""
extractor.py — LLM-based extraction with Pydantic validation and retry logic.
"""

import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from anthropic import Anthropic
from schemas.method_schema import MethodDocument

client = Anthropic()
MAX_RETRIES = 3


EXTRACTION_PROMPT = """You are extracting structured data from a pharmaceutical method document.

Given the following document sections, return a valid JSON object matching this schema exactly:
- documentTitle: string
- documentNumber: string or null
- version: string or null
- equipmentRequirements: array of {{name, specification, quantity}}
- materialRequirements: array of {{name, quantity, unit, specification}}
- steps: array of {{stepNumber, description, notes}}
- safetyNotes: string or null
- references: array of strings

IMPORTANT — all field values must be strings (or null), never numbers:
- quantity must be a string e.g. "1", "30", "2" — NOT an integer
- stepNumber must be a string e.g. "1", "3.1", "3.2" — NOT an integer
- unit must be a string e.g. "mL", "g" — NOT a number

Document content:
{document_text}

Return ONLY valid JSON. No markdown, no explanation."""


def extract(document_text: str) -> MethodDocument:
    """Extract structured data from document text using LLM + Pydantic validation."""

    for attempt in range(1, MAX_RETRIES + 1):
        print(f"Extraction attempt {attempt}/{MAX_RETRIES}...")

        message = client.messages.create(
            model="claude-opus-4-8",
            max_tokens=4096,
            messages=[
                {
                    "role": "user",
                    "content": EXTRACTION_PROMPT.format(document_text=document_text)
                }
            ]
        )

        raw = message.content[0].text.strip()

        try:
            data = json.loads(raw)
            validated = MethodDocument(**data)
            print("Extraction successful.")
            return validated
        except (json.JSONDecodeError, Exception) as e:
            print(f"Attempt {attempt} failed: {e}")
            if attempt == MAX_RETRIES:
                raise RuntimeError(f"Extraction failed after {MAX_RETRIES} attempts: {e}")

    raise RuntimeError("Unexpected extraction failure")


if __name__ == "__main__":
    import sys
    from parser import doc_to_text, split_sections

    if len(sys.argv) < 2:
        print("Usage: python extractor.py <path_to_doc>")
        sys.exit(1)

    input_path = Path(sys.argv[1])
    text = doc_to_text(str(input_path))
    sections = split_sections(text)
    full_text = "\n\n".join(f"[{k.upper()}]\n{v}" for k, v in sections.items())

    result = extract(full_text)
    output = json.dumps(result.model_dump(), indent=2)
    print(output)

    # Save to data/outputs/
    output_dir = input_path.parent.parent / "outputs"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / (input_path.stem + ".json")
    output_path.write_text(output, encoding="utf-8")
    print(f"\nSaved to: {output_path}")
