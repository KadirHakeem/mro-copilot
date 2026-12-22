# MRO Copilot — Turning Tribal Knowledge into Shared Knowledge

> A private, locally hosted AI assistant that answers aircraft-maintenance questions from approved manuals, cites the exact page, and says "not covered" instead of guessing.

![demo](docs/demo.gif) <!-- TODO: record a 20-second GIF of a question → cited answer -->

## The problem: knowledge walks out the door

On every shop floor and in every hangar, the real know-how lives in the heads of a few senior people. They know which procedure applies, where it's written down, and what the manual *means* in practice. New hires learn by shadowing them.

That works until the cycle breaks:

1. A senior technician holds years of tribal knowledge.
2. They spend time training juniors, on top of their real job.
3. They retire or move on **faster than juniors can be trained**.
4. The juniors are left lost, or have to relearn everything the long way, through trial, error and digging through thousand-page manuals.
5. Some of those juniors become the next seniors, carrying their own undocumented knowledge, and **the cycle repeats**.

The cost is longer onboarding, inconsistent work, repeated mistakes, and senior people pulled away from high-value work to answer the same questions again.

## The idea

MRO Copilot puts the approved reference material behind a plain-language question box:

- **For a newcomer:** "How do I safety-wire a turnbuckle?" → a clear answer with the handbook page, so they learn the *source*, not just the answer.
- **For a seasoned professional:** a fast way to confirm a detail or find the right section without flipping through manuals, and to verify before signing off.
- **For the organization:** the knowledge stays even when people leave. It's a foundation for capturing senior know-how (shift notes, lessons learned, MRB decisions) next to the official documents.

It runs **fully on local hardware** with open-source models, because real engineering and maintenance data often can't leave the building.

## What it does

