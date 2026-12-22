"""Score the assistant on evals/questions.jsonl, per model and for the router.

Usage (from repo root):
    python -m evals.run_evals                                  # qwen2.5:1.5b, qwen2.5:3b, router
    python -m evals.run_evals --configs qwen2.5:3b             # one model
    python -m evals.run_evals --resume                         # reuse cached answers after a crash

Correct answer:
- answerable:   contains all expected keywords AND at least one [n] citation
- unanswerable: the model refused

Retrieval runs once per question and every configuration sees the same chunks. Each
(model, question) answer is generated once and cached, so the router reuses the single-model
answers instead of calling the same model twice. Its escalation logic still runs for real.
"""
import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.costs import estimate_cost  # noqa: E402
from app.config import ROUTER_SMALL_MODEL  # noqa: E402
from app.router import escalation_model, has_citation, is_refusal, route  # noqa: E402

RESULTS = ROOT / "evals" / "results"
CACHE = RESULTS / "generations.jsonl"
DEFAULT_CONFIGS = ["qwen2.5:1.5b", "qwen2.5:3b", "router"]


def score(item: dict, text: str, chunks: list[dict]) -> dict:
    refused = is_refusal(text)
    if not item["answerable"]:
        return {"correct": refused, "refused_ok": refused}
    keyword_hit = all(k.lower() in text.lower() for k in item["expected_keywords"])
    cited = has_citation(text)
    return {
        "correct": keyword_hit and cited,
        "keyword_hit": keyword_hit,
        "cited": cited,
        "page_hit": bool({c["page"] for c in chunks} & set(item["expected_pages"])),
        "refused_wrongly": refused,
    }


def pct(values: list[bool]) -> str:
    return f"{100 * sum(values) / len(values):.0f}%" if values else "–"


def money(x: float | None) -> str:
    if x is None:
        return "–"
    return "$0" if x == 0 else f"${x:.4f}"


def summarize(name: str, rows: list[dict]) -> dict:
    correct = sum(r["correct"] for r in rows)
    cost = sum(r["cost_usd"] for r in rows)
    ans = [r for r in rows if r["answerable"]]
    unans = [r for r in rows if not r["answerable"]]
    return {
        "config": name,
        "questions": len(rows),
        "correct": correct,
        "accuracy": pct([r["correct"] for r in rows]),
        "keyword_hit": pct([r["keyword_hit"] for r in ans]),
        "cited": pct([r["cited"] for r in ans]),
        "refused_ok": pct([r["refused_ok"] for r in unans]),
        "median_latency_s": round(statistics.median(r["latency_ms"] for r in rows) / 1000, 1),
        "total_cost_usd": cost,
        "cost_per_correct_usd": cost / correct if correct else None,
        "escalated": sum(r.get("escalated", False) for r in rows),
    }


def table(summaries: list[dict]) -> str:
    lines = [
        "| Config | Accuracy (correct / total) | Median latency | Total cost | Cost per correct answer | Escalated |",
        "|---|---|---|---|---|---|",
    ]
    for s in summaries:
        esc = f"{s['escalated']}/{s['questions']}" if s["config"] == "router" else "–"
        lines.append(
            f"| {s['config']} | {s['accuracy']} ({s['correct']}/{s['questions']}) | {s['median_latency_s']} s | "
            f"{money(s['total_cost_usd'])} | {money(s['cost_per_correct_usd'])} | {esc} |"
        )
    return "\n".join(lines)


class CachedGenerator:
    """generate() with an on-disk cache keyed by (model, question id)."""

    def __init__(self, resume: bool):
        from app.llm import generate

        self._generate = generate
        self.cache: dict[tuple[str, str], dict] = {}
        RESULTS.mkdir(exist_ok=True)
        if resume and CACHE.exists():
            for line in CACHE.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    rec = json.loads(line)
                    self.cache[(rec["model"], rec["qid"])] = rec["result"]
        elif CACHE.exists():
            CACHE.unlink()
        self.qid = ""

    def __call__(self, question: str, chunks: list[dict], model: str) -> dict:
        key = (model, self.qid)
        if key not in self.cache:
            result = self._generate(question, chunks, model)
            self.cache[key] = result
            with CACHE.open("a", encoding="utf-8") as f:
                f.write(json.dumps({"model": model, "qid": self.qid, "result": result}) + "\n")
        return dict(self.cache[key])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--configs", nargs="+", default=DEFAULT_CONFIGS, help="model names and/or 'router'")
    ap.add_argument("--questions", default=str(ROOT / "evals" / "questions.jsonl"))
    ap.add_argument("--resume", action="store_true", help="reuse answers cached by an earlier run")
    args = ap.parse_args()

    from app.retrieve import retrieve

    items = [json.loads(l) for l in Path(args.questions).read_text(encoding="utf-8").splitlines() if l.strip()]
    gen = CachedGenerator(args.resume)
    chunks_by_id = {}
    for item in items:
        chunks_by_id[item["id"]] = retrieve(item["question"])

    summaries = []
    for name in args.configs:
        rows = []
        out = RESULTS / f"{name.replace(':', '_').replace('/', '_')}.jsonl"
        with out.open("w", encoding="utf-8") as f:
            for item in items:
                gen.qid = item["id"]
                chunks = chunks_by_id[item["id"]]
                if name == "router":
                    res = route(item["question"], chunks, gen=gen)
                else:
                    res = gen(item["question"], chunks, name)
                    res["cost_usd"] = estimate_cost(name, res["prompt_tokens"], res["output_tokens"])
                    res["escalated"] = False
                s = score(item, res["text"], chunks)
                row = {
                    **item, **s, "answer": res["text"], "model": res["model"],
                    "escalated": res["escalated"], "latency_ms": res["latency_ms"],
                    "prompt_tokens": res["prompt_tokens"], "output_tokens": res["output_tokens"],
                    "cost_usd": res["cost_usd"],
                }
                rows.append(row)
                f.write(json.dumps({k: row[k] for k in row if k not in ("question", "expected_keywords", "expected_pages")}) + "\n")
                print(f"{name} {item['id']}: correct={s['correct']} {res['model']} ({res['latency_ms']} ms)", flush=True)
        summaries.append(summarize(name, rows))

    ans = [i for i in items if i["answerable"]]
    page_hit = pct([bool({c["page"] for c in chunks_by_id[i["id"]]} & set(i["expected_pages"])) for i in ans])
    md = table(summaries)
    notes = (
        f"\nRetrieval page-hit rate (answerable questions): {page_hit}\n"
        f"Router: {ROUTER_SMALL_MODEL} first, escalates to {escalation_model()} on refusal or no citation.\n"
        "Local models are counted at $0 compute; cloud cost = tokens x price in backend/app/pricing.json.\n"
    )
    print("\n" + md + notes)
    (RESULTS / "summary.md").write_text(md + "\n" + notes, encoding="utf-8")
    (RESULTS / "summary.json").write_text(json.dumps({"page_hit": page_hit, "configs": summaries}, indent=2), encoding="utf-8")
    print("Saved evals/results/summary.md and per-config answers in evals/results/")


if __name__ == "__main__":
    main()
