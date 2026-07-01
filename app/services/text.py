import re
from collections import Counter
from math import sqrt


STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "has",
    "have", "in", "is", "it", "of", "on", "or", "that", "the", "this", "to",
    "was", "were", "with", "you", "your", "their", "our", "can", "will",
}


def normalize_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def tokenize(value: str) -> list[str]:
    return [part for part in re.findall(r"[a-zA-Z][a-zA-Z0-9_-]{2,}", value.lower()) if part not in STOPWORDS]


def cosine(left: list[float], right: list[float]) -> float:
    if not left or not right or len(left) != len(right):
        return 0.0
    dot = sum(a * b for a, b in zip(left, right))
    mag_left = sqrt(sum(a * a for a in left))
    mag_right = sqrt(sum(b * b for b in right))
    if not mag_left or not mag_right:
        return 0.0
    return dot / (mag_left * mag_right)


def lexical_score(query: str, text: str) -> float:
    query_terms = Counter(tokenize(query))
    text_terms = Counter(tokenize(text))
    if not query_terms or not text_terms:
        return 0.0
    overlap = sum(min(weight, text_terms[term]) for term, weight in query_terms.items())
    return overlap / max(sum(query_terms.values()), 1)


def summarize_terms(text: str, limit: int = 8) -> list[str]:
    counts = Counter(tokenize(text))
    return [term for term, _ in counts.most_common(limit)]
