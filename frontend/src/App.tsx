import {
  Activity, BookOpen, Brain, ChevronRight, CircleHelp, Database, LayoutDashboard, MessageCircle,
  MessagesSquare, Moon, Pencil, Plus, ScanLine, Search, Settings, Split, Sun, Trash2,
} from "lucide-react";
import { lazy, Suspense, useEffect, useState, type FormEvent } from "react";
import { listAll, request, type Conversation, type Provider } from "./api";
import { displayDate } from "./content";
import { Analytics, Compare } from "./Evaluation";
import { Inspector } from "./Inspector";
import { MemoryManager } from "./MemoryManager";
import { Learning, Overview } from "./Overview";

const Chat = lazy(() => import("./Chat").then(module => ({ default: module.Chat })));

const navigation = [
  { label: "Overview", icon: LayoutDashboard },
  { label: "Chat", icon: MessageCircle },
  { label: "Memory Manager", icon: Database },
  { label: "Context Inspector", icon: ScanLine },
  { label: "Memory Comparison", icon: Split },
  { label: "Analytics", icon: Activity },
  { label: "Learning Center", icon: BookOpen },
  { label: "Settings", icon: Settings },
] as const;
type Page = typeof navigation[number]["label"];
type Theme = "light" | "dark";

export default function App() {
  const [page, setPage] = useState<Page>("Overview");
  const [theme, setTheme] = useState<Theme>(() => localStorage.getItem("chatmind-theme") === "dark" ? "dark" : "light");
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [providers, setProviders] = useState<{ id: Provider; models: string[] }[]>([]);
  const [connection, setConnection] = useState<"loading" | "ready" | "error">("loading");
  const [selected, setSelected] = useState<string>();
  const [reply, setReply] = useState<string>();
  const [error, setError] = useState("");
  const [filter, setFilter] = useState("");
  const [title, setTitle] = useState("");
  const [dialog, setDialog] = useState<"create" | "rename">();
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("chatmind-theme", theme);
  }, [theme]);

  async function load() {
    setConnection("loading");
    try {
      const [items, available] = await Promise.all([
        listAll<Conversation>("/conversations"), request<{ id: Provider; models: string[] }[]>("/providers"),
      ]);
      setConversations(items);
      setProviders(available);
      setConnection("ready");
    } catch {
      setConnection("error");
    }
  }
  useEffect(() => { void load(); }, []);

  function navigate(next: Page) {
    setError("");
    setPage(next);
    window.scrollTo(0, 0);
  }

  function openChat(id?: string) {
    if (id && id !== selected) { setSelected(id); setReply(undefined); }
    navigate("Chat");
  }

  function startChat() {
    setTitle(""); setError(""); setDialog("create");
  }

  function refreshConversations() {
    void listAll<Conversation>("/conversations").then(setConversations)
      .catch(() => setError("Could not refresh the conversation list."));
  }

  async function submitTitle(event: FormEvent) {
    event.preventDefault();
    if (!title.trim() || busy) return;
    setBusy(true); setError("");
    try {
      const item = await request<Conversation>(
        dialog === "create" ? "/conversations" : `/conversations/${selected}`,
        dialog === "create" ? "POST" : "PATCH", { title },
      );
      setConversations(items => [item, ...items.filter(value => value.id !== item.id)]);
      openChat(item.id);
      setDialog(undefined);
    } catch (value) { setError((value as Error).message); }
    finally { setBusy(false); }
  }

  async function deleteChat() {
    if (!selected || !window.confirm("Delete this conversation, its messages, and its saved memories?")) return;
    setBusy(true); setError("");
    try {
      await request(`/conversations/${selected}`, "DELETE");
      setConversations(items => items.filter(item => item.id !== selected));
      setSelected(undefined); setReply(undefined);
    } catch (value) { setError((value as Error).message); }
    finally { setBusy(false); }
  }

  const current = conversations.find(item => item.id === selected);
  const showDialogError = dialog ? error : "";
  const ThemeIcon = theme === "dark" ? Sun : Moon;

  return <div className="app-shell">
    <a href="#main-content" className="skip-link">Skip to content</a>
    <aside className="sidebar">
      <button className="brand" onClick={() => navigate("Overview")} aria-label="ChatMind home">
        <span className="brand-mark"><Brain size={23} strokeWidth={1.8} /></span>
        <span><strong>ChatMind</strong><small>Memory workbench</small></span>
      </button>
      <button className="primary sidebar-action" onClick={startChat}><Plus size={18} /> New conversation</button>
      <nav aria-label="Workspace">
        <p className="nav-label">WORKSPACE</p>
        {navigation.map(({ label, icon: Icon }) => <button className={`nav-item ${page === label ? "active" : ""}`} aria-current={page === label ? "page" : undefined} key={label} onClick={() => navigate(label)}><Icon size={18} />{label}</button>)}
      </nav>
      <div className="sidebar-footer">
        <span className="footer-icon"><CircleHelp size={19} /></span>
        <div><strong>First time here?</strong><button className="text-button" onClick={() => navigate("Learning Center")}>Read the quick guide <ChevronRight size={14} /></button></div>
      </div>
    </aside>

    <main id="main-content" className="main">
      <header className="topbar">
        <span className="breadcrumb"><span>Workspace</span><ChevronRight size={15} /><strong>{page}</strong></span>
        <div className="top-actions">
          <span className={`status ${connection}`}><span />{connection === "ready" ? "Backend connected" : connection === "error" ? "Backend offline" : "Connecting"}</span>
          <button className="icon-button theme-toggle" aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} mode`} onClick={() => setTheme(theme === "dark" ? "light" : "dark")}><ThemeIcon size={19} /></button>
        </div>
      </header>
      {connection === "error" && <div className="notice error connection-error" role="alert">Start the local ChatMind API to load your workspace. <button className="text-button" onClick={() => void load()}>Retry connection</button></div>}
      {error && !dialog && <p className="notice error connection-error" role="alert">{error}</p>}
      {page === "Overview" && <Overview conversations={conversations} connected={connection === "ready"} openChat={openChat} openGuide={() => navigate("Learning Center")} newChat={startChat} />}
      {page === "Chat" && <div className="content-width workspace">
        <section className="card conversation-list" aria-label="Conversations">
          <div className="section-head"><h2>Conversations</h2><button className="icon-button" onClick={startChat} aria-label="New chat"><Plus size={18} /></button></div>
          <label className="search-field"><Search size={16} /><input aria-label="Search conversations" placeholder="Search conversations" value={filter} onChange={event => setFilter(event.target.value)} /></label>
          <div className="conversation-items">
            {conversations.filter(item => item.title.toLowerCase().includes(filter.toLowerCase())).map(item => <button key={item.id} onClick={() => openChat(item.id)} className={`conversation-item ${item.id === selected ? "chosen" : ""}`} aria-pressed={item.id === selected}><MessageCircle size={17} /><span><strong>{item.title}</strong><small>{displayDate(item.updated_at)}</small></span></button>)}
            {!conversations.some(item => item.title.toLowerCase().includes(filter.toLowerCase())) && <p className="muted small">{filter ? "No matches" : "No conversations yet"}</p>}
          </div>
          {current && <div className="conversation-actions">
            <button className="text-button" disabled={busy} onClick={() => { setTitle(current.title); setError(""); setDialog("rename"); }}><Pencil size={15} /> Rename</button>
            <button className="text-button danger" disabled={busy} onClick={() => void deleteChat()}><Trash2 size={15} /> Delete</button>
          </div>}
        </section>
        <Suspense fallback={<p className="notice" role="status">Loading chat…</p>}><Chat key={selected ?? ""} conversation={current} providers={providers} newChat={startChat} changed={refreshConversations} selectedReply={reply} selectReply={setReply} /></Suspense>
      </div>}
      {page === "Memory Manager" && <MemoryManager conversations={conversations} selected={selected} newChat={startChat} invalidateInspector={() => setReply(undefined)} />}
      {page === "Context Inspector" && <div className="content-width standard-page inspector-page"><Inspector messageId={reply} />
        {!reply && <button className="secondary" onClick={() => openChat()}><MessagesSquare size={18} /> Open Chat</button>}
      </div>}
      {page === "Memory Comparison" && <Compare conversations={conversations} selected={selected} openChat={() => openChat()} />}
      {page === "Analytics" && <Analytics />}
      {page === "Learning Center" && <Learning newChat={startChat} />}
      {page === "Settings" && <div className="content-width standard-page">
        <div className="page-intro"><span className="icon-tile violet"><Settings size={22} /></span><h1>Settings</h1><p>Manage your workspace appearance and see the providers configured in the backend.</p></div>
        <section className="card guide-section"><h2>Appearance</h2><div className="segmented">
          <button aria-pressed={theme === "light"} onClick={() => setTheme("light")}><Sun size={18} /> Light</button>
          <button aria-pressed={theme === "dark"} onClick={() => setTheme("dark")}><Moon size={18} /> Dark</button>
        </div></section>
        <section className="card guide-section"><h2>Model providers</h2><p>Select a provider in each chat’s conversation settings.</p>
          {providers.length ? <ul>{providers.map(item => <li key={item.id}><strong>{item.id === "mock" ? "Mock" : "Ollama"}</strong> · {item.models.join(", ")}</li>)}</ul> : <p>Provider availability appears when the backend connects.</p>}
        </section>
      </div>}
    </main>

    {dialog && <TitleDialog title={title} setTitle={setTitle} mode={dialog} busy={busy} error={showDialogError} submit={submitTitle} close={() => { setDialog(undefined); setError(""); }} />}
  </div>;
}

function TitleDialog({ title, setTitle, mode, busy, error, submit, close }: {
  title: string; setTitle: (value: string) => void; mode: "create" | "rename";
  busy: boolean; error: string; submit: (event: FormEvent) => void; close: () => void;
}) {
  return <dialog className="title-dialog" ref={element => { if (element && !element.open) element.showModal(); }}
    aria-labelledby="title-dialog-heading" onCancel={event => { event.preventDefault(); if (!busy) close(); }}>
    <form className="stack-form" onSubmit={submit}>
      <h2 id="title-dialog-heading">{mode === "create" ? "New conversation" : "Rename conversation"}</h2>
      <label>Conversation title<input autoFocus required maxLength={120} placeholder="e.g. Memory recall experiment" value={title} onChange={event => setTitle(event.target.value)} /></label>
      {error && <p className="notice error" role="alert">{error}</p>}
      <div className="dialog-actions"><button className="secondary" type="button" disabled={busy} onClick={close}>Cancel</button><button className="primary" disabled={busy || !title.trim()}>{mode === "create" ? "Create conversation" : "Save title"}</button></div>
    </form>
  </dialog>;
}
