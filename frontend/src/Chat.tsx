import {
  Bot, ChevronDown, Copy, Download, MessageCircle, Plus, RotateCw, ScanLine, Send,
  Settings2, Square,
} from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";
import Markdown from "react-markdown";
import rehypeHighlight from "rehype-highlight";
import { listAll, request, streamMessage, type Conversation, type Message, type Provider, type Settings, type Strategy, type Turn } from "./api";
import { displayDate, strategies } from "./content";
import { Inspector } from "./Inspector";

export function Chat({ conversation, providers, newChat, changed, selectedReply, selectReply }: {
  conversation?: Conversation;
  providers: { id: Provider; models: string[] }[];
  newChat: () => void;
  changed: () => void;
  selectedReply?: string;
  selectReply: (id?: string) => void;
}) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [settings, setSettings] = useState<Settings>();
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [pending, setPending] = useState("");
  const [partial, setPartial] = useState("");
  const [optionsOpen, setOptionsOpen] = useState(false);
  const controller = useRef<AbortController | null>(null);
  const bottom = useRef<HTMLDivElement>(null);
  const active = useRef(true);
  const path = conversation ? `/conversations/${conversation.id}` : undefined;

  useEffect(() => {
    active.current = true;
    let live = true;
    if (path) Promise.all([listAll<Message>(`${path}/messages`), request<Settings>(`${path}/settings`)])
      .then(([history, config]) => { if (live) { setMessages(history); setSettings(config); } })
      .catch(value => { if (live) setError(value.message); });
    return () => { live = false; active.current = false; controller.current?.abort(); };
  }, [path]);

  useEffect(() => { if (pending || messages.length) bottom.current?.scrollIntoView?.({ block: "nearest" }); }, [pending, messages, partial]);

  if (!conversation || !path) return <div className="card empty chat-placeholder">
    <span className="icon-tile violet"><MessageCircle size={23} /></span><h2>Choose a conversation</h2>
    <p>Open an existing chat or start a conversation to try memory strategies.</p>
    <button className="primary" onClick={newChat}><Plus size={17} /> New conversation</button>
  </div>;

  const current = conversation;

  async function updateSettings(changes: Partial<Settings>) {
    if (!settings) return;
    setBusy(true);
    setError("");
    try { setSettings(await request<Settings>(`${path}/settings`, "PUT", { ...settings, ...changes })); }
    catch (value) { setError((value as Error).message); }
    finally { setBusy(false); }
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const content = draft.trim();
    if (!content || busy || !settings) return;
    setBusy(true); setError(""); setNotice(""); setDraft(""); setPending(content); setPartial("");
    const abort = new AbortController();
    const streaming = settings.provider === "mock";
    if (streaming) controller.current = abort;
    try {
      const turn = streaming
        ? await streamMessage(current.id, content, abort.signal, text => setPartial(old => old + text))
        : await request<Turn>(`${path}/messages`, "POST", { content });
      if (active.current) {
        setMessages(items => [...items, turn.user, turn.assistant]);
        if (selectedReply) selectReply(turn.assistant.id);
        changed();
      }
    } catch (value) {
      if (active.current) {
        if (abort.signal.aborted) {
          try {
            const history = await listAll<Message>(`${path}/messages`);
            setMessages(history);
            if (history.length === messages.length) { setDraft(content); setNotice("Generation stopped."); }
            else { setNotice("The reply finished before the stop request reached the server."); changed(); }
          } catch (refreshError) {
            setDraft(content);
            setError((refreshError as Error).message);
          }
        } else { setError((value as Error).message); setDraft(content); }
      }
    } finally {
      controller.current = null;
      if (active.current) { setBusy(false); setPending(""); setPartial(""); }
    }
  }

  async function regenerate(id: string) {
    setBusy(true); setError(""); setNotice("");
    try {
      const turn = await request<Turn>(`${path}/messages/${id}/regenerate`, "POST");
      if (active.current) {
        setMessages(items => [...items.slice(0, -2), turn.user, turn.assistant]);
        if (selectedReply) selectReply(turn.assistant.id);
      }
      changed();
    } catch (value) { setError((value as Error).message); }
    finally { setBusy(false); }
  }

  async function copy(content: string) {
    try { await navigator.clipboard.writeText(content); setNotice("Message copied."); }
    catch { setError("Clipboard access is unavailable."); }
  }

  function exportChat() {
    const url = URL.createObjectURL(new Blob([JSON.stringify({ conversation: current, messages }, null, 2)], { type: "application/json" }));
    const link = document.createElement("a");
    link.href = url; link.download = `chatmind-${current.id}.json`; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return <div className={`chat-layout ${selectedReply ? "with-inspector" : ""}`}>
    <section className="card chat-panel">
      <header className="chat-header">
        <div><h1>{current.title}</h1><p>{settings?.provider === "ollama" ? (providers.find(item => item.id === "ollama")?.models[0] ?? "Ollama unavailable") : "Mock · simulated replies"}</p></div>
        <div className="chat-tools">
          <button aria-label="Export conversation" title="Export conversation" className="icon-button" onClick={exportChat} disabled={!settings || busy}><Download size={19} /></button>
          <button className="icon-button" aria-label="Conversation settings" aria-expanded={optionsOpen} onClick={() => setOptionsOpen(!optionsOpen)}><Settings2 size={20} /></button>
          <button className="icon-button" aria-label="Show context inspector" onClick={() => selectReply([...messages].reverse().find(item => item.role === "assistant")?.id)} disabled={!messages.some(item => item.role === "assistant")}><ScanLine size={20} /></button>
        </div>
      </header>
      {settings && <div className="chat-config">
        <label className="inline-label">Memory strategy <span className="select-wrap"><select value={settings.memory_strategy} disabled={busy} onChange={event => void updateSettings({ memory_strategy: event.target.value as Strategy })}>
          {Object.entries(strategies).map(([key, value]) => <option key={key} value={key}>{value.name}</option>)}
        </select><ChevronDown size={15} /></span></label>
        {optionsOpen && <form className="settings-form" key={JSON.stringify(settings)} onSubmit={event => {
          event.preventDefault();
          const data = new FormData(event.currentTarget);
          void updateSettings({
            provider: data.get("provider") as Provider, context_window: Number(data.get("context")),
            window_turns: Number(data.get("turns")), top_k: Number(data.get("top")),
            similarity_threshold: Number(data.get("similarity")), shared_memory_enabled: data.has("shared"),
          });
        }}>
          <label>Provider<span className="select-wrap"><select name="provider" defaultValue={settings.provider}>
            {!providers.some(item => item.id === settings.provider) && <option value={settings.provider}>{settings.provider} unavailable</option>}
            {providers.map(item => <option key={item.id} value={item.id}>{item.id === "mock" ? "Mock" : "Ollama"}</option>)}
          </select><ChevronDown size={15} /></span></label>
          <label>Context window<input name="context" type="number" min="512" max="32768" defaultValue={settings.context_window} required /></label>
          <label>Recent turns<input name="turns" type="number" min="1" max="20" defaultValue={settings.window_turns} required /></label>
          <label>Top-K memories<input name="top" type="number" min="1" max="20" defaultValue={settings.top_k} required /></label>
          <label>Min. similarity<input name="similarity" type="number" min="0" max="1" step="any" defaultValue={settings.similarity_threshold} required /></label>
          <label className="check-label"><input name="shared" type="checkbox" defaultChecked={settings.shared_memory_enabled} /> Use approved shared memories</label>
          <button className="secondary" disabled={busy}>Save settings</button>
        </form>}
      </div>}
      <div className="transcript" aria-label="Chat transcript">
        {!settings && !error && <p className="notice" role="status">Loading conversation…</p>}
        {settings && messages.length === 0 && !pending && <div className="empty"><span className="icon-tile violet"><Bot size={25} /></span><h2>Start with something to remember</h2><p>Tell the model a detail, then ask about it under a different memory strategy.</p><button className="secondary" onClick={() => setDraft("My preferred programming language is Python.")}>Use an example message</button></div>}
        {messages.map((item, index) => <article className={`message ${item.role}`} key={item.id}>
          <div className="message-meta"><strong>{item.role === "user" ? "You" : "Assistant"}</strong><time dateTime={item.created_at}>{displayDate(item.created_at, true)}</time></div>
          <div className="message-body"><Markdown skipHtml disallowedElements={["img"]} rehypePlugins={[rehypeHighlight]}>{item.content}</Markdown></div>
          <div className="message-actions">
            <button className="text-button" onClick={() => void copy(item.content)}><Copy size={14} /> Copy</button>
            {item.role === "assistant" && <button className="text-button" onClick={() => selectReply(item.id)}><ScanLine size={15} /> Inspect context</button>}
            {item.role === "assistant" && index === messages.length - 1 && <button className="text-button" onClick={() => void regenerate(item.id)} disabled={busy || !settings}><RotateCw size={14} /> Regenerate</button>}
          </div>
        </article>)}
        {pending && <article className="message user"><div className="message-meta"><strong>You</strong></div><div className="message-body">{pending}</div></article>}
        {pending && <article className="message assistant"><div className="message-meta"><strong>Assistant</strong></div><div className="message-body">{partial || "Generating…"}</div></article>}
        <div ref={bottom} />
      </div>
      <div className="composer-area">
        {error && <p className="notice error" role="alert">{error}</p>}
        {notice && <p className="notice" role="status">{notice}</p>}
        <form className="composer" onSubmit={submit}>
          <textarea aria-label="Message" placeholder="Type a message…" value={draft} maxLength={12000} rows={2} onChange={event => setDraft(event.target.value)}
            onKeyDown={event => { if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) { event.preventDefault(); event.currentTarget.form?.requestSubmit(); } }} />
          {busy && pending && settings?.provider === "mock"
            ? <button className="secondary" type="button" onClick={() => controller.current?.abort()}><Square size={15} /> Stop</button>
            : <button className="primary" disabled={!settings || busy || !draft.trim()}><Send size={16} /> Send</button>}
        </form>
      </div>
    </section>
    {selectedReply && <Inspector messageId={selectedReply} close={() => selectReply()} />}
  </div>;
}
