"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Activity, ArrowRight, ArrowUpRight, BookOpen, FileStack, FileText, Globe2, MessageSquareText, Plus, Sparkles } from "lucide-react";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis, Bar, BarChart } from "recharts";
import KnowledgeGraph from "@/components/KnowledgeGraph";
import { Analytics, api } from "@/lib/api";

const metrics = [
  { key: "documents", label: "Documents", icon: FileStack, detail: "In your library" },
  { key: "chunks", label: "Indexed chunks", icon: BookOpen, detail: "Ready to search" },
  { key: "pages", label: "PDF pages", icon: FileText, detail: "With source references" },
  { key: "questions", label: "Questions asked", icon: MessageSquareText, detail: "Across conversations" },
] as const;

export default function OverviewPage() {
  const [data, setData] = useState<Analytics | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { api.analytics().then(setData).catch(e => setError(e instanceof Error ? e.message : String(e))); }, []);

  return <div className="dashboard-page page-enter">
    <div className="page-heading"><div><div className="eyebrow"><span /> YOUR WORKSPACE AT A GLANCE</div>
      <h1>Good to see you<span className="heading-accent">.</span></h1>
      <p>Your documents, conversations, and insights in one place.</p></div>
      <Link href="/chat" className="button-primary"><Sparkles size={16} /> Ask Lumio <ArrowRight size={16} /></Link></div>

    <div className="welcome-banner"><div className="banner-glow" /><div className="banner-copy">
      <span className="banner-kicker"><Sparkles size={13} /> YOUR INTELLIGENT WORKSPACE</span>
      <h2>Turn documentation into<br /><em>clear answers.</em></h2>
      <p>Upload technical files and explore what your knowledge base knows, with references you can trace.</p>
      <Link href="/upload" className="banner-link">Add documents <ArrowUpRight size={17} /></Link></div>
      <div className="banner-art" aria-hidden="true"><div className="art-ring art-ring-one" /><div className="art-ring art-ring-two" />
        <div className="art-center"><Sparkles size={40} strokeWidth={1.4} /></div><span className="art-node art-node-a" /><span className="art-node art-node-b" /><span className="art-node art-node-c" /></div></div>

    {error && <div className="alert-error" role="alert">Analytics unavailable: {error}. Start the backend to view live data.</div>}
    <div className="metric-grid">{metrics.map(item => {
      const Icon = item.icon;
      return <div className="metric-card" key={item.key}><div className="metric-top"><span>{item.label}</span><div className="metric-icon"><Icon size={18} /></div></div>
        <strong>{data ? data.summary[item.key].toLocaleString() : "—"}</strong><div className="metric-bottom"><span className="metric-pulse" />{item.detail}</div></div>;
    })}</div>

    <div className="dashboard-grid">
      <section className="data-card activity-card"><div className="card-heading"><div><span className="card-kicker">ACTIVITY</span><h2>Document uploads</h2><p>New documents over the last 14 days</p></div><Activity size={19} /></div>
        <div className="chart-area">{data ? <ResponsiveContainer width="100%" height="100%"><AreaChart data={data.uploads} margin={{ top: 14, right: 8, left: -28, bottom: 0 }}>
          <defs><linearGradient id="uploadFill" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor="#46c99e" stopOpacity={.28} /><stop offset="95%" stopColor="#46c99e" stopOpacity={0} /></linearGradient></defs>
          <CartesianGrid vertical={false} stroke="var(--grid)" strokeDasharray="3 5" /><XAxis dataKey="date" tickFormatter={value => value.slice(5)} stroke="var(--muted)" tickLine={false} axisLine={false} fontSize={11} interval={2} />
          <YAxis allowDecimals={false} stroke="var(--muted)" tickLine={false} axisLine={false} fontSize={11} />
          <Tooltip contentStyle={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: 12, color: "var(--text)" }} />
          <Area type="monotone" dataKey="count" name="Uploads" stroke="#32b98f" strokeWidth={2.5} fill="url(#uploadFill)" /></AreaChart></ResponsiveContainer> : <div className="chart-placeholder">Loading activity…</div>}</div>
      </section>
      <section className="data-card mix-card"><div className="card-heading"><div><span className="card-kicker">LIBRARY</span><h2>File mix</h2><p>Documents by format</p></div><FileStack size={19} /></div>
        {data && data.file_types.length ? <><div className="mix-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={data.file_types} layout="vertical" margin={{ top: 0, right: 12, left: -10, bottom: 0 }}>
          <XAxis type="number" allowDecimals={false} hide /><YAxis type="category" dataKey="name" stroke="var(--muted)" tickLine={false} axisLine={false} fontSize={12} width={47} />
          <Tooltip cursor={{ fill: "var(--hover)" }} contentStyle={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: 12 }} />
          <Bar dataKey="count" name="Files" fill="#8b87ef" radius={[0, 6, 6, 0]} barSize={18} /></BarChart></ResponsiveContainer></div>
          <div className="mix-total"><span>Total indexed documents</span><strong>{data.summary.documents}</strong></div></> : <div className="empty-chart">File formats appear after your first upload.</div>}
      </section>
    </div>

    <div className="dashboard-grid lower-grid">
      <section className="data-card graph-card"><div className="card-heading"><div><span className="card-kicker">KNOWLEDGE MAP</span><h2>Document connections</h2><p>Explore your documents and their detected sections</p></div><span className="live-pill"><span /> INTERACTIVE</span></div>
        {data ? <KnowledgeGraph graph={data.graph} /> : <div className="empty-chart">Loading knowledge map…</div>}
      </section>
      <section className="data-card quick-card"><div className="card-heading"><div><span className="card-kicker">GET STARTED</span><h2>Quick actions</h2><p>Keep your work moving</p></div><Sparkles size={19} /></div>
        <Link href="/chat" className="quick-action"><span className="quick-icon mint"><MessageSquareText size={20} /></span><span><strong>Start a conversation</strong><small>Ask anything about your files</small></span><ArrowUpRight size={18} /></Link>
        <Link href="/upload" className="quick-action"><span className="quick-icon violet"><Plus size={20} /></span><span><strong>Add a document</strong><small>PDF, DOCX, TXT, and Markdown</small></span><ArrowUpRight size={18} /></Link>
        <Link href="/integrations" className="quick-action"><span className="quick-icon mint"><Globe2 size={20} /></span><span><strong>Embed on a website</strong><small>Manage site-specific chatbots</small></span><ArrowUpRight size={18} /></Link>
        <div className="quick-note"><Sparkles size={16} /><span>Lumio cites the document, page, and section behind each grounded answer.</span></div>
        {data && <div className="quick-note"><Activity size={16} /><span>Gemini usage: {data.summary.input_tokens.toLocaleString()} input and {data.summary.output_tokens.toLocaleString()} output tokens.</span></div>}
      </section>
    </div>

    <section className="data-card table-card"><div className="card-heading"><div><span className="card-kicker">RECENT FILES</span><h2>Your documents</h2><p>Indexed content available to chat</p></div><Link href="/upload" className="subtle-link">View library <ArrowRight size={16} /></Link></div>
      <div className="table-scroll"><table><thead><tr><th>DOCUMENT</th><th>FORMAT</th><th>CHUNKS</th><th>PAGES</th><th>SECTIONS</th><th>STATUS</th></tr></thead><tbody>
        {data?.documents.slice(0, 5).map(doc => <tr key={doc.id}><td><span className="table-file-icon"><FileText size={17} /></span><strong>{doc.filename}</strong></td><td>{doc.file_type.toUpperCase()}</td><td>{doc.chunk_count}</td><td>{doc.page_count || "—"}</td><td>{doc.section_count || "—"}</td><td><span className="table-status"><span />{doc.processing_status}</span></td></tr>)}
        {data?.documents.length === 0 && <tr><td colSpan={6} className="empty-table">No documents yet. Upload a file to populate your dashboard.</td></tr>}
      </tbody></table></div>
    </section>
  </div>;
}
