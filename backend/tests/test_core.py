import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.ingest import chunk_text, clean  # noqa: E402
from app.retrieve import rrf_merge  # noqa: E402


def test_chunks_cover_text_with_overlap():
    text = ("Safety wire must be installed tightly. " * 100).strip()
    chunks = chunk_text(text, size=300, overlap=50)
    assert len(chunks) > 1
    assert all(len(c) <= 300 for c in chunks)
    assert chunks[0][-20:] in text and chunks[-1].endswith("tightly.")


def test_empty_text_gives_no_chunks():
    assert chunk_text("   ") == []


def test_clean_rejoins_hyphenation():
    assert clean("tur-\nnbuckle") == "turnbuckle"


def test_rrf_rewards_items_in_both_lists():
    a = [{"id": 1}, {"id": 2}, {"id": 3}]
    b = [{"id": 3}, {"id": 4}]
    merged = rrf_merge(a, b)
    assert merged[0]["id"] == 3  # appears in both lists
    assert {m["id"] for m in merged} == {1, 2, 3, 4}
