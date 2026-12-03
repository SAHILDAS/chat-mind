"""Local embedding adapters with a dependency-free fallback."""

import re
from collections import Counter
from hashlib import blake2b
from math import sqrt
from typing import Protocol


class Embedder(Protocol):
    name: str

    def embed(self, text: str) -> list[float]: ...


class LexicalEmbedder:
    """Stable hashed word counts for credential-free use."""

    name = "hashed-words-v1"
    dimension = 512

    def embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimension
        for word, count in Counter(re.findall(r"\w+", text.casefold())).items():
            index = int.from_bytes(
                blake2b(word.encode(), digest_size=8).digest(), "big"
            )
            vector[index % self.dimension] += count
        return vector


class MiniLMEmbedder:
    def __init__(self, model_path: str, revision: str):
        from sentence_transformers import SentenceTransformer

        self.name = f"all-MiniLM-L6-v2:{revision}"
        self.model = SentenceTransformer(
            model_path, device="cpu", local_files_only=True
        )

    def embed(self, text: str) -> list[float]:
        return self.model.encode(text, normalize_embeddings=True).tolist()


def cosine(left: list[float], right: list[float]) -> float:
    pairs = list(zip(left, right, strict=True))
    denominator = sqrt(sum(a * a for a in left) * sum(b * b for b in right))
    if denominator == 0:
        return 0.0
    return min(1.0, max(-1.0, sum(a * b for a, b in pairs) / denominator))
