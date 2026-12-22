"""Per-answer cost estimates and the /ask usage log."""
import json
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

from .config import LOG_DIR

PRICING_FILE = Path(__file__).with_name("pricing.json")


@lru_cache(maxsize=1)
def load_pricing(path: str = str(PRICING_FILE)) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def is_cloud(model: str) -> bool:
    return model.startswith("claude")


def estimate_cost(model: str, prompt_tokens: int, output_tokens: int, pricing: dict | None = None) -> float:
    """Estimated USD for one call. Local models cost $0 compute; cloud models use pricing.json."""
    pricing = pricing or load_pricing()
    if not is_cloud(model):
        rate = pricing["local"]
    else:
        try:
            rate = pricing["cloud"][model]
        except KeyError:
            raise KeyError(f"No price for {model!r} in {PRICING_FILE.name}; add it before using this model.")
    return (prompt_tokens * rate["input"] + output_tokens * rate["output"]) / 1_000_000


def log_ask(record: dict, log_dir: Path = LOG_DIR) -> Path:
    """Append one JSON line per /ask to logs/ask-YYYY-MM-DD.jsonl (logs/ is git-ignored)."""
    now = datetime.now(timezone.utc)
    log_dir.mkdir(parents=True, exist_ok=True)
    path = log_dir / f"ask-{now:%Y-%m-%d}.jsonl"
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"ts": now.isoformat(timespec="seconds"), **record}) + "\n")
    return path
