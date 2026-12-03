"""Rank synthetic embeddings using exact cosine similarity."""

import numpy as np


def cosine_scores(vectors, query):
    denominators = np.linalg.norm(vectors, axis=1) * np.linalg.norm(query)
    return np.divide(
        vectors @ query,
        denominators,
        out=np.zeros(len(vectors), dtype=float),
        where=denominators != 0,
    )


def main():
    labels = ["Prefers PostgreSQL", "Builds a document analyzer", "Likes dark mode", "Uses Python"]
    vectors = np.array([[1, .1, 0], [.3, .8, 0], [0, 0, 1], [.2, .9, 0]])
    query = np.array([1, .2, 0])
    scores = cosine_scores(vectors, query)
    ranked = sorted(
        (index for index, score in enumerate(scores) if score >= .35),
        key=lambda index: -scores[index],
    )[:2]
    print("Synthetic embeddings | Query: Which database do I prefer? | Top-K: 2")
    for index in ranked:
        print(f"{scores[index]:.3f} | {labels[index]}")
    assert ranked == [0, 1]
    assert cosine_scores(np.zeros((1, 3)), query)[0] == 0


if __name__ == "__main__":
    main()
