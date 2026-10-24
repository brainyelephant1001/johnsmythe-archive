"""Development preview of temporary text extraction; files are not persisted."""
from io import BytesIO
import os
from zipfile import ZipFile
from pathlib import Path
from flask import Blueprint, jsonify, request, send_file
from pypdf import PdfReader
from docx import Document
from claim_report import create_report, create_plain_summary
from source_reader import inspect_source, inspect_article, is_allowed
from web_research import search_web
from evidence_matrix import assess_passages

claim_intake = Blueprint("claim_intake", __name__)
MAX_BYTES = 5 * 1024 * 1024
MAX_CHARS = 20000

@claim_intake.get("/investigate")
def claim_page():
    return send_file(Path(__file__).with_name("claim-intake.html"))

@claim_intake.post("/api/claim-extract")
def extract_document():
    if request.content_length and request.content_length > MAX_BYTES + 16384:
        return jsonify(error="File exceeds the 5 MB maximum."), 413
    item = request.files.get("file")
    if item is None or not item.filename:
        return jsonify(error="Select a document."), 400
    ext = Path(item.filename).suffix.lower()
    if ext not in (".txt", ".pdf", ".docx"):
        return jsonify(error="Use TXT, PDF or DOCX. Images require manual transcription for now."), 415
    data = item.stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        return jsonify(error="File exceeds the 5 MB maximum."), 413
    try:
        if ext == ".txt":
            text = data.decode("utf-8-sig")
        elif ext == ".pdf":
            if not data.startswith(b"%PDF"):
                return jsonify(error="Invalid PDF."), 400
            reader = PdfReader(BytesIO(data), strict=False)
            if reader.is_encrypted or len(reader.pages) > 40:
                return jsonify(error="Encrypted PDFs and documents over 40 pages are not supported."), 400
            text_parts = []
            total = 0
            for page in reader.pages:
                part = (page.extract_text() or "")[:MAX_CHARS - total]
                text_parts.append(part)
                total += len(part)
                if total >= MAX_CHARS:
                    break
            text = "\n\n".join(text_parts)
        else:
            if not data.startswith(b"PK"):
                return jsonify(error="Invalid DOCX."), 400
            with ZipFile(BytesIO(data)) as archive:
                infos = archive.infolist()
                if len(infos) > 500 or sum(info.file_size for info in infos) > 20 * 1024 * 1024:
                    return jsonify(error="Document expands beyond the safety limit."), 413
            document = Document(BytesIO(data))
            text = "\n".join(p.text for p in document.paragraphs)[:MAX_CHARS]
    except Exception:
        return jsonify(error="Document could not be read. Try pasting its text instead."), 422
    text = text[:MAX_CHARS].strip()
    response = jsonify(text=text, warning=("" if text else "No selectable text found. Scanned pages and pictures cannot be read in this version."))
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response, 200

@claim_intake.post("/api/claim-preview")
def claim_preview():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Invalid report request."), 400
    claim = payload.get("claim")
    sources = payload.get("sources", [])
    evidence = payload.get("evidence", [])
    if not isinstance(claim, str) or not claim.strip() or len(claim) > MAX_CHARS:
        return jsonify(error="Provide claim text up to 20,000 characters."), 400
    if not isinstance(sources, list) or len(sources) > 5 or any(not isinstance(v, str) or len(v) > 300 for v in sources):
        return jsonify(error="Supply no more than five short source links."), 400
    if not isinstance(evidence, list) or len(evidence) > 5:
        return jsonify(error="Maximum five excerpts."), 400
    if any(not isinstance(v, str) or len(v) > 2000 for v in evidence):
        return jsonify(error="Invalid evidence excerpt."), 400
    inspected = payload.get("inspected", [])
    if not isinstance(inspected, list) or len(inspected) > 3 or any(not isinstance(x, dict) or not isinstance(x.get("url"), str) or len(x["url"]) > 500 or not isinstance(x.get("passages"), list) or len(x["passages"]) > 4 or any(not isinstance(v, str) or len(v) > 450 for v in x["passages"]) for x in inspected):
        return jsonify(error="Invalid source excerpts."), 400
    original_url = payload.get("original_url", "")
    if not isinstance(original_url, str) or len(original_url) > 500:
        return jsonify(error="Invalid original source link."), 400
    response = jsonify(report=create_report(claim, sources, evidence, inspected, original_url=original_url), summary=create_plain_summary(claim, sources, inspected))
    response.headers["Cache-Control"] = "no-store"
    return response, 200

@claim_intake.post("/api/source-inspect")
def source_inspect():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Invalid source inspection request."), 400
    url, query = payload.get("url"), payload.get("query")
    if not isinstance(url, str) or len(url) > 500 or not isinstance(query, str) or not 5 <= len(query) <= 500:
        return jsonify(error="Provide an official source URL and search question."), 400
    try:
        result = inspect_source(url, query)
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    except Exception:
        return jsonify(error="Official source could not be retrieved safely."), 502
    response = jsonify(result)
    response.headers["Cache-Control"] = "no-store"
    return response, 200

@claim_intake.get("/api/investigation-status")
def investigation_status():
    """Reveal only search readiness, never credentials or private configuration."""
    ready = bool(os.environ.get("BRAVE_SEARCH_API_KEY", "").strip())
    response = jsonify(
        search_configured=ready,
        message=("External web search is configured; retrieval may still fail."
                 if ready else
                 "External web search is not configured. Automated evidence searches are unavailable.")
    )
    response.headers["Cache-Control"] = "no-store"
    return response, 200


@claim_intake.post("/api/investigation-search")
def investigation_search():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict) or not isinstance(payload.get("question"), str):
        return jsonify(error="Provide a search question."), 400
    query = payload["question"].strip()
    if not 5 <= len(query) <= 500:
        return jsonify(error="Search question must be 5–500 characters."), 400
    try:
        result = search_web(query)
    except Exception:
        return jsonify(error="Wider-web search is temporarily unavailable."), 502
    response = jsonify(result)
    response.headers["Cache-Control"] = "no-store"
    return response, 200

@claim_intake.post("/api/article-inspect")
def article_inspect():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Invalid article request."), 400
    url, query = payload.get("url"), payload.get("query")
    if not isinstance(url, str) or len(url) > 500 or not isinstance(query, str) or not 5 <= len(query) <= 500:
        return jsonify(error="Provide article URL and research question."), 400
    try:
        result = inspect_source(url, query) if is_allowed(url) else inspect_article(url, query)
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    except Exception:
        return jsonify(error="Article unavailable; review the original link manually."), 502
    response = jsonify(result)
    response.headers["Cache-Control"] = "no-store"
    return response, 200

@claim_intake.post("/api/evidence-matrix")
def evidence_matrix():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Invalid evidence request."), 400
    claim, records = payload.get("claim"), payload.get("records")
    if not isinstance(claim, str) or not 5 <= len(claim) <= MAX_CHARS or not isinstance(records, list) or len(records) > 8:
        return jsonify(error="Invalid claim or source count."), 400
    if any(not isinstance(item, dict) or not isinstance(item.get("url"), str) or len(item["url"]) > 500 or not isinstance(item.get("passages"), list) or len(item["passages"]) > 4 or any(not isinstance(text, str) or len(text) > 450 for text in item["passages"]) for item in records):
        return jsonify(error="Invalid evidence passages."), 400
    response = jsonify(assess_passages(claim, records))
    response.headers["Cache-Control"] = "no-store"
    return response, 200
