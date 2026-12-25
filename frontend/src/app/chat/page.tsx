"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { FormEvent, KeyboardEvent, Suspense, useEffect, useRef, useState } from "react";
import { ArrowRight, ArrowUp, BookOpenText, Check, ChevronDown, Copy, FileText, MessageCircle, Plus, Sparkles } from "lucide-react";
import { api, ChatMessage, ChatSession, Source } from "@/lib/api";
import MessageContent from "@/components/MessageContent";
import { useAuth } from "@/components/AuthProvider";

type ViewMessage = Pick<ChatMessage, "role" | "content" | "sources">;
const suggestions = [
  "Summarize the key concepts in my documents",
  "What does the documentation say about configuration?",
  "Compare related sections across my files",
];

function Citation({ source }: { source: Source }) {
  const [open, setOpen] = useState(false);
  return <div className="citation-card">
    <button onClick={() => setOpen(!open)} aria-expanded={open} className="citation-trigger">
      <span className="citation-icon"><FileText size={16} /></span>
      <span className="citation-details"><strong>{source.filename}</strong><small>Page {source.page_number ?? "not available"} · {source.section}</small></span>
      <ChevronDown size={16} className={open ? "rotate-180" : ""} />
    </button>
    {open && <div className="citation-excerpt"><span>SOURCE EXCERPT</span><p>{source.excerpt || "Excerpt unavailable for this saved conversation."}</p></div>}
  </div>;
}

