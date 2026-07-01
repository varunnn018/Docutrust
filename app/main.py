import asyncio
import json
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.services.crag import pipeline
from app.services.ingestion import ingest_pdf
from app.storage import repository


settings = get_settings()
app = FastAPI(title=settings.app_name, version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.get("/", response_class=HTMLResponse)
async def index() -> str:
    return open("app/templates/index.html", encoding="utf-8").read()


@app.get("/api/health")
async def health() -> dict:
    return {
        "status": "ok",
        "mongo": repository.mongo_enabled,
        "client_id": settings.client_id,
    }


@app.get("/api/documents")
async def documents() -> dict:
    return {"documents": [item.model_dump(mode="json") for item in repository.list_documents()]}


@app.post("/api/upload")
async def upload(file: UploadFile = File(...)) -> dict:
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Upload a PDF file.")
    content = await file.read()
    meta, chunks, _ = ingest_pdf(content, file.filename)
    repository.add_document(meta, chunks)
    return {"document": meta.model_dump(mode="json"), "sample_terms": chunks[0].terms if chunks else []}


@app.post("/api/ask")
async def ask(question: str = Form(...)) -> dict:
    if len(question.strip()) < 4:
        raise HTTPException(status_code=400, detail="Ask a longer question.")
    response = await pipeline.answer(question.strip())
    return response.model_dump(mode="json")


@app.get("/api/traces/{trace_id}/stream")
async def stream_trace(trace_id: str) -> StreamingResponse:
    async def event_stream():
        seen = 0
        while True:
            events = repository.get_events(trace_id)
            for event in events[seen:]:
                yield f"data: {json.dumps(event.model_dump(mode='json'))}\n\n"
            seen = len(events)
            if events and events[-1].step == "answer":
                break
            await asyncio.sleep(0.5)

    return StreamingResponse(event_stream(), media_type="text/event-stream")
