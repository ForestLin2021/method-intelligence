# Method Intelligence

AI pipeline that converts pharmaceutical method documents (`.doc`) into validated structured JSON using LLM-based extraction, Pydantic schema enforcement, and retry orchestration.

## Architecture

```
.doc file
  ↓ LibreOffice (convert to .txt)
  ↓ Regex (split into sections)
  ↓ LLM (Claude API) + structured prompt
  ↓ Pydantic (schema validation)
  ↓ Fail → Retry prompt (up to 3x)
  ↓ Output structured JSON
  ↓ Evaluator (compare against ground truth)
```

## Project Structure

```
method-intelligence/
├── data/
│   ├── raw/           ← Input .doc files
│   ├── ground_truth/  ← Reference JSON files
│   └── outputs/       ← AI-generated JSON
├── src/
│   ├── parser.py      ← .doc → text → sections
│   ├── extractor.py   ← LLM extraction + Pydantic validation
│   ├── evaluator.py   ← Compare output vs ground truth
│   └── api.py         ← FastAPI endpoint
├── schemas/
│   └── method_schema.py  ← Pydantic models
└── README.md
```

## Setup

```bash
pip install anthropic fastapi uvicorn pydantic
# LibreOffice must be installed for .doc conversion
```

Set your API key:
```bash
export ANTHROPIC_API_KEY=your_key_here
```

## Usage

**Run extraction directly:**
```bash
cd src
python extractor.py ../data/raw/Ferrous\ Sulfate\ Solution_VQEdit.doc
```

**Start API server:**
```bash
cd src
uvicorn api:app --reload
# POST /extract with a .doc file
```

**Run evaluation:**
```bash
cd src
python evaluator.py ../data/outputs/result.json ../data/ground_truth/Example2-Ferrous\ Sulfate\ Solution_VQEdit.json
```

## Start Here

Put your `.doc` files in `data/raw/` and ground truth JSONs in `data/ground_truth/`.  
Start with `Ferrous Sulfate Solution_VQEdit.doc` — it's the simplest document (single step).

## TODO: 明天從這裡繼續

- [ ] Copy `.doc` files into `data/raw/`
- [ ] Copy ground truth JSONs into `data/ground_truth/`
- [ ] Run `parser.py` on Ferrous Sulfate doc and inspect section output
- [ ] Adjust section regex patterns if needed
- [ ] Run `extractor.py` end-to-end
