"""Hybrid retrieval: vector similarity + Postgres full-text, merged with reciprocal rank fusion."""
from .config import TOP_K
from .db import connect, to_vector_literal
from .llm import embed

CANDIDATES = 20
RRF_K = 60

VECTOR_SQL = """
SELECT c.id, d.title, c.page, c.content
FROM chunks c JOIN documents d ON d.id = c.document_id
ORDER BY c.embedding <=> %s::vector
LIMIT %s
"""

KEYWORD_SQL = """
SELECT c.id, d.title, c.page, c.content
FROM chunks c JOIN documents d ON d.id = c.document_id,
     websearch_to_tsquery('english', %s) q
WHERE c.tsv @@ q
ORDER BY ts_rank_cd(c.tsv, q) DESC
LIMIT %s
"""


def rrf_merge(*ranked_lists: list[dict], k: int = RRF_K) -> list[dict]:
    """Reciprocal rank fusion: score = sum(1 / (k + rank)) across lists."""
    scores: dict[int, float] = {}
    items: dict[int, dict] = {}
    for ranked in ranked_lists:
        for rank, item in enumerate(ranked, start=1):
            scores[item["id"]] = scores.get(item["id"], 0.0) + 1.0 / (k + rank)
            items[item["id"]] = item
    order = sorted(scores, key=scores.get, reverse=True)
    return [{**items[i], "score": round(scores[i], 5)} for i in order]


def _rows(cur) -> list[dict]:
    return [{"id": r[0], "title": r[1], "page": r[2], "content": r[3]} for r in cur.fetchall()]


def retrieve(question: str, top_k: int = TOP_K) -> list[dict]:
    qvec = to_vector_literal(embed([question])[0])
    with connect() as conn, conn.cursor() as cur:
        cur.execute(VECTOR_SQL, (qvec, CANDIDATES))
        vector_hits = _rows(cur)
        cur.execute(KEYWORD_SQL, (question, CANDIDATES))
        keyword_hits = _rows(cur)
    return rrf_merge(vector_hits, keyword_hits)[:top_k]
