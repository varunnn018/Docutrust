import hashlib
from app.config import get_settings
from app.services.text import cosine, tokenize


class EmbeddingService:
    def __init__(self) -> None:
        self.model = None
        settings = get_settings()
        if settings.use_local_models:
            try:
                from sentence_transformers import SentenceTransformer

                self.model = SentenceTransformer("all-MiniLM-L6-v2")
            except Exception:
                self.model = None

    def embed(self, text: str) -> list[float]:
        if self.model is not None:
            return self.model.encode(text, normalize_embeddings=True).tolist()
        vector = [0.0] * 256
        for token in tokenize(text):
            digest = hashlib.md5(token.encode("utf-8")).digest()
            bucket = digest[0]
            sign = 1.0 if digest[1] % 2 == 0 else -1.0
            vector[bucket] += sign
        magnitude = sum(value * value for value in vector) ** 0.5
        return [value / magnitude for value in vector] if magnitude else vector

    def similarity(self, query: str, text: str, embedded_text: list[float] | None = None) -> float:
        left = self.embed(query)
        right = embedded_text or self.embed(text)
        return cosine(left, right)


embeddings = EmbeddingService()
