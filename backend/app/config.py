import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://mro:mro_local_only@localhost:5432/mro")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
CHAT_MODEL = os.getenv("CHAT_MODEL", "qwen2.5:3b")
EMBED_MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text")
EMBED_DIM = int(os.getenv("EMBED_DIM", "768"))
TOP_K = int(os.getenv("TOP_K", "6"))
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
CLOUD_MODEL = os.getenv("CLOUD_MODEL", "claude-sonnet-5-5")
# Router: the small model answers first; refusals or uncited answers escalate.
# Defaults fit a 16 GB laptop; 7b does not (see README "Hardware sizing").
ROUTER_SMALL_MODEL = os.getenv("ROUTER_SMALL_MODEL", "qwen2.5:1.5b")
ROUTER_LARGE_MODEL = os.getenv("ROUTER_LARGE_MODEL", "qwen2.5:3b")  # used when no ANTHROPIC_API_KEY

RAW_DIR = ROOT / "data" / "raw"
SOURCES_FILE = ROOT / "data" / "sources.json"
LOG_DIR = ROOT / "logs"
