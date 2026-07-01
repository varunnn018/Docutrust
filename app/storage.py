import json
from pathlib import Path
from typing import Iterable

from app.config import TRACE_DIR, get_settings
from app.models import Chunk, DocumentMeta, TraceEvent


class Repository:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._chunks: list[Chunk] = []
        self._documents: dict[str, DocumentMeta] = {}
        self._events: dict[str, list[TraceEvent]] = {}
        self._mongo = None
        if self.settings.mongo_uri:
            try:
                from pymongo import MongoClient

                client = MongoClient(self.settings.mongo_uri, serverSelectionTimeoutMS=1200)
                client.admin.command("ping")
                self._mongo = client[self.settings.mongo_database]
            except Exception:
                self._mongo = None

    @property
    def mongo_enabled(self) -> bool:
        return self._mongo is not None

    def add_document(self, meta: DocumentMeta, chunks: Iterable[Chunk]) -> None:
        incoming = list(chunks)
        self._documents[meta.document_id] = meta
        self._chunks = [chunk for chunk in self._chunks if chunk.document_id != meta.document_id]
        self._chunks.extend(incoming)
        if self._mongo is not None:
            self._mongo.documents.replace_one({"document_id": meta.document_id}, meta.model_dump(), upsert=True)
            self._mongo.chunks.delete_many({"document_id": meta.document_id})
            if incoming:
                self._mongo.chunks.insert_many([chunk.model_dump() for chunk in incoming])

    def list_documents(self) -> list[DocumentMeta]:
        if self._mongo is not None:
            docs = self._mongo.documents.find({"client_id": self.settings.client_id}).sort("uploaded_at", -1)
            return [DocumentMeta(**doc) for doc in docs]
        return sorted(self._documents.values(), key=lambda item: item.uploaded_at, reverse=True)

    def all_chunks(self) -> list[Chunk]:
        if self._mongo is not None:
            docs = self._mongo.chunks.find({})
            return [Chunk(**doc) for doc in docs]
        return list(self._chunks)

    def append_event(self, event: TraceEvent) -> None:
        self._events.setdefault(event.trace_id, []).append(event)
        if self._mongo is not None:
            self._mongo.traces.insert_one(event.model_dump())
        self._persist_trace(event.trace_id)

    def get_events(self, trace_id: str) -> list[TraceEvent]:
        if self._mongo is not None:
            docs = self._mongo.traces.find({"trace_id": trace_id}).sort("created_at", 1)
            return [TraceEvent(**doc) for doc in docs]
        return self._events.get(trace_id, [])

    def _persist_trace(self, trace_id: str) -> None:
        events = self._events.get(trace_id)
        if not events:
            return
        path = Path(TRACE_DIR) / f"{trace_id}.json"
        payload = [event.model_dump(mode="json") for event in events]
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


repository = Repository()
