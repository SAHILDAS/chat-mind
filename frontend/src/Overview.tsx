import {
  Activity, BookOpen, Brain, ChevronRight, CircleHelp, Database, Gauge,
  MessageCircle, MessagesSquare, Plus, ScanLine, Sparkles,
} from "lucide-react";
import { useEffect, useState } from "react";
import { request, type Conversation, type Summary } from "./api";
import { displayDate, strategies } from "./content";

export function Overview({ conversations, openChat, openGuide, newChat, connected }: {
  conversations: Conversation[];
  openChat: (id?: string) => void;
  openGuide: () => void;
  newChat: () => void;
  connected: boolean;
}) {
  const [stats, setStats] = useState<Summary>();
  const [statsError, setStatsError] = useState(false);
  useEffect(() => {
    let active = true;
    if (!connected) return;
    request<Summary>("/analytics/summary")
      .then(value => { if (active) setStats(value); })
      .catch(() => { if (active) setStatsError(true); });
    return () => { active = false; };
  }, [connected]);
  const metrics = [
    { name: "Conversations", value: stats?.conversations, icon: MessagesSquare, tone: "violet", note: "Saved chat sessions" },
    { name: "Saved memories", value: stats?.memories, icon: Database, tone: "mint", note: "Across all conversations" },
    { name: "Inspected turns", value: stats?.inspected_turns, icon: ScanLine, tone: "blue", note: "Replies with context reports" },
    { name: "Avg. input tokens", value: stats?.average_input_tokens == null ? undefined : Math.round(stats.average_input_tokens), icon: Gauge, tone: "amber", note: "Estimated per inspected turn" },
  ];
  return (
    <div className="overview content-width">
      <section className="hero">
        <div className="hero-copy">
          <span className="hero-kicker"><Sparkles size={15} /> CONVERSATIONAL AI WORKBENCH</span>
          <h1>Explore how AI<br />remembers.</h1>
          <p>Chat with a model, switch memory strategies, and see what goes into every reply.</p>
          <div className="hero-actions">
            <button className="primary" onClick={newChat}><Plus size={17} /> Start a conversation</button>
            <button className="secondary" onClick={openGuide}><BookOpen size={17} /> Open the guide</button>
          </div>
        </div>
        <div className="hero-art" aria-hidden="true">
          <div className="orbit orbit-large" /><div className="orbit orbit-medium" /><div className="orbit orbit-small" />
          <div className="orbit-core"><Brain size={76} strokeWidth={1.15} /></div>
          <div className="orbit-node node-chat"><MessageCircle size={21} /></div>
          <div className="orbit-node node-data"><Database size={20} /></div>
          <div className="orbit-node node-context"><ScanLine size={20} /></div>
          <span className="star star-one">✦</span><span className="star star-two">✧</span><span className="star star-three">✦</span>
        </div>
      </section>
      <section className="metrics" aria-label="Workspace metrics">
        {metrics.map(({ name, value, icon: Icon, tone, note }) => (
          <article className="card metric" key={name}>
            <div className="metric-top"><span>{name}</span><span className={`icon-tile ${tone}`}><Icon size={17} /></span></div>
            <strong>{value?.toLocaleString() ?? "—"}</strong>
            <span className="muted">{note}</span>
          </article>
        ))}
      </section>
      {statsError && <p className="notice error" role="alert">Workspace metrics could not be loaded.</p>}
      <section className="overview-bottom">
        <article className="card recent">
          <div className="section-head"><div><h2>Recent conversations</h2><p>Pick up where you left off.</p></div>
            <button className="text-button" onClick={() => openChat()}>View all <ChevronRight size={16} /></button>
          </div>
          {conversations.length ? conversations.slice(0, 4).map(item => (
            <button className="recent-row" key={item.id} onClick={() => openChat(item.id)}>
              <span className="icon-tile violet"><MessageCircle size={17} /></span>
              <span><strong>{item.title}</strong><small>{displayDate(item.updated_at, true)}</small></span>
              <ChevronRight size={16} />
            </button>
          )) : <div className="empty recent-empty"><span className="icon-tile violet"><MessagesSquare size={20} /></span><strong>No conversations yet</strong><p>Your chats will appear here after you start one.</p></div>}
        </article>
        <article className="card quick-guide">
          <div className="section-head"><div><h2>How ChatMind works</h2><p>Follow the path from message to reply.</p></div></div>
          <div className="flow-step"><span className="icon-tile violet"><MessageCircle size={17} /></span><div><strong>Send a message</strong><p>Start with a detail you want to recall later.</p></div></div>
          <div className="flow-step"><span className="icon-tile mint"><Brain size={17} /></span><div><strong>Choose a memory strategy</strong><p>Decide which history or saved facts to include.</p></div></div>
          <div className="flow-step"><span className="icon-tile blue"><Activity size={17} /></span><div><strong>Inspect the context</strong><p>See the selected sources and estimated tokens.</p></div></div>
        </article>
      </section>
      <section className="strategies">
        <div className="section-head"><div><h2>Memory strategies</h2><p>Explore how each strategy supplies context.</p></div><button className="text-button" onClick={openGuide}><CircleHelp size={16} /> Learn more</button></div>
        <div className="strategy-grid">
          {Object.values(strategies).map(({ name, detail, icon: Icon, tone }) => <article className="card strategy" key={name}><span className={`icon-tile ${tone}`}><Icon size={19} /></span><h3>{name}</h3><p>{detail}</p></article>)}
        </div>
      </section>
    </div>
  );
}

export function Learning({ newChat }: { newChat: () => void }) {
  return <div className="content-width standard-page">
    <div className="page-intro"><span className="icon-tile violet"><BookOpen size={22} /></span><h1>Learning Center</h1><p>Understand the difference between saving information and supplying it to a model.</p></div>
    <section className="card guide-section">
      <h2>Run your first recall experiment</h2>
      <ol>
        <li>Start a conversation and send <code>My preferred programming language is Python.</code></li>
        <li>Keep <strong>No memory</strong> selected and ask <code>What is my preferred programming language?</code> Mock should reply with “Unknown”.</li>
        <li>Choose <strong>Sliding window</strong>, ask the same question, and open <strong>Inspect context</strong> on the reply to find the original turn.</li>
        <li>Save the preference in <strong>Memory Manager</strong>, then select <strong>Semantic memory</strong> in Chat. Ask again and look for the saved memory and score.</li>
      </ol>
      <button className="primary" onClick={newChat}><Plus size={17} /> Try it in Chat</button>
    </section>
    <div className="guide-grid">
      <section className="card guide-section"><h2>What the model receives</h2><p>Each request contains the current question and instructions. The chosen strategy adds selected history, a summary, or saved facts. The Context Inspector lists the messages supplied by ChatMind and their estimated token count.</p></section>
      <section className="card guide-section"><h2>Embeddings and retrieval</h2><p>Retrieval ranks saved records by vector similarity. The default encoder uses word overlap. With a configured MiniLM model, similar meanings can be retrieved even when the wording differs. A high match score measures similarity.</p></section>
      <section className="card guide-section"><h2>Scope and privacy</h2><p>New memories belong to their source conversation. Sharing requires approval on the record and opt-in from the receiving chat. Deleting a memory removes it from future retrieval. Earlier transcripts can still contain the same detail.</p></section>
      <section className="card guide-section"><h2>Future possibilities</h2><p>Use Memory Comparison to test strategies on the same question and Analytics to review benchmark results. Future extensions include hybrid memory, editable summaries, suggested memories with an approval step, and a broader provider selection.</p></section>
    </div>
  </div>;
}
