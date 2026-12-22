# CLAUDE.md — guidance for Claude Code in this repo

## What this is
MRO Copilot: a local-LLM RAG assistant over public FAA maintenance handbooks. Portfolio project for
AI Engineer / Forward Deployed Engineer applications. Story: preserving senior technicians' tribal
knowledge so juniors aren't lost when seniors leave (see README).

## Stack
Python 3.11+ (FastAPI, psycopg 3, pypdf, httpx) · Postgres 16 + pgvector · Ollama (qwen2.5, llama3.1,
nomic-embed-text) · React + TypeScript (Vite) · Docker Compose · GitHub Actions.

## Hard rules
- Never commit secrets, `.env`, PDFs, or any employer/work data. Public FAA documents only.
- Never commit anything that exposes details of my machine (hostnames, usernames, IPs, paths in logs).
- Keep answers grounded: the model must cite [n] sources and refuse when not covered.
- Run `pytest backend/tests` before every commit.

## Next tasks

### NOW — Task A: Cost per answer + model routing
1. Log for every /ask: model, prompt tokens, output tokens, latency, and estimated cost (local = $0
   compute; cloud = tokens × published price, price kept in a config file). Write logs to `logs/`
   (already gitignored).
2. Add a router: qwen2.5:3b answers first; if it refuses or cites nothing, escalate to a bigger model
   (qwen2.5:7b, or cloud if ANTHROPIC_API_KEY is set).
3. Extend `evals/run_evals.py` to report accuracy, median latency and cost per correct answer for:
   3b only, 7b only, router.
4. Add `docs/model-card.md`: intended use, data source (FAA handbook), limitations, eval results.
5. Run pytest, show me the results table, do not commit.

### LATER — Task B (log only, don't build)
LoRA fine-tune a small Qwen model with PyTorch + Hugging Face PEFT on a free Colab GPU to produce the
MRB report format; compare against the base model on the evals.

### Backlog (earlier list, not yet finished)
- Grow `evals/questions.jsonl` to 50 real questions checked against the handbook, with pages (24 so far).
- Run evals for qwen2.5:7b and llama3.1:8b and fill the README results table (qwen2.5:3b done).
- Add the cloud comparison run and write the findings paragraph.
- Add `/report` endpoint: free-text technician note → structured nonconformance JSON (Pydantic schema,
  Ollama `format` = JSON schema), with a UI tab.
- Add a reranker step, a Dockerfile for the API, and a CI job that runs a small eval subset.
- Record a 20-second demo GIF for the README.