| Capability | How |
|---|---|
| Answers from the manuals only, with page citations | Retrieval-augmented generation (RAG) |
| Says "not covered in the loaded manuals" instead of guessing | Grounding prompt + eval checks |
| Runs offline on a laptop | Open models (Qwen, Llama) through [Ollama](https://ollama.com) |
| Finds both exact terms (part numbers, specs) and meaning | Hybrid search: Postgres full-text + pgvector, merged with reciprocal rank fusion |
| Measures itself | An eval set scored for accuracy, citation, refusal and latency |
| Compares local vs. commercial models | Same evals run against a cloud model (optional) |

## Results

<!-- Fill in after running `python -m evals.run_evals`. This table is what reviewers read. -->

| Config | Quantization | Accuracy (correct / 24) | Keywords right | Included a citation | Refused when it should | Median latency | Compute time per correct answer | Runs offline |
|---|---|---|---|---|---|---|---|---|
| qwen2.5:1.5b | Q4 | 21% (5) | 85% | 5% | 100% | 45 s | 3.7 min | ✅ |
| qwen2.5:3b | Q4 | 67% (16) | 85% | 75% | 100% | 96 s | 2.4 min | ✅ |
| Router 1.5b → 3b | Q4 | 67% (16) | 85% | 75% | 100% | 137 s | 3.5 min | ✅ |
| qwen2.5:7b | Q4 | not measured on 16 GB laptop ([Hardware sizing](#hardware-sizing)) | | | | | | ✅ |

**Correct** = all expected keywords plus at least one `[n]` citation for the 20 answerable questions; a refusal for the 4 unanswerable ones. Cost per correct answer is $0 for every row, because all models run locally, so compute time per correct answer is shown instead. Full details: [model card](docs/model-card.md).

**Findings:** On the 24-question eval, retrieval found an expected handbook page for 95% of answerable questions, and every configuration refused all 4 unanswerable questions. qwen2.5:1.5b knew the answer as often as 3b (keywords right on 85% of answerable questions) but cited a source only once, so the router escalated 23 of 24 questions to 3b. It matched 3b's 67% accuracy while taking about 40 s longer per answer, so with these models the router adds latency, not accuracy. Teaching the small model to cite is the obvious next step. 3b's misses were 5 correct answers with no citation and 3 wrong or incomplete answers that still carried a citation, so users should check the cited page. Times are medians on a CPU-only laptop.

## Hardware sizing

Measured during the eval runs, sampled every 5 s, on a 16 GB RAM laptop with 8 CPU cores and no GPU. The models ran through Ollama in Docker Desktop (7.7 GB memory limit), with VS Code open. All models are Q4.

| Model | Model in RAM | Ollama container peak* | Lowest free RAM on the laptop | Median time per answer | Fits this laptop? |
|---|---|---|---|---|---|
| qwen2.5:1.5b | 1.1 GB | 3.5 GB | 2.2 GB | 45 s | Yes |
| qwen2.5:3b | 2.0 GB | 3.1 GB | 1.0 GB | 96 s | Yes |
| qwen2.5:7b | 4.7 GB | 6.2 GB | 0.07 GB | not measured (222 s and 256 s for the 2 answers it gave) | **No** |

\*Includes the 0.36 GB embedding model, Ollama's working memory and file cache left over from models loaded earlier, so it does not scale with model size: the 1.5b run came after the 7b run. "Model in RAM" is the per-model figure to size against.

**7B does not fit a 16 GB laptop in everyday use.** With it loaded, free RAM fell to 0.07 GB and Windows started swapping. The eval run was stopped twice for low memory, after 2 of 24 answers, so 7B is marked "not measured". As a rough estimate, not a measurement, running 7B comfortably needs about 6.5 GB free for Ollama on top of the OS and normal apps: 24 GB of RAM or more, or a GPU with 8 GB of VRAM.

## Architecture

```
PDF manuals ──► ingest.py ──► chunks + embeddings ──► Postgres (pgvector + full-text)
                                                            │
Question ──► FastAPI /ask ──► hybrid retrieve (vector + keyword, RRF) ──► top chunks
                                                            │
                         Local LLM (Ollama) ◄── grounded prompt with numbered sources
                                │
                   Answer + [n] citations + latency ──► React UI
```

## Quick start

```bash
# 1. Start Postgres (pgvector) and Ollama
docker compose up -d
docker exec -it mro-ollama ollama pull qwen2.5:1.5b
docker exec -it mro-ollama ollama pull qwen2.5:3b
docker exec -it mro-ollama ollama pull nomic-embed-text

# 2. Add public documents (see docs/sources.md), then ingest
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example ../.env
python -m app.ingest

# 3. Run the API and the UI
uvicorn app.main:app --reload            # http://localhost:8000/docs
cd ../frontend && npm install && npm run dev   # http://localhost:5173

# 4. Run the evals
cd .. && python -m evals.run_evals            # qwen2.5:1.5b, qwen2.5:3b and the router
```

## Data

Only **public-domain** U.S. government documents (FAA handbooks). See [docs/sources.md](docs/sources.md). The PDFs are not committed; `data/raw/` is git-ignored.

## Taking it to a real factory or hangar

What I'd add before deploying this inside a company:

- **Access control:** answers only from documents the user is allowed to see (permission-aware retrieval).
- **Audit trail:** log every question, the sources used and the answer, for quality and compliance review.
- **Prompt-injection defence:** treat document text as data, never as instructions; restrict tool actions.
- **Human sign-off:** the assistant supports a technician's judgment; it never replaces the approved manual or an inspector's sign-off.
- **Capturing tribal knowledge:** a reviewed workflow for seniors to add notes and lessons learned, tagged and versioned next to the official documents.
- **Integration:** connect to the systems people already use (ERP/MES, maintenance tracking, document control).

## Roadmap

- [x] Ingestion, hybrid retrieval, cited answers, basic UI
- [x] Eval set (24 questions) and results table
- [ ] Local vs. cloud comparison
- [ ] Agent: turn a technician's free-text note into a structured nonconformance (MRB) report
- [ ] Reranker, Docker image for the API, eval run in CI

## About

Built by **Hakeem Kadir, P.Eng.**, a manufacturing and industrial engineer with aerospace MRO and repair-costing experience. I've watched the senior-to-junior knowledge gap up close on the shop floor; this project is my attempt to close it with AI that is grounded, private and measurable.
