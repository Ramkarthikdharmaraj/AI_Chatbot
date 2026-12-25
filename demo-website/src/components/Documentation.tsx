import { ArrowRight, ArrowUpRight, BookOpen, Braces, KeyRound, Rocket, Webhook } from "lucide-react";

const guides = [
  { icon: Rocket, category: "START HERE", title: "Quickstart guide", detail: "Go from zero to your first request with a clear, practical path.", time: "5 min read", color: "mint" },
  { icon: Braces, category: "REFERENCE", title: "API fundamentals", detail: "Understand the resources, patterns, and responses behind the platform.", time: "12 min read", color: "blue" },
  { icon: KeyRound, category: "SECURITY", title: "Authentication", detail: "Learn how to connect securely and manage access with confidence.", time: "8 min read", color: "peach" },
  { icon: Webhook, category: "INTEGRATIONS", title: "Events & webhooks", detail: "Keep your systems in sync with reliable event-driven workflows.", time: "10 min read", color: "lavender" },
];

export default function Documentation() {
  return <section id="documentation" className="section-pad documentation-section">
    <div className="shell">
      <div className="docs-heading"><div><span className="section-kicker"><span /> THE LIBRARY</span><h2>A place for every<br /><em>piece of the puzzle.</em></h2>
        <p>Explore a preview of the kinds of technical content a great documentation home can bring together.</p></div>
        <span className="docs-count"><BookOpen size={18} /> CURATED GUIDE COLLECTION</span></div>
      <div className="guide-grid">{guides.map(({ icon: Icon, category, title, detail, time, color }) =>
        <article className="guide-card" key={title}>
          <div className={`guide-icon guide-icon-${color}`}><Icon size={23} strokeWidth={1.8} /></div>
          <span className="guide-category">{category}</span><h3>{title}</h3><p>{detail}</p>
          <div className="guide-bottom"><span>{time}</span><ArrowUpRight size={20} /></div>
        </article>)}</div>
      <div className="docs-note"><div><span className="note-sparkle">✳</span><div><strong>Have a question about your documentation?</strong>
        <p>Open the chat in the corner to ask the real Lumio assistant about documents assigned to this website.</p></div></div>
        <span>GROUNDED ANSWERS <ArrowRight size={16} /></span></div>
    </div>
  </section>;
}
