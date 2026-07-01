# DocuTrust

DocuTrust is a full-stack corrective RAG demo for enterprise PDF policy packets. Users upload multi-page PDFs, ask policy questions, watch the retrieval agents evaluate evidence, and receive answers only when validated chunks can be cited.

## What It Builds

- FastAPI backend with PDF ingestion, document metadata, and trace endpoints.
- Corrective RAG pipeline with retrieval, relevance grading, query rewriting, validation gates, and strict citations.
- MongoDB support for client profiles, document metadata, chunks, and interaction traces.
- Local-model hooks for `sentence-transformers` embeddings and a cross-encoder grader.
- HTML/CSS/JS split-pane interface for upload, live evaluation logs, answers, and citations.

## Quick Start

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`.

The app will use MongoDB if `DOCUTRUST_MONGO_URI` is set. Without MongoDB it uses an in-memory store and writes trace snapshots to `data/traces`.

## Environment

Copy `.env.example` to `.env` and adjust:

```text
DOCUTRUST_MONGO_URI=mongodb://localhost:27017
DOCUTRUST_CLIENT_ID=acme-policy-office
DOCUTRUST_MIN_RELEVANCE_SCORE=0.18
```

## Corrective RAG Flow

1. PDF pages are parsed and split into structural chunks.
2. Chunks are embedded and indexed with document metadata.
3. A retrieval agent ranks likely chunks.
4. A grading agent checks relevance using a local cross-encoder when available, otherwise a deterministic hybrid scorer.
5. If evidence is weak, the query is rewritten from high-value terms and retrieval runs again.
6. The answer is generated only from validated chunks and includes citations for every source used.

## Notes

This project is designed to run locally first. The sentence-transformer models improve retrieval quality, but the service has lightweight fallbacks so the interface and pipeline remain usable in constrained environments.
