import { Activity, ChevronDown, FlaskConical, Play, Split } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { request, type Comparison, type Conversation, type Evaluation, type Strategy, type Summary } from "./api";
import { displayDate, strategies } from "./content";

const strategyOptions = Object.entries(strategies).map(([key, value]) => (
  <option key={key} value={key}>{value.name}</option>
));
const percent = (value: number | null) => value == null ? "—" : `${(value * 100).toFixed(1)}%`;
const decimal = (value: number | null) => value == null ? "—" : value.toFixed(1);

export function Compare({ conversations, selected, openChat }: {
  conversations: Conversation[]; selected?: string; openChat: () => void;
}) {
  const [result, setResult] = useState<Comparison>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function compare(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const left = form.get("left"), right = form.get("right");
    if (left === right) { setError("Choose two different memory strategies."); return; }
    setBusy(true); setError(""); setResult(undefined);
    try {
      setResult(await request<Comparison>("/memory/compare", "POST", {
        conversation_id: form.get("conversation"), content: form.get("question"),
        strategies: [left, right], expected_fact: String(form.get("expected")).trim() || null,
      }));
    } catch (value) { setError((value as Error).message); }
    finally { setBusy(false); }
  }

  return <div className="content-width standard-page">
    <div className="page-intro"><span className="icon-tile violet"><Split size={22} /></span><h1>Memory Comparison</h1><p>Run the same question through two memory strategies using the same conversation and model.</p></div>
    <section className="card guide-section">
      {conversations.length ? <form className="stack-form comparison-form" onSubmit={compare}>
        <label className="comparison-wide">Source conversation<span className="select-wrap"><select name="conversation" defaultValue={selected ?? conversations[0].id}>
          {conversations.map(item => <option key={item.id} value={item.id}>{item.title}</option>)}</select><ChevronDown size={15} /></span></label>
        <label>First strategy<span className="select-wrap"><select name="left" defaultValue="none">{strategyOptions}</select><ChevronDown size={15} /></span></label>
        <label>Second strategy<span className="select-wrap"><select name="right" defaultValue="window">{strategyOptions}</select><ChevronDown size={15} /></span></label>
        <label className="comparison-wide">Question<textarea name="question" rows={2} required maxLength={12000} placeholder="What is my preferred programming language?" /></label>
        <label className="comparison-wide">Expected fact (optional)<input name="expected" placeholder="Python" maxLength={200} /></label>
        <button className="primary compare-submit" disabled={busy}><Play size={16} /> {busy ? "Comparing…" : "Compare strategies"}</button>
      </form> : <div className="empty"><h2>Start with a conversation</h2><p>Save some chat history to compare how the strategies use it.</p><button className="primary" onClick={openChat}>Open Chat</button></div>}
      {error && <p className="notice error" role="alert">{error}</p>}
    </section>
    {result && <section aria-label="Comparison results">
      <div className="section-head result-heading"><div><h2>Results</h2><p>{result.simulated ? "Simulated Mock replies" : "Ollama replies"} · Encoder {result.embedding_model}</p></div></div>
      <div className="guide-grid">
        {result.results.map(item => <article className="card guide-section" key={item.context.strategy}>
          <h3>{strategies[item.context.strategy].name}</h3>
          <blockquote className="compare-reply">{item.reply}</blockquote>
          <dl className="compare-metrics">
            <div><dt>Estimated input</dt><dd>{item.context.estimated_input_tokens} tokens</dd></div>
            <div><dt>Context utilization</dt><dd>{percent(item.context.utilization)}</dd></div>
            <div><dt>Generation time</dt><dd>{decimal(item.context.generation_ms ?? null)} ms</dd></div>
            <div><dt>Estimated API cost</dt><dd>{item.estimated_api_cost === 0 ? "$0.00" : "Unavailable"}</dd></div>
            <div><dt>Expected fact</dt><dd>{item.expected_fact_found == null ? "Unscored" : item.expected_fact_found ? "Found" : "Missing"}</dd></div>
          </dl>
          {item.context.warnings.map(warning => <p key={warning} className="notice">{warning}</p>)}
          <details className="compare-details"><summary>Included context ({item.context.entries.length})</summary>
            {item.context.entries.map((entry, index) => <div key={index} className="compare-context"><strong>{entry.kind}</strong>{entry.score != null && <small> · Similarity {entry.score.toFixed(3)}</small>}<p>{entry.content}</p></div>)}
          </details>
          {item.context.excluded.length > 0 && <p>{item.context.excluded.length} optional items excluded by budget or deduplication.</p>}
        </article>)}
      </div>
    </section>}
  </div>;
}

