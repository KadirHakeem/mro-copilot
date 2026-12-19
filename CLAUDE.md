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

## Next tasks (in order)
1. Write 50 real eval questions in `evals/questions.jsonl` (checked against the handbook, with pages).
2. Run evals for qwen2.5:3b, qwen2.5:7b, llama3.1:8b and fill the README results table.
3. Add the cloud comparison run and write the findings paragraph.
4. Add `/report` endpoint: free-text technician note → structured nonconformance JSON (Pydantic schema,
   Ollama `format` = JSON schema), with a UI tab.
5. Add a reranker step, a Dockerfile for the API, and a CI job that runs a small eval subset.
6. Record a 20-second demo GIF for the README.
