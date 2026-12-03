import { ChevronDown, Database, Plus, Trash2 } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { listAll, request, type Category, type Conversation, type Memory } from "./api";
import { displayDate } from "./content";

export function MemoryManager({ conversations, selected, newChat, invalidateInspector }: {
  conversations: Conversation[];
  selected?: string;
  newChat: () => void;
  invalidateInspector: () => void;
}) {
  const [memories, setMemories] = useState<Memory[]>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [filter, setFilter] = useState("");
  const [draft, setDraft] = useState("");
  const [origin, setOrigin] = useState(selected ?? conversations[0]?.id ?? "");
  const [category, setCategory] = useState<Category>("preference");

  useEffect(() => {
    let live = true;
    listAll<Memory>("/memories").then(value => { if (live) setMemories(value); })
      .catch(value => { if (live) setError(value.message); });
    return () => { live = false; };
  }, []);

  const conversationNames = new Map(conversations.map(item => [item.id, item.title]));

  async function mutate(operation: () => Promise<void>) {
    setBusy(true); setError("");
    try { await operation(); }
    catch (value) { setError((value as Error).message); }
    finally { setBusy(false); }
  }

  function save(event: FormEvent) {
    event.preventDefault();
    void mutate(async () => {
      const memory = await request<Memory>("/memories", "POST", { content: draft, conversation_id: origin, category });
      setMemories(items => [memory, ...(items ?? [])]); setDraft("");
    });
  }

  function changeSharing(memory: Memory) {
    if (!memory.shared_at && !window.confirm("Approve this memory for conversations that enable shared retrieval?")) return;
    void mutate(async () => {
      const updated = await request<Memory>(`/memories/${memory.id}/sharing`, "PUT", { approved: !memory.shared_at });
      setMemories(items => items?.map(item => item.id === memory.id ? updated : item));
    });
  }

  function remove(memory: Memory) {
    if (!window.confirm("Delete this saved memory? Information already present in chat messages stays in those messages.")) return;
    void mutate(async () => {
      await request(`/memories/${memory.id}`, "DELETE");
      setMemories(items => items?.filter(item => item.id !== memory.id));
      invalidateInspector();
    });
  }

  return <div className="content-width standard-page">
    <div className="page-intro"><span className="icon-tile mint"><Database size={22} /></span><h1>Memory Manager</h1><p>Save facts and preferences for retrieval, and control where they can be used.</p></div>
    {error && <p className="notice error" role="alert">{error}</p>}
    <div className="manager-layout">
      <section className="card guide-section">
        <div className="section-head"><div><h2>Saved memories</h2><p>Review source conversations and sharing permissions.</p></div></div>
        <label className="filter-label">Filter memories<input placeholder="Search saved text" value={filter} onChange={event => setFilter(event.target.value)} /></label>
        {memories === undefined && !error && <p className="notice" role="status">Loading memories…</p>}
        {memories?.length === 0 && <div className="empty"><span className="icon-tile mint"><Database size={21} /></span><strong>No saved memories yet</strong><p>Save a preference or fact to test retrieval.</p></div>}
        {memories && memories.length > 0 && !memories.some(item => item.content.toLowerCase().includes(filter.toLowerCase())) && <p className="notice">No memories match your search.</p>}
        {memories?.filter(item => item.content.toLowerCase().includes(filter.toLowerCase())).map(memory => <article className="memory-item" key={memory.id}>
          <div><span className="pill">{memory.category}</span> <span className="pill">{memory.shared_at ? "Sharing approved" : "Conversation only"}</span></div>
          <p>{memory.content}</p>
          <small>{conversationNames.get(memory.conversation_id) ?? "Conversation"} · {displayDate(memory.created_at)} · {memory.embedding_model}</small>
          <div className="memory-actions">
            <button className="secondary" disabled={busy} onClick={() => changeSharing(memory)}>{memory.shared_at ? "Revoke sharing" : "Approve sharing"}</button>
            <button className="icon-button danger" aria-label={`Delete memory: ${memory.content}`} disabled={busy} onClick={() => remove(memory)}><Trash2 size={17} /></button>
          </div>
        </article>)}
      </section>
      <section className="card guide-section new-memory">
        <h2>Save a memory</h2>
        {conversations.length ? <form className="stack-form" onSubmit={save}>
          <label>Source conversation<span className="select-wrap"><select required value={origin} onChange={event => setOrigin(event.target.value)}>
            <option value="" disabled>Select a conversation</option>{conversations.map(item => <option value={item.id} key={item.id}>{item.title}</option>)}
          </select><ChevronDown size={15} /></span></label>
          <label>Category<span className="select-wrap"><select value={category} onChange={event => setCategory(event.target.value as Category)}>
            <option value="preference">Preference</option><option value="fact">Fact</option><option value="project">Project</option><option value="other">Other</option>
          </select><ChevronDown size={15} /></span></label>
          <label>Memory text<textarea required maxLength={1000} rows={4} placeholder="My preferred programming language is Python." value={draft} onChange={event => setDraft(event.target.value)} /></label>
          <button className="primary" disabled={busy || !draft.trim() || !origin}><Plus size={17} /> Save memory</button>
        </form> : <div className="empty"><p>Create a conversation to give this memory a source.</p><button className="secondary" onClick={newChat}>New conversation</button></div>}
      </section>
    </div>
  </div>;
}
