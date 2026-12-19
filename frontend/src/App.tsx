import { useState, type FormEvent } from "react";

type Source = { n: number; title: string; page: number; excerpt: string };
type AskResponse = {
  answer: string;
  sources: Source[];
  model: string;
  retrieval_ms: number;
  generation_ms: number;
};

const API = "http://localhost:8000";
const EXAMPLES = [
  "How do I safety-wire a turnbuckle?",
  "What are the main types of corrosion on aircraft?",
  "What should a technician check before towing an aircraft?",
];

export default function App() {
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState<AskResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function ask(q: string) {
    if (q.trim().length < 3) return;
    setLoading(true);
    setError("");
    setResult(null);
    try {
      const res = await fetch(`${API}/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: q }),
      });
      if (!res.ok) throw new Error(`API error ${res.status}`);
      setResult(await res.json());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
    } finally {
      setLoading(false);
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    ask(question);
  }

  return (
    <main className="wrap">
      <header>
        <h1>MRO Copilot</h1>
        <p className="tag">
          Senior-technician knowledge, available to every shift. Answers come only from the
          loaded manuals, with page citations. Runs locally.
        </p>
      </header>

      <form onSubmit={onSubmit} className="ask">
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask a maintenance question…"
          aria-label="Question"
        />
        <button disabled={loading}>{loading ? "Thinking…" : "Ask"}</button>
      </form>

      <div className="examples">
        {EXAMPLES.map((ex) => (
          <button key={ex} type="button" onClick={() => { setQuestion(ex); ask(ex); }}>
            {ex}
          </button>
        ))}
      </div>

      {error && <p className="error">{error}</p>}

      {result && (
        <section className="result">
          <div className="answer">{result.answer}</div>
          <p className="meta">
            {result.model} · retrieval {result.retrieval_ms} ms · generation{" "}
            {(result.generation_ms / 1000).toFixed(1)} s
          </p>
          <h2>Sources</h2>
          <ol className="sources">
            {result.sources.map((s) => (
              <li key={s.n}>
                <strong>[{s.n}] {s.title}, p. {s.page}</strong>
                <p>{s.excerpt}…</p>
              </li>
            ))}
          </ol>
        </section>
      )}

      <footer>
        Reference aid only. Always follow the approved manual and your organization's procedures.
      </footer>
    </main>
  );
}
