import asyncio
import uuid
from dataclasses import dataclass

from app.config import get_settings
from app.models import AnswerResponse, Citation, Chunk, TraceEvent
from app.services.embeddings import embeddings
from app.services.text import lexical_score, normalize_text, tokenize
from app.storage import repository


@dataclass
class Candidate:
    chunk: Chunk
    retrieval_score: float
    relevance_score: float = 0.0


class RelevanceGrader:
    def __init__(self) -> None:
        self.model = None
        if get_settings().use_local_models:
            try:
                from sentence_transformers import CrossEncoder

                self.model = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
            except Exception:
                self.model = None

    def grade(self, query: str, candidates: list[Candidate]) -> list[Candidate]:
        if not candidates:
            return []
        if self.model is not None:
            pairs = [[query, item.chunk.text] for item in candidates]
            raw_scores = self.model.predict(pairs)
            for item, raw in zip(candidates, raw_scores):
                item.relevance_score = float(1 / (1 + pow(2.71828, -float(raw))))
        else:
            for item in candidates:
                lexical = lexical_score(query, item.chunk.text)
                item.relevance_score = round((item.retrieval_score * 0.65) + (lexical * 0.35), 4)
        return sorted(candidates, key=lambda item: item.relevance_score, reverse=True)


grader = RelevanceGrader()


class CorrectiveRagPipeline:
    def __init__(self) -> None:
        self.settings = get_settings()

    async def answer(self, question: str) -> AnswerResponse:
        trace_id = uuid.uuid4().hex[:10]
        events: list[TraceEvent] = []

        async def emit(step: str, status: str, detail: str, payload: dict | None = None) -> None:
            event = TraceEvent(
                trace_id=trace_id,
                step=step,
                status=status,
                detail=detail,
                payload=payload or {},
            )
            repository.append_event(event)
            events.append(event)
            await asyncio.sleep(0)

        await emit("intake", "complete", "Question received and normalized.", {"question": question})
        chunks = repository.all_chunks()
        if not chunks:
            await emit("retrieval", "blocked", "No indexed documents are available.")
            return AnswerResponse(
                trace_id=trace_id,
                answer="Upload at least one policy PDF before asking a question.",
                confidence="none",
                citations=[],
                events=events,
            )

        await emit("retrieval", "running", "Searching indexed structural chunks.", {"indexed_chunks": len(chunks)})
        candidates = self._retrieve(question, chunks)
        await emit(
            "retrieval",
            "complete",
            f"Retrieved {len(candidates)} candidate chunks.",
            {"top_chunks": [item.chunk.chunk_id for item in candidates[: self.settings.max_chunks]]},
        )

        await emit("grading", "running", "Checking candidate relevance before answer generation.")
        graded = grader.grade(question, candidates)
        valid = [item for item in graded if item.relevance_score >= self.settings.min_relevance_score]
        await emit(
            "grading",
            "complete",
            f"{len(valid)} chunks passed the relevance gate.",
            {"scores": {item.chunk.chunk_id: item.relevance_score for item in graded[:8]}},
        )

        rewritten = None
        if len(valid) < self.settings.min_valid_chunks:
            rewritten = self._rewrite_query(question, graded)
            await emit("rewrite", "running", "Evidence looked thin, so the query was rewritten.", {"rewritten_query": rewritten})
            second_pass = self._retrieve(rewritten, chunks)
            valid = [item for item in grader.grade(rewritten, second_pass) if item.relevance_score >= self.settings.min_relevance_score]
            await emit(
                "rewrite",
                "complete",
                f"Second pass found {len(valid)} validated chunks.",
                {"top_chunks": [item.chunk.chunk_id for item in valid[: self.settings.max_chunks]]},
            )

        if not valid:
            await emit("validation", "failed", "No reliable source evidence was found.")
            return AnswerResponse(
                trace_id=trace_id,
                answer=(
                    "I cannot answer this from the uploaded documents with enough confidence. "
                    "Please upload the relevant packet or ask a narrower question."
                ),
                confidence="low",
                citations=[],
                events=events,
                rewritten_query=rewritten,
            )

        selected = valid[: self.settings.max_chunks]
        await emit("validation", "complete", "Answer will be generated only from validated chunks.")
        answer = self._compose_answer(question, selected)
        citations = [
            Citation(
                document_id=item.chunk.document_id,
                filename=item.chunk.filename,
                page=item.chunk.page,
                chunk_id=item.chunk.chunk_id,
                quote=self._quote(item.chunk.text),
                relevance_score=item.relevance_score,
            )
            for item in selected
        ]
        confidence = "high" if len(selected) >= 3 and selected[0].relevance_score > 0.35 else "medium"
        await emit("answer", "complete", "Validated answer and strict citations are ready.", {"confidence": confidence})
        return AnswerResponse(
            trace_id=trace_id,
            answer=answer,
            confidence=confidence,
            citations=citations,
            events=events,
            rewritten_query=rewritten,
        )

    def _retrieve(self, query: str, chunks: list[Chunk]) -> list[Candidate]:
        scored = [
            Candidate(chunk=chunk, retrieval_score=embeddings.similarity(query, chunk.text, chunk.embedding))
            for chunk in chunks
        ]
        scored.sort(key=lambda item: item.retrieval_score, reverse=True)
        return scored[: max(self.settings.max_chunks * 2, 8)]

    def _rewrite_query(self, question: str, graded: list[Candidate]) -> str:
        terms = []
        for item in graded[:3]:
            terms.extend(item.chunk.terms[:4])
        merged = " ".join(dict.fromkeys(tokenize(question) + terms))
        return merged or question

    def _compose_answer(self, question: str, candidates: list[Candidate]) -> str:
        evidence = []
        for item in candidates[:4]:
            snippet = self._quote(item.chunk.text, 260)
            evidence.append(f"Page {item.chunk.page} of {item.chunk.filename}: {snippet}")
        joined = " ".join(evidence)
        return (
            f"Based on the validated document evidence, the answer to '{normalize_text(question)}' is: "
            f"{joined} The platform withheld any unsupported claims and attached citations for every source used."
        )

    def _quote(self, text: str, limit: int = 220) -> str:
        clean = normalize_text(text)
        if len(clean) <= limit:
            return clean
        boundary = clean.rfind(" ", 0, limit)
        return clean[: boundary if boundary > 80 else limit].rstrip() + "..."


pipeline = CorrectiveRagPipeline()