function ChatWorkspace() {
  const { user } = useAuth();
  const search = useSearchParams();
  const router = useRouter();
  const selectedSession = search.get("session");
  const newToken = search.get("new");
  const [sessionId, setSessionId] = useState<string | undefined>();
  const [sessionMeta, setSessionMeta] = useState<ChatSession | null>(null);
  const [messages, setMessages] = useState<ViewMessage[]>([]);
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState<number | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!selectedSession) { setSessionId(undefined); setSessionMeta(null); setMessages([]); setError(""); setLoading(false); return; }
    let active = true;
    setLoading(true); setSessionMeta(null); setSessionId(undefined); setMessages([]); setError("");
    Promise.all([api.session(selectedSession), api.messages(selectedSession)]).then(([meta, items]) => {
      if (active) { setSessionMeta(meta); setMessages(items); setSessionId(selectedSession); }
    }).catch(e => { if (active) setError(e instanceof Error ? e.message : String(e)); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [selectedSession, newToken]);
  useEffect(() => {
    if (!selectedSession) return;
    const refreshDetails = () => { api.session(selectedSession).then(setSessionMeta).catch(() => {}); };
    window.addEventListener("lumio-data-updated", refreshDetails);
    return () => window.removeEventListener("lumio-data-updated", refreshDetails);
  }, [selectedSession]);
  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [messages, busy]);

  async function send(value: string) {
    const trimmed = value.trim();
    if (trimmed.length < 2 || busy || loading || sessionMeta?.view_only || selectedSession && !sessionMeta) return;
    setError(""); setQuestion(""); setBusy(true);
    setMessages(previous => [...previous, { role: "user", content: trimmed, sources: [] }]);
    try {
      const result = await api.ask(trimmed, sessionId);
      setMessages(previous => [...previous, { role: "assistant", content: result.answer, sources: result.sources }]);
      setSessionId(result.session_id);
      window.dispatchEvent(new Event("lumio-data-updated"));
      if (!sessionId) router.replace(`/chat?session=${encodeURIComponent(result.session_id)}`);
    } catch (e) {
      setMessages(previous => previous.slice(0, -1));
      setQuestion(trimmed);
      setError(e instanceof Error ? e.message : String(e));
    } finally { setBusy(false); }
  }

  function onSubmit(event: FormEvent<HTMLFormElement>) { event.preventDefault(); void send(question); }
  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); void send(question); }
  }
  async function copy(content: string, index: number) {
    await navigator.clipboard.writeText(content);
    setCopied(index); setTimeout(() => setCopied(null), 1800);
  }

  return <div className="chat-page page-enter">
    <div className="chat-heading"><div><div className="eyebrow"><span /> INTELLIGENT DOCUMENT CHAT</div><h1>{sessionMeta?.view_only ? sessionMeta.title : "Chat with your knowledge"}</h1>
      <p>{sessionMeta?.view_only ? `Shared by ${sessionMeta.owner_name}. You can read the full conversation and sources.` :
        "Ask a question. Get a grounded answer with sources you can inspect."}</p></div>
      <button className="outline-button" onClick={() => router.push(`/chat?new=${Date.now()}`)}><Plus size={16} /> New chat</button></div>
    <div className="chat-surface">
      <div className="chat-surface-header"><div><span className="assistant-avatar"><Sparkles size={19} /></span><span><strong>Lumio Assistant</strong><small>Document-grounded answers</small></span></div>
        <span className={`privacy-pill ${sessionMeta?.view_only ? "view-only-pill" : ""}`}><span /> {sessionMeta?.view_only ? "VIEW ONLY" : "YOUR WORKSPACE"}</span></div>
      <div className="chat-scroll" aria-live="polite">
        {loading ? <div className="chat-empty"><span className="empty-orb"><Sparkles size={28} /></span><p>Loading conversation…</p></div> :
          selectedSession && !sessionMeta ? <div className="chat-empty"><span className="empty-orb"><BookOpenText size={28} /></span>
            <h2>Conversation unavailable</h2><p>{error || "You do not have access to this conversation."}</p></div> : messages.length === 0 ?
          <div className="chat-empty"><span className="empty-orb"><Sparkles size={30} /></span><span className="empty-kicker">A NEW WAY TO EXPLORE YOUR FILES</span>
            <h2>Where should we begin?</h2><p>Ask anything about your uploaded documentation. Every answer includes traceable source references.</p>
            <div className="suggestion-grid">{suggestions.map(value => <button key={value} onClick={() => void send(value)} disabled={busy}>
              <MessageCircle size={17} /><span>{value}</span><ArrowRight size={15} /></button>)}</div>
            <Link href="/upload" className="empty-upload"><BookOpenText size={16} /> Need to add documents first?</Link>
          </div> : <div className="message-list">{messages.map((message, index) =>
            <article key={index} className={`message-row ${message.role === "user" ? "message-user" : "message-assistant"}`}>
              <div className="message-avatar">{message.role === "assistant" ? <Sparkles size={16} /> : user?.display_name.slice(0, 1).toUpperCase()}</div>
              <div className="message-main"><span className="message-author">{message.role === "assistant" ? "Lumio Assistant" : "You"}</span>
                <div className="message-body">{message.role === "assistant" ? <MessageContent content={message.content} /> : message.content}</div>
                {message.role === "assistant" && <><div className="message-tools"><button onClick={() => void copy(message.content, index)} title="Copy answer">
                  {copied === index ? <Check size={15} /> : <Copy size={15} />}{copied === index ? "Copied" : "Copy"}</button></div>
                  {message.sources.length > 0 && <div className="citation-list"><div className="citation-label"><BookOpenText size={15} /> SOURCES · {message.sources.length}</div>
                    {message.sources.map(source => <Citation source={source} key={source.chunk_id} />)}</div>}</>}
              </div>
            </article>)}
            {busy && <div className="message-row message-assistant"><div className="message-avatar"><Sparkles size={16} /></div><div className="message-main"><span className="message-author">Lumio Assistant</span><div className="typing-dots"><span /><span /><span /></div></div></div>}
            <div ref={bottomRef} /></div>}
      </div>
      {sessionMeta?.view_only ? <div className="view-only-notice">View Only · This conversation is shared with you. Only its owner can send messages or make changes.</div> :
      selectedSession && !sessionMeta ? <div className="view-only-notice">{loading ? "Loading permissions…" : error || "Conversation unavailable"}</div> :
      <div className="composer-wrap">{error && <div className="alert-error" role="alert">{error}</div>}
        <form className="composer" onSubmit={onSubmit}><textarea value={question} onChange={event => setQuestion(event.target.value)}
          onKeyDown={onKeyDown} placeholder="Ask about your documents…" rows={2} maxLength={2000} aria-label="Ask about your documents" disabled={loading} />
          <div className="composer-bottom"><span><Sparkles size={14} /> Grounded in your uploaded files</span>
            <button type="submit" disabled={busy || loading || question.trim().length < 2} aria-label="Send question"><ArrowUp size={18} /></button></div></form>
        <p className="composer-disclaimer">Lumio can make mistakes. Verify answers against the cited excerpts.</p>
      </div>}
    </div>
  </div>;
}

export default function ChatPage() {
  return <Suspense fallback={<div className="chat-page">Loading chat…</div>}><ChatWorkspace /></Suspense>;
}
