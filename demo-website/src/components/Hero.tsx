import { ArrowRight, ArrowUpRight, BookOpenText, Check, Command, FileCode2, Sparkles } from "lucide-react";
import { site } from "@/config/site";

export default function Hero() {
  return <section id="home" className="hero relative overflow-hidden">
    <div className="hero-grid" aria-hidden="true" />
    <div className="hero-glow hero-glow-one" aria-hidden="true" />
    <div className="hero-glow hero-glow-two" aria-hidden="true" />
    <div className="shell hero-layout">
      <div className="hero-copy">
        <div className="announcement"><span className="announcement-pulse" /> A clearer way to build <ArrowRight size={14} /></div>
        <p className="overline">{site.eyebrow}</p>
        <h1>Make every answer <em>easy to find.</em></h1>
        <p className="hero-description">{site.description}</p>
        <div className="hero-actions">
          <a className="button button-mint" href="#documentation">Browse documentation <ArrowUpRight size={19} /></a>
          <a className="button button-ghost" href="#features">See what&apos;s inside <ArrowRight size={18} /></a>
        </div>
        <div className="hero-proof"><span className="proof-stars">✦ ✦ ✦</span><span>Built for developers, useful to everyone.</span></div>
      </div>
      <div className="hero-visual" aria-label="Preview of the Northstar documentation workspace">
        <div className="visual-halo" />
        <div className="docs-window">
          <div className="window-top"><div className="traffic-lights"><i /><i /><i /></div><span>docs.northstar.dev</span><Command size={14} /></div>
          <div className="window-body">
            <aside className="window-sidebar">
              <span className="side-label">GUIDES</span>
              <span className="side-item active"><BookOpenText size={13} /> Introduction</span>
              <span className="side-item"><FileCode2 size={13} /> Quickstart</span>
              <span className="side-item"><span className="tiny-square" /> API reference</span>
              <span className="side-item"><span className="tiny-square" /> Authentication</span>
              <span className="side-label side-label-space">RESOURCES</span>
              <span className="side-item"><span className="tiny-square" /> Changelog</span>
            </aside>
            <div className="window-content">
              <div className="breadcrumb">Guides <span>/</span> Introduction</div>
              <span className="window-badge">GETTING STARTED</span>
              <h3>Build something<br />remarkable.</h3>
              <p>Everything you need to go from first request to production.</p>
              <div className="code-card"><div><span className="code-dots">● ● ●</span><span>terminal</span></div>
                <code><span>$</span> npm install @northstar/sdk</code></div>
              <div className="window-check"><Check size={13} /> Your first integration is just a few steps away.</div>
            </div>
          </div>
        </div>
        <div className="floating-answer"><span className="answer-icon"><Sparkles size={16} /></span><div><strong>Answers, right where you need them.</strong><small>Ask the documentation assistant →</small></div></div>
        <div className="visual-caption">01 / A BETTER WAY TO KNOW</div>
      </div>
    </div>
  </section>;
}
