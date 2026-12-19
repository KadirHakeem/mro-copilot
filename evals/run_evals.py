"""Score the assistant on evals/questions.jsonl.

Usage (from repo root):  python -m evals.run_evals --model qwen2.5:7b

Metrics per question:
- keyword_hit:  answer contains all expected keywords (answerable questions)
- cited:        answer contains at least one [n] citation (answerable questions)
- page_hit:     an expected page is among the retrieved sources (retrieval quality)
- refused_ok:   on unanswerable questions, the model refused instead of guessing
"""
import argparse
import json
import re
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.llm import REFUSAL, answer  # noqa: E402
from app.retrieve import retrieve  # noqa: E402

CITATION = re.compile(r"\[\d+\]")


def score(item: dict, text: str, chunks: list[dict]) -> dict:
    lower = text.lower()
    refused = REFUSAL.lower().rstrip(".") in lower
    if not item["answerable"]:
        return {"refused_ok": refused}
    pages = {c["page"] for c in chunks}
    return {
        "keyword_hit": all(k.lower() in lower for k in item["expected_keywords"]),
        "cited": bool(CITATION.search(text)),
        "page_hit": bool(pages & set(item["expected_pages"])),
        "refused_wrongly": refused,
    }


def pct(values: list[bool]) -> str:
    return f"{100 * sum(values) / len(values):.0f}%" if values else "–"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--questions", default=str(ROOT / "evals" / "questions.jsonl"))
    args = ap.parse_args()

    items = [json.loads(line) for line in Path(args.questions).read_text().splitlines() if line.strip()]
    out_dir = ROOT / "evals" / "results"
    out_dir.mkdir(exist_ok=True)
    raw_path = out_dir / f"{args.model.replace(':', '_').replace('/', '_')}.jsonl"

    results, latencies = [], []
    with raw_path.open("w") as f:
        for item in items:
            chunks = retrieve(item["question"])
            t0 = time.perf_counter()
            text = answer(item["question"], chunks, args.model)
            ms = int((time.perf_counter() - t0) * 1000)
            latencies.append(ms)
            s = score(item, text, chunks)
            results.append({**item, **s, "latency_ms": ms})
            f.write(json.dumps({"id": item["id"], "answer": text, **s, "latency_ms": ms}) + "\n")
            print(f"{item['id']}: {s} ({ms} ms)")

    ans = [r for r in results if r["answerable"]]
    unans = [r for r in results if not r["answerable"]]
    row = (
        f"| {args.model} | – | {pct([r['keyword_hit'] for r in ans])} | "
        f"{pct([r['cited'] for r in ans])} | {pct([r['refused_ok'] for r in unans])} | "
        f"{statistics.median(latencies) / 1000:.1f} s | {'❌' if args.model.startswith('claude') else '✅'} |"
    )
    print("\nREADME results row:\n" + row)
    print(f"Retrieval page-hit rate: {pct([r['page_hit'] for r in ans])}")
    print(f"Raw answers saved to {raw_path}")


if __name__ == "__main__":
    main()
