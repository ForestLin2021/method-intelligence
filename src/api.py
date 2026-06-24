"""
api.py — FastAPI wrapper around the extraction pipeline.
"""

import json
import tempfile
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse

from parser import doc_to_text, split_sections
from extractor import extract

app = FastAPI(title="Method Intelligence API", version="0.1.0")


@app.post("/extract")
async def extract_method(file: UploadFile = File(...)):
    """
    Upload a .doc file and receive structured JSON output.
    """
    if not file.filename.endswith((".doc", ".docx")):
        raise HTTPException(status_code=400, detail="Only .doc/.docx files are supported.")

    # Save upload to temp file
    with tempfile.NamedTemporaryFile(suffix=Path(file.filename).suffix, delete=False) as tmp:
        tmp.write(await file.read())
        tmp_path = tmp.name

    try:
        text = doc_to_text(tmp_path)
        sections = split_sections(text)
        full_text = "\n\n".join(f"[{k.upper()}]\n{v}" for k, v in sections.items())
        result = extract(full_text)
        return JSONResponse(content=result.model_dump())
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        Path(tmp_path).unlink(missing_ok=True)


@app.get("/health")
def health():
    return {"status": "ok"}
