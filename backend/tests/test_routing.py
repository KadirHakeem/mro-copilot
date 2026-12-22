import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402

from app.costs import estimate_cost, load_pricing, log_ask  # noqa: E402
from app.llm import REFUSAL  # noqa: E402
from app.router import escalation_model, needs_escalation, route  # noqa: E402
from evals.run_evals import score, summarize  # noqa: E402


def fake_gen(answers: dict):
    calls = []

    def gen(question, chunks, model):
        calls.append(model)
        return {"model": model, "text": answers[model], "prompt_tokens": 1000,
                "output_tokens": 100, "latency_ms": 10}

    return gen, calls


# --- costs -------------------------------------------------------------------

def test_local_models_cost_nothing():
    assert estimate_cost("qwen2.5:3b", 5000, 500) == 0.0


def test_cloud_cost_uses_price_file():
    p = load_pricing()["cloud"]["claude-sonnet-5-5"]
    expected = (1_000_000 * p["input"] + 100_000 * p["output"]) / 1_000_000
    assert estimate_cost("claude-sonnet-5-5", 1_000_000, 100_000) == pytest.approx(expected)


def test_price_file_records_date_and_source():
    for model, p in load_pricing()["cloud"].items():
        assert p["retrieved_on"] and p["source"].startswith("https://"), model


def test_unknown_cloud_model_fails_loudly():
    with pytest.raises(KeyError):
        estimate_cost("claude-unknown", 1, 1)


def test_log_ask_appends_json_lines(tmp_path):
    log_ask({"model": "a"}, log_dir=tmp_path)
    path = log_ask({"model": "b"}, log_dir=tmp_path)
    lines = [json.loads(l) for l in path.read_text().splitlines()]
    assert [l["model"] for l in lines] == ["a", "b"] and all("ts" in l for l in lines)


# --- router ------------------------------------------------------------------

def test_escalation_rules():
    assert needs_escalation(REFUSAL)
    assert needs_escalation("Use dry powder.")          # no citation
    assert not needs_escalation("Use dry powder [1].")


def test_escalation_target_depends_on_api_key():
    assert escalation_model(api_key="").startswith("qwen")
    assert escalation_model(api_key="x").startswith("claude")


def test_router_keeps_good_small_answer():
    gen, calls = fake_gen({"small": "Dry powder [1].", "large": "unused"})
    res = route("q", [], gen=gen, small="small", large="large")
    assert calls == ["small"] and not res["escalated"] and res["text"] == "Dry powder [1]."


def test_router_escalates_uncited_answer_and_adds_up_usage():
    gen, calls = fake_gen({"small": "Dry powder.", "large": "Dry powder [2]."})
    res = route("q", [], gen=gen, small="small", large="large")
    assert calls == ["small", "large"] and res["escalated"] and res["model"] == "large"
    assert res["prompt_tokens"] == 2000 and res["latency_ms"] == 20


# --- eval scoring ------------------------------------------------------------

ITEM = {"id": "q1", "answerable": True, "expected_keywords": ["dry powder"], "expected_pages": [27]}


def test_correct_needs_keyword_and_citation():
    assert score(ITEM, "Use dry powder [1].", [{"page": 27}])["correct"]
    assert not score(ITEM, "Use dry powder.", [{"page": 27}])["correct"]      # no citation
    assert not score(ITEM, "Use water [1].", [{"page": 27}])["correct"]       # wrong answer


def test_unanswerable_is_correct_only_when_refused():
    item = {"answerable": False}
    assert score(item, REFUSAL, [])["correct"]
    assert not score(item, "It is 30 psi [1].", [])["correct"]


def test_cost_per_correct_answer():
    rows = [
        {"answerable": True, "correct": True, "keyword_hit": True, "cited": True, "latency_ms": 1000, "cost_usd": 0.02},
        {"answerable": True, "correct": False, "keyword_hit": False, "cited": True, "latency_ms": 3000, "cost_usd": 0.02},
    ]
    s = summarize("x", rows)
    assert s["correct"] == 1 and s["cost_per_correct_usd"] == pytest.approx(0.04)
    assert s["median_latency_s"] == 2.0
