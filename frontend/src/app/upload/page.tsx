"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { ArrowRight, BookOpen, CheckCircle2, FileStack, FileText, Search, Trash2, UploadCloud } from "lucide-react";
import { Analytics, api } from "@/lib/api";

export default function UploadPage() {
  const [data, setData] = useState<Analytics | null>(null);
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [progress, setProgress] = useState("");
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);
  const refresh = useCallback(async () => {
    const next = await api.analytics();
    setData(next);
    window.dispatchEvent(new Event("lumio-data-updated"));
  }, []);
  useEffect(() => { refresh().catch(e => setError(e instanceof Error ? e.message : String(e))); }, [refresh]);

  async function upload(files: FileList | File[] | null) {
    if (!files?.length || busy) return;
    const chosen = Array.from(files);
    setBusy(true); setError("");
    const failures: string[] = [];
    for (let i = 0; i < chosen.length; i++) {
      setProgress(`Processing ${i + 1} of ${chosen.length}: ${chosen[i].name}`);
      try { await api.upload(chosen[i]); }
      catch (e) { failures.push(`${chosen[i].name}: ${e instanceof Error ? e.message : String(e)}`); }
    }
    setProgress(failures.length ? `${chosen.length - failures.length} of ${chosen.length} uploaded` : `${chosen.length} document${chosen.length === 1 ? "" : "s"} ready to search`);
    if (failures.length) setError(failures.join(" · "));
    try { await refresh(); } catch (e) { setError(e instanceof Error ? e.message : String(e)); }
    setBusy(false);
  }
  async function remove(id: string, filename: string) {
    setError(""); setProgress("");
    try { await api.remove(id); await refresh(); setProgress(`${filename} was removed.`); }
    catch (e) { setError(e instanceof Error ? e.message : String(e)); }
  }
  const documents = data?.documents.filter(doc => doc.filename.toLowerCase().includes(query.toLowerCase())) ?? [];

  return <div className="library-page page-enter">
    <div className="page-heading"><div><div className="eyebrow"><span /> KNOWLEDGE BASE</div><h1>Document library<span className="heading-accent">.</span></h1>
      <p>Everything your assistant knows starts here.</p></div><Link href="/chat" className="button-primary">Ask your documents <ArrowRight size={16} /></Link></div>
    <div className="library-overview grid grid-cols-1 gap-4 md:grid-cols-3">
      <div className="library-stat"><span><FileStack size={18} /> TOTAL FILES</span><strong>{data?.summary.documents ?? "—"}</strong><small>Across your knowledge base</small></div>
      <div className="library-stat"><span><BookOpen size={18} /> INDEXED CHUNKS</span><strong>{data?.summary.chunks ?? "—"}</strong><small>Ready for retrieval</small></div>
      <div className="library-stat"><span><FileText size={18} /> REFERENCED PAGES</span><strong>{data?.summary.pages ?? "—"}</strong><small>From uploaded PDFs</small></div>
    </div>
    <section className="upload-card"><div className="upload-card-head"><div><span className="card-kicker">EXPAND YOUR KNOWLEDGE</span><h2>Add documents</h2><p>Drop files into your workspace or browse from your device.</p></div><span className="upload-head-icon"><UploadCloud size={25} /></span></div>
      <div className={`dropzone ${dragging ? "dropzone-active" : ""}`} onDragOver={event => { event.preventDefault(); setDragging(true); }}
        onDragLeave={event => { event.preventDefault(); setDragging(false); }}
        onDrop={event => { event.preventDefault(); setDragging(false); void upload(event.dataTransfer.files); }}>
        <span className="dropzone-icon"><UploadCloud size={27} /></span><strong>Drag and drop your files here</strong><span>or click below to browse your device</span>
        <button type="button" className="button-primary" disabled={busy} onClick={() => inputRef.current?.click()}>{busy ? "Processing…" : "Browse files"}</button>
        <input ref={inputRef} type="file" multiple accept=".pdf,.docx,.txt,.md,.markdown" className="sr-only" onChange={event => { void upload(event.target.files); event.target.value = ""; }} />
        <small>PDF, DOCX, TXT, or Markdown · Up to 10 MB per file</small></div>
      {progress && <p className="upload-progress" role="status"><CheckCircle2 size={16} /> {progress}</p>}
      {error && <div className="alert-error" role="alert">{error}</div>}
    </section>
    <section className="data-card library-list"><div className="card-heading"><div><span className="card-kicker">YOUR FILES</span><h2>All documents</h2><p>{data?.summary.documents ?? 0} documents in your workspace</p></div>
      <div className="table-search"><Search size={16} /><input value={query} onChange={event => setQuery(event.target.value)} placeholder="Search files" aria-label="Search documents" /></div></div>
      <div className="table-scroll"><table><thead><tr><th>NAME</th><th>TYPE</th><th>CHUNKS</th><th>PAGES</th><th>SECTIONS</th><th>STATUS</th><th aria-label="Actions" /></tr></thead><tbody>
        {documents.map(doc => <tr key={doc.id}><td><span className="table-file-icon"><FileText size={17} /></span><span className="file-cell"><strong>{doc.filename}</strong><small>Uploaded {new Date(doc.uploaded_at).toLocaleDateString()}</small></span></td>
          <td><span className="file-type">{doc.file_type.toUpperCase()}</span></td><td>{doc.chunk_count}</td><td>{doc.page_count || "—"}</td><td>{doc.section_count || "—"}</td>
          <td><span className="table-status"><span />{doc.processing_status}</span></td><td><button className="row-delete" aria-label={`Delete ${doc.filename}`} title="Delete document" onClick={() => void remove(doc.id, doc.filename)}><Trash2 size={17} /></button></td></tr>)}
        {documents.length === 0 && <tr><td colSpan={7} className="empty-table">{query ? "No files match your search." : "No documents yet. Upload a file above to get started."}</td></tr>}
      </tbody></table></div>
    </section>
  </div>;
}
