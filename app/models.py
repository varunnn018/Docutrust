from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


class DocumentMeta(BaseModel):
    document_id: str
    filename: str
    client_id: str
    pages: int
    chunks: int
    uploaded_at: datetime = Field(default_factory=datetime.utcnow)


class Chunk(BaseModel):
    chunk_id: str
    document_id: str
    filename: str
    page: int
    section: str
    text: str
    terms: list[str] = Field(default_factory=list)
    embedding: list[float] | None = None


class TraceEvent(BaseModel):
    trace_id: str
    step: str
    status: str
    detail: str
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Citation(BaseModel):
    document_id: str
    filename: str
    page: int
    chunk_id: str
    quote: str
    relevance_score: float


class AnswerResponse(BaseModel):
    trace_id: str
    answer: str
    confidence: str
    citations: list[Citation]
    events: list[TraceEvent]
    rewritten_query: str | None = None
