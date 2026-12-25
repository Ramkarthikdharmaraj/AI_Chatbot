import { ArrowUpRight, Blocks, FileSearch, Layers3, ShieldCheck, Sparkles, Workflow } from "lucide-react";

const features = [
  { icon: FileSearch, number: "01", title: "Find the right detail", text: "Move from a broad question to the exact guide, page, or section that matters." },
  { icon: Layers3, number: "02", title: "One connected library", text: "Keep API references, guides, and operational notes in a single organized space." },
  { icon: Sparkles, number: "03", title: "Answers with context", text: "Explore documentation with an assistant that points back to its source material." },
  { icon: Workflow, number: "04", title: "A smoother workflow", text: "Cut through handoffs with clear paths from introduction to implementation." },
  { icon: ShieldCheck, number: "05", title: "Built with trust", text: "Give each website an intentional document collection and controlled access." },
  { icon: Blocks, number: "06", title: "Ready to integrate", text: "Bring help into a site through a lightweight widget that stays out of your layout." },
];

export default function Features() {
  return <section id="features" className="section-pad features-section">
    <div className="shell">
      <div className="section-heading split-heading"><div><span className="section-kicker"><span /> WHY NORTHSTAR</span>
        <h2>Good documentation<br /><em>changes everything.</em></h2></div>
        <p>Less searching. More building. Give your team a knowledge base that feels as considered as the products they create.</p></div>
      <div className="feature-grid">{features.map(({ icon: Icon, number, title, text }) =>
        <article className="feature-card" key={number}>
          <div className="feature-card-top"><span className="feature-icon"><Icon size={23} strokeWidth={1.8} /></span><span className="feature-number">{number}</span></div>
          <h3>{title}</h3><p>{text}</p><ArrowUpRight className="feature-arrow" size={19} />
        </article>)}</div>
    </div>
  </section>;
}
