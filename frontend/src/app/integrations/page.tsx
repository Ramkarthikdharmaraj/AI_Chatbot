"use client";

import { FormEvent, useEffect, useState } from "react";
import { Check, Copy, Globe2, KeyRound, Plus, RefreshCw, ShieldCheck } from "lucide-react";
import { api, apiBase, ChatMessage, DocumentRecord, WebsiteConfig,
  WebsiteConversation, WebsiteIntegration } from "@/lib/api";
import ConfirmDialog from "@/components/ConfirmDialog";
import MessageContent from "@/components/MessageContent";

const emptyConfig: WebsiteConfig = {
  name: "", logo_url: "", primary_color: "#35b88b",
  welcome_message: "Hello! Ask me about this website's documents.",
  position: "bottom-right", allowed_origins: [], document_access_mode: "selected", active: true,
};

export default function IntegrationsPage() {
  const [websites, setWebsites] = useState<WebsiteIntegration[]>([]);
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [config, setConfig] = useState<WebsiteConfig>(emptyConfig);
  const [originsText, setOriginsText] = useState("");
  const [selectedDocs, setSelectedDocs] = useState<string[]>([]);
  const [apiKey, setApiKey] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [copied, setCopied] = useState("");
  const [confirm, setConfirm] = useState<"revoke" | "rotate" | null>(null);
  const [conversations, setConversations] = useState<WebsiteConversation[]>([]);
  const [transcript, setTranscript] = useState<ChatMessage[]>([]);
  const selected = websites.find(site => site.id === selectedId);
  const completedDocuments = documents.filter(file => file.processing_status === "completed");
  const appBase = typeof window === "undefined" ? "" : window.location.origin;
  const widgetCode = selected ? `<script async src="${appBase}/embed.js" data-lumio-site="${selected.id}" data-lumio-api="${apiBase}"></script>` : "";
  const iframeCode = selected ? `<div id="lumio-chat"></div>\n<script async src="${appBase}/embed.js" data-lumio-site="${selected.id}" data-lumio-api="${apiBase}" data-lumio-mode="inline" data-lumio-container="#lumio-chat"></script>` : "";

  useEffect(() => {
    Promise.all([api.integrations(), api.documents()]).then(([sites, files]) => {
      setWebsites(sites); setDocuments(files);
    }).catch(cause => setError(cause instanceof Error ? cause.message : "Could not load integrations"));
  }, []);

  function selectWebsite(site: WebsiteIntegration | null) {
    setSelectedId(site?.id ?? null);
    setConfig(site ? { name: site.name, logo_url: site.logo_url || "", primary_color: site.primary_color,
      welcome_message: site.welcome_message, position: site.position,
      allowed_origins: site.allowed_origins, document_access_mode: site.document_access_mode,
      active: site.active } : emptyConfig);
    setOriginsText(site?.allowed_origins.join("\n") ?? "");
    setSelectedDocs(site?.document_ids ?? []);
    setApiKey(""); setError(""); setNotice(""); setTranscript([]);
    if (site) api.integrationConversations(site.id).then(setConversations).catch(() => setConversations([]));
    else setConversations([]);
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError(""); setNotice("");
    const values = { ...config, allowed_origins: originsText.split(/[\n,]/).map(value => value.trim()).filter(Boolean) };
    try {
      if (selectedId) {
        const updated = await api.updateIntegration(selectedId, values);
        setWebsites(previous => previous.map(site => site.id === updated.id ? updated : site));
        setNotice("Website settings saved. Existing widget sessions may need to reload.");
      } else {
        const created = await api.createIntegration(values);
        setWebsites(previous => [created, ...previous]);
        selectWebsite(created); setApiKey(created.api_key);
        setNotice("Integration created. Save the API key now; it will not be shown again.");
      }
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Could not save website"); }
    finally { setBusy(false); }
  }

  async function saveDocuments() {
    if (!selectedId) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const updated = await api.assignIntegrationDocuments(selectedId, selectedDocs);
      setWebsites(previous => previous.map(site => site.id === updated.id ? updated : site));
      setNotice(`${updated.document_ids.length} document${updated.document_ids.length === 1 ? "" : "s"} assigned.`);
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Could not assign documents"); }
    finally { setBusy(false); }
  }

  async function confirmAction() {
    if (!selectedId || !confirm) return;
    if (confirm === "revoke") {
      await api.revokeIntegration(selectedId);
      const updated = await api.integration(selectedId);
      setWebsites(previous => previous.map(site => site.id === updated.id ? updated : site));
      setConfig(previous => ({ ...previous, active: false }));
      setNotice("Website access revoked. Existing visitor tokens no longer work.");
    } else {
      const result = await api.rotateIntegrationKey(selectedId);
      setApiKey(result.api_key);
      setNotice("API key rotated. Save the new key now; existing visitor tokens were invalidated.");
    }
    setConfirm(null);
  }

  async function copy(value: string, label: string) {
    await navigator.clipboard.writeText(value);
    setCopied(label); setTimeout(() => setCopied(""), 1800);
  }

  async function refreshUsage(siteId: string) {
    try {
      const [updated, recent] = await Promise.all([api.integration(siteId), api.integrationConversations(siteId)]);
      setWebsites(previous => previous.map(site => site.id === updated.id ? updated : site));
      setConversations(recent);
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Could not refresh website usage"); }
  }

  return <div className="integrations-page page-enter">
    <div className="page-heading"><div><div className="eyebrow"><span /> EXTERNAL WEBSITES</div>
      <h1>Website integrations</h1><p>Connect a website to a selected document knowledge base.</p></div>
      <button className="button-primary" onClick={() => selectWebsite(null)}><Plus size={16} /> New website</button></div>
    {error && <div className="alert-error" role="alert">{error}</div>}
    {notice && <div className="integration-notice" role="status"><Check size={16} /> {notice}</div>}
    <div className="integration-layout">
      <aside className="integration-list data-card"><div className="card-heading"><div><span className="card-kicker">YOUR WEBSITES</span><h2>Integrations</h2></div></div>
        {websites.length === 0 && <p className="integration-empty">Create an integration to get embed code.</p>}
        {websites.map(site => <button key={site.id} className={`integration-site ${selectedId === site.id ? "selected" : ""}`}
          onClick={() => selectWebsite(site)}><span className="integration-site-icon"><Globe2 size={18} /></span>
          <span><strong>{site.name}</strong><small>{site.active ? "Active" : "Revoked"} · {site.document_access_mode === "all_owner" ? "Auto-sync · " : ""}{site.accessible_document_count} documents · {site.conversations} chats</small></span></button>)}
      </aside>
      <div className="integration-detail">
        <form className="data-card integration-form" onSubmit={save}>
          <div className="card-heading"><div><span className="card-kicker">APPEARANCE & ACCESS</span>
            <h2>{selected ? `Manage ${selected.name}` : "Create a website chatbot"}</h2></div></div>
          <div className="integration-fields">
            <label>Chatbot name<input value={config.name} onChange={event => setConfig({ ...config, name: event.target.value })} maxLength={80} placeholder="Hospital assistant" required /></label>
            <label>Logo URL (optional)<input type="url" value={config.logo_url || ""} onChange={event => setConfig({ ...config, logo_url: event.target.value })} placeholder="https://example.com/logo.png" /></label>
            <label>Brand color<input type="color" value={config.primary_color} onChange={event => setConfig({ ...config, primary_color: event.target.value })} /></label>
            <label>Position<select value={config.position} onChange={event => setConfig({ ...config, position: event.target.value as WebsiteConfig["position"] })}>
              <option value="bottom-right">Bottom right</option><option value="bottom-left">Bottom left</option></select></label>
            <label className="integration-wide">Welcome message<textarea value={config.welcome_message} onChange={event => setConfig({ ...config, welcome_message: event.target.value })} maxLength={500} rows={3} required /></label>
            <label className="integration-wide">Authorized website origins<textarea value={originsText} onChange={event => setOriginsText(event.target.value)} rows={3}
              placeholder="https://example.com\nhttps://www.example.com" required /><small>One exact HTTPS origin per line. Localhost is allowed for development.</small></label>
            <label className="integration-wide">Document access
              <select value={config.document_access_mode ?? "selected"} onChange={event => setConfig({ ...config,
                document_access_mode: event.target.value as "selected" | "all_owner" })}>
                <option value="selected">Only selected documents</option>
                <option value="all_owner">All current and future documents in my workspace</option>
              </select><small>All-document mode makes every completed upload in your account searchable by visitors on this authorized website. Other users&apos; files stay private.</small>
            </label>
            <label className="integration-switch"><input type="checkbox" checked={config.active} onChange={event => setConfig({ ...config, active: event.target.checked })} /> Active</label>
          </div>
          <div className="integration-actions"><button className="button-primary" type="submit" disabled={busy}>{busy ? "Saving…" : selected ? "Save settings" : "Create integration"}</button>
            {selected && <><button className="outline-button" type="button" onClick={() => setConfirm("rotate")}><KeyRound size={15} /> Rotate key</button>
              <button className="outline-button" type="button" onClick={() => setConfirm("revoke")} disabled={!selected.active}>Revoke</button></>}</div>
        </form>
        {selected && <>
          <section className="data-card integration-documents"><div className="card-heading"><div><span className="card-kicker">KNOWLEDGE BASE</span><h2>Assigned documents</h2>
            <p>{selected.document_access_mode === "all_owner" ?
              "Every completed document in your workspace is available here, including future uploads." :
              "Only these selected documents are available to this website."}</p></div></div>
            {selected.document_access_mode === "all_owner" ?
              <div className="integration-notice"><Check size={16} /> Auto-sync is on · {selected.accessible_document_count} indexed document{selected.accessible_document_count === 1 ? "" : "s"} available</div> : <>
            <div className="integration-document-list">{completedDocuments.length === 0 ? <p>Upload documents before assigning them.</p> : completedDocuments.map(file =>
              <label key={file.id}><input type="checkbox" checked={selectedDocs.includes(file.id)}
                onChange={event => setSelectedDocs(previous => event.target.checked ? [...previous, file.id] : previous.filter(id => id !== file.id))} />
                <span>{file.filename}</span><small>{file.file_type.toUpperCase()}</small></label>)}</div>
            <button className="outline-button" onClick={() => void saveDocuments()} disabled={busy}>Save document access</button></>}
          </section>
          <section className="data-card integration-install"><div className="card-heading"><div><span className="card-kicker">INSTALLATION</span><h2>Embed on your website</h2>
            <p>Copy one snippet into a page whose origin is authorized above.</p></div></div>
            <h3>Floating JavaScript widget</h3><pre>{widgetCode}</pre><button className="outline-button" onClick={() => void copy(widgetCode, "widget")}>
              {copied === "widget" ? <Check size={15} /> : <Copy size={15} />} {copied === "widget" ? "Copied" : "Copy widget code"}</button>
            <h3>Inline iframe</h3><pre>{iframeCode}</pre><button className="outline-button" onClick={() => void copy(iframeCode, "iframe")}>
              {copied === "iframe" ? <Check size={15} /> : <Copy size={15} />} {copied === "iframe" ? "Copied" : "Copy iframe code"}</button>
            <p className="integration-security"><ShieldCheck size={16} /> The embed code contains a public website ID. Keep the API key below on your server only.</p>
            {apiKey && <div className="integration-key"><strong>One-time server API key</strong><code>{apiKey}</code>
              <button className="outline-button" onClick={() => void copy(apiKey, "key")}>{copied === "key" ? "Copied" : "Copy key"}</button></div>}
          </section>
          <section className="data-card integration-history"><div className="card-heading"><div><span className="card-kicker">USAGE</span><h2>Visitor conversations</h2>
            <p>{selected.conversations} conversations · {selected.input_tokens} input tokens · {selected.output_tokens} output tokens</p></div>
            <button className="icon-button" title="Refresh conversations and usage" onClick={() => void refreshUsage(selected.id)}><RefreshCw size={16} /></button></div>
            <div className="integration-conversations">{conversations.length === 0 ? <p>No visitor chats yet.</p> : conversations.map(item =>
              <button key={item.id} onClick={() => api.integrationMessages(selected.id, item.id).then(setTranscript).catch(cause => setError(cause.message))}>
                {new Date(item.created_at).toLocaleString()} · {item.message_count} messages</button>)}</div>
            {transcript.length > 0 && <div className="integration-transcript">{transcript.map((item, index) => <div key={index}>
              <strong>{item.role === "assistant" ? selected.name : "Visitor"}</strong>
              {item.role === "assistant" ? <MessageContent content={item.content} /> : <p>{item.content}</p>}</div>)}</div>}
          </section>
        </>}
      </div>
    </div>
    {confirm && selected && <ConfirmDialog title={confirm === "revoke" ? "Revoke website access?" : "Rotate server API key?"}
      description={confirm === "revoke" ? "The embed will stop working immediately, and current visitor tokens will expire." :
        "The old key and current visitor tokens will stop working. Save the new key after rotation."}
      confirmLabel={confirm === "revoke" ? "Revoke integration" : "Rotate key"} danger={confirm === "revoke"}
      onClose={() => setConfirm(null)} onConfirm={confirmAction} />}
  </div>;
}
