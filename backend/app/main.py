import time

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .costs import estimate_cost, log_ask
from .llm import generate
from .retrieve import retrieve
from .router import route

app = FastAPI(title="MRO Copilot", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    model: str | None = None  # omit to use the router (small model first, escalate if needed)


class Source(BaseModel):
    n: int
    title: str
    page: int
    excerpt: str


class AskResponse(BaseModel):
    answer: str
    sources: list[Source]
    model: str
    retrieval_ms: int
    generation_ms: int
    escalated: bool = False
    prompt_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest):
    t0 = time.perf_counter()
    chunks = retrieve(req.question)
    retrieval_ms = int((time.perf_counter() - t0) * 1000)
    if req.model:
        result = generate(req.question, chunks, req.model)
        result["cost_usd"] = estimate_cost(result["model"], result["prompt_tokens"], result["output_tokens"])
        result.update(escalated=False, attempts=[dict(result)])
    else:
        result = route(req.question, chunks)
    log_ask({
        "question": req.question,
        "routed": not req.model,
        "escalated": result["escalated"],
        "retrieval_ms": retrieval_ms,
        "attempts": [
            {k: a[k] for k in ("model", "prompt_tokens", "output_tokens", "latency_ms", "cost_usd")}
            for a in result["attempts"]
        ],
        "cost_usd": result["cost_usd"],
    })
    return AskResponse(
        answer=result["text"],
        sources=[
            Source(n=i, title=c["title"], page=c["page"], excerpt=c["content"][:300])
            for i, c in enumerate(chunks, start=1)
        ],
        model=result["model"],
        retrieval_ms=retrieval_ms,
        generation_ms=result["latency_ms"],
        escalated=result["escalated"],
        prompt_tokens=result["prompt_tokens"],
        output_tokens=result["output_tokens"],
        cost_usd=round(result["cost_usd"], 6),
    )
