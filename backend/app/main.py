import time

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .config import CHAT_MODEL
from .llm import answer
from .retrieve import retrieve

app = FastAPI(title="MRO Copilot", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    model: str | None = None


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


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest):
    t0 = time.perf_counter()
    chunks = retrieve(req.question)
    t1 = time.perf_counter()
    model = req.model or CHAT_MODEL
    text = answer(req.question, chunks, model)
    t2 = time.perf_counter()
    return AskResponse(
        answer=text,
        sources=[
            Source(n=i, title=c["title"], page=c["page"], excerpt=c["content"][:300])
            for i, c in enumerate(chunks, start=1)
        ],
        model=model,
        retrieval_ms=int((t1 - t0) * 1000),
        generation_ms=int((t2 - t1) * 1000),
    )
