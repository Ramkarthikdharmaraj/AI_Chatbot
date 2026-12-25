"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import { ArrowUp, FileText, Sparkles, X } from "lucide-react";
import MessageContent from "./MessageContent";
import type { Source } from "@/lib/api";

type PublicWebsite = { id: string; name: string; logo_url: string | null; primary_color: string;
  welcome_message: string; position: "bottom-right" | "bottom-left" };
type WidgetMessage = { role: "user" | "assistant"; content: string; sources: Source[] };
type Init = { type: "lumio:init"; siteId: string; token: string; apiBase: string; website: PublicWebsite };

export default function EmbeddedChat({ websiteId }: { websiteId: string }) {
  const [site, setSite] = useState<PublicWebsite | null>(null);
  const [token, setToken] = useState("");
  const [apiBase, setApiBase] = useState("");
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<WidgetMessage[]>([]);
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const initializedToken = useRef("");

  useEffect(() => {
    if (!document.referrer) return;
    let parentOrigin: string;
    try { parentOrigin = new URL(document.referrer).origin; } catch (_) { return; }
    function receive(event: MessageEvent<Init>) {
      if (event.source !== window.parent || event.data?.type !== "lumio:init" || event.data.siteId !== websiteId) return;
      if (parentOrigin !== "*" && event.origin !== parentOrigin) return;
      if (!event.data.token || event.data.website?.id !== websiteId) return;
      if (initializedToken.current === event.data.token) return;
      initializedToken.current = event.data.token;
      try {
        const target = new URL(event.data.apiBase);
        if (target.protocol !== "https:" && !(target.protocol === "http:" &&
            ["localhost", "127.0.0.1"].includes(target.hostname))) return;
        setApiBase(target.origin);
        let saved: string | null = null;
        try { saved = sessionStorage.getItem(`lumio-visitor:${websiteId}`); } catch (_) { /* storage is optional */ }
        if (saved) {
          try {
            const previous = JSON.parse(saved) as { token: string; conversationId: string };
            if (previous.token && previous.conversationId) {
              fetch(`${target.origin}/public/chat/conversations/${previous.conversationId}/messages`, {
                headers: { Authorization: `Bearer ${previous.token}` }, credentials: "omit", cache: "no-store",
              }).then(async response => {
                if (!response.ok) throw new Error("Previous website session expired");
                const items = await response.json() as WidgetMessage[];
                setMessages(items); setConversationId(previous.conversationId); setToken(previous.token);
              }).catch(() => { try { sessionStorage.removeItem(`lumio-visitor:${websiteId}`); } catch (_) {} setToken(event.data.token); });
            } else setToken(event.data.token);
          } catch (_) { try { sessionStorage.removeItem(`lumio-visitor:${websiteId}`); } catch (_) {} setToken(event.data.token); }
        } else setToken(event.data.token);
      } catch (_) { return; }
      setSite(event.data.website);
    }
    window.addEventListener("message", receive);
    window.parent.postMessage({ type: "lumio:ready", siteId: websiteId }, parentOrigin);
    return () => window.removeEventListener("message", receive);
  }, [websiteId]);

  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const value = question.trim();
    if (!token || !apiBase || busy || value.length < 2) return;
    setBusy(true); setError(""); setQuestion("");
    setMessages(previous => [...previous, { role: "user", content: value, sources: [] }]);
    try {
      const response = await fetch(`${apiBase}/public/chat/ask`, {
        method: "POST", cache: "no-store", credentials: "omit",
        headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
        body: JSON.stringify({ question: value, conversation_id: conversationId }),
      });
      const body = await response.json();
      if (!response.ok) throw new Error(body?.error?.message || `Request failed (${response.status})`);
      setConversationId(body.conversation_id);
      try { sessionStorage.setItem(`lumio-visitor:${websiteId}`,
        JSON.stringify({ token, conversationId: body.conversation_id })); } catch (_) { /* storage is optional */ }
      setMessages(previous => [...previous, { role: "assistant", content: body.answer, sources: body.sources }]);
    } catch (cause) {
      setMessages(previous => previous.slice(0, -1)); setQuestion(value);
      setError(cause instanceof Error ? cause.message : "Could not send your question");
    } finally { setBusy(false); }
  }

  function close() {
    if (!document.referrer) return;
    let parentOrigin: string;
    try { parentOrigin = new URL(document.referrer).origin; } catch (_) { return; }
    window.parent.postMessage({ type: "lumio:close", siteId: websiteId }, parentOrigin);
  }

  return <div className="embed-chat" style={{ "--embed-accent": site?.primary_color || "#35b88b" } as React.CSSProperties}>
    <header className="embed-header"><span className="embed-avatar">{site?.logo_url ?
      <img src={site.logo_url} alt="" /> : <Sparkles size={20} />}</span><span><strong>{site?.name || "Document assistant"}</strong>
      <small>Answers from this website's documents</small></span><button aria-label="Close chat" onClick={close}><X size={18} /></button></header>
    <div className="embed-messages" aria-live="polite">
      {!site ? <div className="embed-welcome">Open this chat from an authorized website.</div> : <>
        <div className="embed-welcome"><span className="embed-avatar"><Sparkles size={20} /></span>
          <p>{site.welcome_message}</p></div>
        {messages.map((message, index) => <article className={`embed-message embed-${message.role}`} key={index}>
          <span className="embed-message-name">{message.role === "assistant" ? site.name : "You"}</span>
          <div className="embed-bubble">{message.role === "assistant" ? <MessageContent content={message.content} /> : message.content}</div>
          {message.sources.length > 0 && <div className="embed-sources">{message.sources.map(source =>
            <details key={source.chunk_id}><summary><FileText size={14} /> {source.filename} · {source.page_number ? `Page ${source.page_number}` : "Page unavailable"} · {source.section}</summary>
              <p>{source.excerpt}</p></details>)}</div>}
        </article>)}
        {busy && <div className="embed-thinking">Finding evidence in the documents…</div>}
      </>}
    </div>
    <form className="embed-composer" onSubmit={send}>
      {error && <div className="alert-error" role="alert">{error}</div>}
      <div><input value={question} onChange={event => setQuestion(event.target.value)}
        placeholder="Ask a question…" aria-label="Ask a question" maxLength={2000} disabled={!token || busy} />
        <button type="submit" aria-label="Send question" disabled={!token || busy || question.trim().length < 2}><ArrowUp size={18} /></button></div>
      <small>Answers are grounded in this website's assigned documents.</small>
    </form>
  </div>;
}