export function Analytics() {
  const [evaluation, setEvaluation] = useState<Evaluation | null>();
  const [workspace, setWorkspace] = useState<Summary>();
  const [strategy, setStrategy] = useState<Strategy>("semantic");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let live = true;
    Promise.all([request<Evaluation | null>("/evaluations/latest"), request<Summary>("/analytics/summary")])
      .then(([run, counts]) => { if (live) { setEvaluation(run); setWorkspace(counts); } })
      .catch(value => { if (live) setError(value.message); });
    return () => { live = false; };
  }, []);

  async function run() {
    setBusy(true); setError("");
    try { setEvaluation(await request<Evaluation>("/evaluations/run", "POST")); }
    catch (value) { setError((value as Error).message); }
    finally { setBusy(false); }
  }

  return <div className="content-width standard-page">
    <div className="page-intro"><span className="icon-tile mint"><Activity size={22} /></span><h1>Analytics &amp; Evaluation</h1><p>Review activity from your conversations and see how each strategy performed on synthetic cases.</p></div>
    {workspace && <div className="evaluation-tiles">
      <article className="card guide-section"><h2>Messages</h2><p>{workspace.messages.toLocaleString()}</p></article>
      <article className="card guide-section"><h2>Approved shared memories</h2><p>{workspace.shared_memories.toLocaleString()}</p></article>
      <article className="card guide-section"><h2>Average generation time</h2><p>{workspace.average_generation_ms == null ? "—" : `${workspace.average_generation_ms.toFixed(1)} ms`}</p></article>
    </div>}
    {workspace && <section className="card guide-section">
      <h2>Workspace context usage</h2>
      <p>{workspace.retrieved_memories.toLocaleString()} memory inclusions · {decimal(workspace.average_retrieved_memories)} per inspected turn</p>
      {Object.entries(workspace.by_strategy).map(([key, value]) => <div className="usage-row" key={key}>
        <label htmlFor={`usage-${key}`}>{strategies[key as Strategy].name} · {value.turns} {value.turns === 1 ? "turn" : "turns"}</label>
        <progress id={`usage-${key}`} max="1" value={value.average_utilization} />
        <span>{percent(value.average_utilization)}</span>
      </div>)}
      {!workspace.inspected_turns && <p>No inspected turns yet. Send a chat message to measure context usage.</p>}
    </section>}
    <section className="card guide-section">
      <div className="section-head benchmark-head">
        <div><h2><FlaskConical size={18} /> Synthetic memory benchmark</h2><p>Deterministic Mock replies and hashed-word retrieval. Results are saved locally.</p></div>
        <button className="primary" onClick={() => void run()} disabled={busy || (evaluation === undefined && !error)}><Play size={16} /> {busy ? "Running…" : "Run benchmark"}</button>
      </div>
      {error && <p className="notice error" role="alert">{error}</p>}
      {evaluation === undefined && !error && <p role="status">Loading latest run…</p>}
      {evaluation === null && <p>No runs yet. Run the benchmark to see results.</p>}
      {evaluation && <>
        <p>{evaluation.case_count} cases per strategy · Dataset {evaluation.dataset_version} · {displayDate(evaluation.created_at, true)}</p>
        <div className="evaluation-table"><table>
          <thead><tr><th scope="col">Strategy</th><th scope="col">Exact recall</th><th scope="col">Precision@K</th><th scope="col">Recall@K</th><th scope="col">Avg. input tokens</th><th scope="col">Budget violations</th><th scope="col">Scope violations</th></tr></thead>
          <tbody>{(Object.keys(strategies) as Strategy[]).map(key => {
            const entry = evaluation.metrics[key];
            return <tr key={key}><th scope="row">{strategies[key].name}</th><td>{percent(entry.exact_recall_accuracy)}</td><td>{percent(entry.retrieval_precision)}</td><td>{percent(entry.retrieval_recall)}</td><td>{decimal(entry.average_input_tokens)}</td><td>{entry.budget_violations}</td><td>{entry.isolation_violations}</td></tr>;
          })}</tbody>
        </table></div>
        <p className="small">Exact recall is scored on {evaluation.metrics.none.recall_scored} cases with expected answers. Precision is undefined when a strategy retrieves no saved records.</p>
      </>}
    </section>
    {evaluation && <section className="card guide-section">
      <div className="section-head benchmark-head"><div><h2>Case results</h2><p>Inspect expected answers and the saved records selected for each case.</p></div>
        <label className="inline-label">Strategy <span className="select-wrap"><select value={strategy} onChange={event => setStrategy(event.target.value as Strategy)}>{strategyOptions}</select><ChevronDown size={15} /></span></label>
      </div>
      <div className="context-list evaluation-cases">
        {evaluation.results.filter(item => item.strategy === strategy).map(item => <details key={item.case_id}>
          <summary>{item.case_id.replaceAll("-", " ")} <small>{item.category}</small></summary>
          <p>{item.rejected ? "Request rejected by the input budget." : item.reply}</p>
          {item.expected && <p>Expected {item.expected} · {item.recall_match ? "Matched" : "Missed"}</p>}
          <p>Relevant records {item.relevant.join(", ") || "None"} · Retrieved {item.retrieved.join(", ") || "None"}</p>
          {item.forbidden_retrieved.length > 0 && <p className="notice error">Unexpected retrieval {item.forbidden_retrieved.join(", ")}</p>}
        </details>)}
      </div>
    </section>}
  </div>;
}
