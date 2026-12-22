# Model card: MRO Copilot

## What it is

A retrieval-augmented question-answering assistant for aircraft maintenance. It retrieves passages
from an FAA handbook (hybrid search: pgvector + Postgres full-text, merged with reciprocal rank
fusion) and asks a local open-weight model to answer **only** from those passages, citing them as
`[n]`, or to reply "Not covered in the loaded manuals."

| | |
|---|---|
| Models | qwen2.5 Q4 via Ollama. Router default: 1.5b answers first, 3b on escalation (or Claude Sonnet 5.5 when an API key is set). 7b was tried but does not fit a 16 GB laptop. |
| Embeddings | nomic-embed-text (768-d) |
| Routing | The 3B model answers first. If it refuses or cites nothing, the question goes to the bigger model. |
| Runs offline | Yes, unless cloud escalation is turned on |

## Intended use

- Help maintenance technicians and students **find** the relevant handbook section quickly, with
  the page to check.
- Support training: newcomers see the source, not just an answer.

## Not intended for

- Replacing the approved maintenance data, the aircraft manufacturer's manuals or an inspector's
  sign-off. Always check the cited page before acting on an answer.
- Aircraft-specific values (torques, limits, part numbers, tire pressures). The loaded handbook is
  general and does not contain them; the assistant is told to refuse such questions.
- Any use with proprietary or employer data. This project uses public documents only.

## Data

- **Source:** FAA-H-8083-30B, *Aviation Maintenance Technician Handbook – General* (2023), a public
  U.S. government document ([faa.gov](https://www.faa.gov/regulations_policies/handbooks_manuals/aviation)).
  677 pages, split per page into ~1,200-character chunks with 200-character overlap.
- **Not included:** the Airframe and Powerplant handbooks, manufacturer manuals, ADs, or any
  private data.
- **Eval set:** `evals/questions.jsonl`, 24 questions: 20 answerable, each checked against the
  handbook with page numbers and 1–2 required technical keywords, plus 4 that the handbook does not
  answer.

## Evaluation

Eval run on 2026-12-22 over `evals/questions.jsonl` (24 questions). **Correct** means: for the 20
answerable questions, the answer contains every expected keyword **and** at least one `[n]`
citation; for the 4 unanswerable questions, the model refused. Every configuration saw the same
retrieved passages. Retrieval found an expected page for 95% of answerable questions.

| Config | Accuracy (correct / 24) | Keywords right (of 20) | Cited (of 20) | Refused correctly (of 4) | Median latency | Compute time per correct answer | Cost per correct answer |
|---|---|---|---|---|---|---|---|
| qwen2.5:1.5b | 21% (5) | 17 | 1 | 4 | 45 s | 3.7 min | $0 |
| qwen2.5:3b | 67% (16) | 17 | 15 | 4 | 96 s | 2.4 min | $0 |
| Router 1.5b → 3b | 67% (16) | 17 | 15 | 4 | 137 s | 3.5 min | $0 |
| qwen2.5:7b | not measured: does not fit a 16 GB laptop (see Hardware sizing) | | | | | | |

**Findings**
- **1.5B usually knows the answer but almost never cites.** It got the keywords right on 17 of 20
  questions (the same as 3B) but cited a source only once.
- **The router therefore escalated 23 of 24 questions.** Its accuracy equals 3B's, at about 40 s
  more per answer, because most questions ran on both models. On this laptop the router is not
  worth it with these models. Fixing 1.5B's citation format, for example with a stricter prompt or
  a fine-tune, would change that.
- **Unanswerable questions always escalate,** because a refusal triggers escalation. All 4 were
  refused correctly by every configuration, so this only added latency.
- **Cost:** all of these models run locally, so token cost is $0. Compute time per correct answer
  (the total time spent answering all 24 questions, divided by the number answered correctly) is
  the more useful local measure. Cloud escalation (Claude Sonnet 5.5, priced in
  `backend/app/pricing.json`) is built but was not run: no API key was set.
- Answers vary slightly between runs. An earlier 3B run scored the keywords at 85% and citations at
  85%, against 85% and 75% here.

The router's default is 1.5B → 3B, as measured above (cloud instead of 3B when an API key is set).
Change it with `ROUTER_SMALL_MODEL` and `ROUTER_LARGE_MODEL`.

## Hardware sizing

Measured during the eval runs, sampled every 5 s, on a 16 GB RAM laptop with 8 CPU cores and no GPU. The models ran through Ollama in Docker Desktop (7.7 GB memory limit), with VS Code open. All models are Q4.

| Model | Model in RAM | Ollama container peak* | Lowest free RAM on the laptop | Median time per answer | Fits this laptop? |
|---|---|---|---|---|---|
| qwen2.5:1.5b | 1.1 GB | 3.5 GB | 2.2 GB | 45 s | Yes |
| qwen2.5:3b | 2.0 GB | 3.1 GB | 1.0 GB | 96 s | Yes |
| qwen2.5:7b | 4.7 GB | 6.2 GB | 0.07 GB | not measured (222 s and 256 s for the 2 answers it gave) | **No** |

\*Includes the 0.36 GB embedding model, Ollama's working memory and file cache left over from models loaded earlier, so it does not scale with model size: the 1.5b run came after the 7b run. "Model in RAM" is the per-model figure to size against.

**7B does not fit a 16 GB laptop in everyday use.** With it loaded, free RAM fell to 0.07 GB and Windows started swapping. The eval run was stopped twice for low memory, after 2 of 24 answers, so 7B is marked "not measured". As a rough estimate, not a measurement, running 7B comfortably needs about 6.5 GB free for Ollama on top of the OS and normal apps: 24 GB of RAM or more, or a GPU with 8 GB of VRAM.

## Limitations

- **Small eval set.** 24 questions, written by one person. One question moves accuracy by about
  4 points, so small differences between configurations are not meaningful.
- **Keyword scoring.** An answer counts as correct only if it contains the exact keywords and a
  citation. Correct answers worded differently are marked wrong, and the scorer does not check that
  the citation points to the right passage.
- **Confident wrong answers.** When the 3B model is wrong, it can still cite a source, so the router
  does not catch it. Users should read the cited page.
- **Retrieval limits.** If the right page is not retrieved, the model cannot answer correctly.
  Diagrams, tables and figure text extract poorly from the PDF.
- **Speed.** On a CPU-only laptop an answer takes over a minute; escalation adds a second model call.
- **Cost accounting.** Local models are counted at $0 compute; hardware and electricity are not
  included. Cloud cost is estimated from token counts and the published price in
  `backend/app/pricing.json`.
