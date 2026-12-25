import { ArrowUpRight, CircleHelp, FileText, MessageSquareText } from "lucide-react";

export default function About() {
  return <>
    <section id="about" className="about-section section-pad"><div className="shell about-layout">
      <div className="about-art" aria-hidden="true"><div className="orbit orbit-one" /><div className="orbit orbit-two" />
        <div className="about-art-core"><span>✳</span></div><span className="orbit-chip chip-one"><FileText size={18} /></span>
        <span className="orbit-chip chip-two"><MessageSquareText size={18} /></span><span className="orbit-chip chip-three"><CircleHelp size={18} /></span></div>
      <div className="about-copy"><span className="section-kicker"><span /> THE IDEA</span>
        <h2>Knowledge should<br /><em>move with you.</em></h2>
        <p>Northstar Docs is a fictional platform built to show how thoughtful documentation and an embedded assistant can work together. The page is a demo; the chat connects to the real Lumio RAG system.</p>
        <div className="about-stat-row"><div><strong>01</strong><span>Clear source of truth</span></div><div><strong>02</strong><span>Answers with citations</span></div><div><strong>03</strong><span>Help on any site</span></div></div>
        <a href="#documentation" className="text-link">Explore the library <ArrowUpRight size={18} /></a>
      </div>
    </div></section>
    <section id="contact" className="contact-section"><div className="shell contact-card"><div>
      <span className="section-kicker"><span /> KEEP EXPLORING</span><h2>Ready to make knowledge<br />feel effortless?</h2>
      <p>Browse the sample library, then ask the assistant about the actual documents connected to this demo.</p></div>
      <a className="button button-dark" href="#home">Back to the top <ArrowUpRight size={19} /></a>
    </div></section>
  </>;
}
