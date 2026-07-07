# Method Intelligence

AI pipeline that converts pharmaceutical method documents into validated structured JSON using LLM-based extraction, Pydantic schema enforcement, and retry orchestration.

Supports `.doc`, `.docx`, and `.pdf` (including scanned PDFs via Claude Vision OCR).

## Architecture

```
.doc / .docx / .pdf
  ↓
Text extraction
  ├── .doc/.docx  → LibreOffice
  ├── .pdf (text) → pdfplumber
  └── .pdf (scan) → Claude Vision OCR (auto-detected)
  ↓
Embedded images in .docx → Claude Vision OCR
  ↓
Section splitting (regex)
  ↓
LLM extraction (Claude API) + structured prompt
  ↓
Pydantic schema validation
  ↓ fail → retry (up to 3x)
Output structured JSON → data/outputs/
```

## Project Structure

```
method-intelligence/
├── data/
│   ├── raw/           ← Input documents (.doc, .docx, .pdf) — not tracked in git
│   ├── ground_truth/  ← Reference JSONs for evaluation (pending)
│   └── outputs/       ← AI-generated JSON outputs
├── src/
│   ├── parser.py      ← Document → text → sections (+ Vision OCR fallback)
│   ├── extractor.py   ← LLM extraction + Pydantic validation + retry
│   ├── evaluator.py   ← Compare output vs ground truth
│   └── api.py         ← FastAPI endpoint
├── schemas/
│   └── method_schema.py  ← Pydantic models
└── README.md
```

## Setup

```bash
pip install pdfplumber pymupdf anthropic fastapi uvicorn pydantic
```

LibreOffice must be installed for `.doc`/`.docx` conversion:
- Windows: https://www.libreoffice.org/download/download-libreoffice/
- Linux: `sudo apt install libreoffice`

Set your Anthropic API key:
```bash
# Windows PowerShell (permanent)
[System.Environment]::SetEnvironmentVariable("ANTHROPIC_API_KEY", "sk-ant-...", "User")

# Linux/macOS
export ANTHROPIC_API_KEY=your_key_here
```

Or use [uv](https://docs.astral.sh/uv/):
```bash
uv add pdfplumber pymupdf anthropic fastapi uvicorn pydantic
uv run python src/extractor.py "data/raw/your_file.doc"
```

## Usage

**Run extraction:**
```bash
uv run python src/extractor.py "data/raw/Solution Preparation.doc"
uv run python src/extractor.py "data/raw/method.pdf"
```

Output is saved automatically to `data/outputs/<filename>.json`.

**Start API server:**
```bash
cd src
uvicorn api:app --reload
# POST /extract with a .doc/.docx/.pdf file
```

**Run evaluation** (requires ground truth JSONs in `data/ground_truth/`):
```bash
cd src
python evaluator.py ../data/outputs/result.json ../data/ground_truth/reference.json
```

## Sample Outputs

See `data/outputs/` for example extractions:
- `Solution Preparation.json` — simple `.doc`, single-section document
- `MSAT _methods_english.json` — complex `.docx`, 39 steps, equipment with IDs
- `21-M-006_Medium prep.json` — scanned French PDF, extracted via Claude Vision
- `Décongélation WCB_MSAT_Method.json` — scanned French PDF, cell thawing protocol

## Evaluation

Ground truth JSONs are not yet available. Once validated reference files are provided, place them in `data/ground_truth/` and run `evaluator.py` to measure field-level accuracy (equipment F1, material F1, schema pass rate).

## Resume

> Built a multimodal AI document intelligence pipeline converting pharmaceutical method documents (.doc, .docx, scanned PDF) into validated structured JSON using LLM-based extraction, Claude Vision OCR, Pydantic schema enforcement, and retry orchestration.
