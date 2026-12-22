"""Model routing: the small local model answers first; weak answers escalate to a bigger model.

An answer escalates when it is the refusal or has no [n] citation. The escalation target is the
cloud model when ANTHROPIC_API_KEY is set, otherwise the larger local model.
"""
import re
from collections.abc import Callable

from .config import ANTHROPIC_API_KEY, CLOUD_MODEL, ROUTER_LARGE_MODEL, ROUTER_SMALL_MODEL
from .costs import estimate_cost
from .llm import REFUSAL, generate

CITATION = re.compile(r"\[\d+\]")


def is_refusal(text: str) -> bool:
    return REFUSAL.lower().rstrip(".") in text.lower()


def has_citation(text: str) -> bool:
    return bool(CITATION.search(text))


def needs_escalation(text: str) -> bool:
    return is_refusal(text) or not has_citation(text)


def escalation_model(api_key: str = ANTHROPIC_API_KEY) -> str:
    return CLOUD_MODEL if api_key else ROUTER_LARGE_MODEL


def route(
    question: str,
    chunks: list[dict],
    gen: Callable[[str, list[dict], str], dict] = generate,
    small: str = ROUTER_SMALL_MODEL,
    large: str | None = None,
) -> dict:
    """Run the small model, escalate if needed. Returns the final answer plus every attempt."""
    large = large or escalation_model()
    attempts = [gen(question, chunks, small)]
    if needs_escalation(attempts[0]["text"]):
        attempts.append(gen(question, chunks, large))
    for a in attempts:
        a["cost_usd"] = estimate_cost(a["model"], a["prompt_tokens"], a["output_tokens"])
    final = attempts[-1]
    return {
        "text": final["text"],
        "model": final["model"],
        "escalated": len(attempts) > 1,
        "attempts": attempts,
        "prompt_tokens": sum(a["prompt_tokens"] for a in attempts),
        "output_tokens": sum(a["output_tokens"] for a in attempts),
        "latency_ms": sum(a["latency_ms"] for a in attempts),
        "cost_usd": sum(a["cost_usd"] for a in attempts),
    }
