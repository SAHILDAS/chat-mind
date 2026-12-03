import { ScanLine, X } from "lucide-react";
import { useEffect, useState } from "react";
import { request, type ContextReport } from "./api";
import { strategies } from "./content";

const labels = {
  system: "System instructions", current: "Current message",
  history: "Previous message", summary: "Conversation summary", memory: "Retrieved memory",
};

export function Inspector({ messageId, close }: { messageId?: string; close?: () => void }) {
  const [report, setReport] = useState<ContextReport>();
  const [error, setError] = useState("");
  useEffect(() => {
    let live = true;
    setReport(undefined);
    setError("");
    if (messageId) {
      request<ContextReport>(`/context/${messageId}`)
        .then(value => { if (live) setReport(value); })
        .catch(value => { if (live) setError(value.message); });
    }
    return () => { live = false; };
  }, [messageId]);

  return <section className="card inspector" aria-label="Context Inspector">
    <div className="section-head"><div><h2><ScanLine size={19} /> Context Inspector</h2><p>Messages sent with the selected reply.</p></div>
      {close && <button className="icon-button" onClick={close} aria-label="Close inspector"><X size={19} /></button>}
    </div>
    {!messageId && <div className="empty"><span className="icon-tile blue"><ScanLine size={21} /></span><strong>No reply selected</strong><p>Choose Inspect context on an assistant message.</p></div>}
    {messageId && !report && !error && <p className="notice" role="status">Loading context…</p>}
    {error && <p className="notice error" role="alert">{error}</p>}
    {report && <>
      <div className="budget">
        <div className="budget-label"><strong>Estimated input</strong><span>{report.estimated_input_tokens.toLocaleString()} / {report.input_budget.toLocaleString()} tokens</span></div>
        <progress value={report.utilization} max={1} aria-label="Context utilization" />
        <p>{strategies[report.strategy].name} · {report.provider === "mock" ? "Mock" : "Ollama"}</p>
        <p>{report.reserved_output_tokens} reserved for output · {report.safety_margin} safety margin</p>
        {report.retrieval_backend && <p>Retrieval engine {report.retrieval_backend === "pgvector" ? "pgvector" : "Python"}</p>}
        {report.generation_ms != null && <p>Generation time {report.generation_ms.toFixed(1)} ms</p>}
      </div>
      {report.warnings.map(warning => <p className="notice" key={warning}>{warning}</p>)}
      <div className="context-list">
        {report.entries.map((entry, index) => <details key={`${entry.kind}-${index}`} open={entry.kind === "memory" || entry.kind === "current"}>
          <summary><span>{labels[entry.kind]}</span><small>{entry.estimated_tokens} tokens</small></summary>
          <p className="context-content">{entry.content}</p>
          {entry.score !== null && <span className="pill">Similarity {entry.score.toFixed(3)}</span>}
          <small className="muted context-role">Role {entry.role}</small>
        </details>)}
      </div>
      {report.excluded.length > 0 && <details className="excluded"><summary>Excluded items ({report.excluded.length})</summary>
        <ul>{report.excluded.map((entry, index) => <li key={index}>{entry.kind} · {entry.reason} · <code>{entry.source_id}</code></li>)}</ul>
      </details>}
    </>}
  </section>;
}
