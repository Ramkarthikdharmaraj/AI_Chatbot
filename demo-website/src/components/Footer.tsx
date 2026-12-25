import { ArrowUpRight } from "lucide-react";
import { site } from "@/config/site";

export default function Footer() {
  return <footer className="footer"><div className="shell">
    <div className="footer-main"><div><a href="#home" className="brand" aria-label="Northstar Docs home"><span className="brand-mark" aria-hidden="true"><span /></span>
      <span>northstar<span className="brand-light">docs</span><span className="brand-dot">.</span></span></a>
      <p>Better knowledge. Brighter ideas.</p></div>
      <div className="footer-links">{site.navigation.slice(1).map(item => <a href={item.href} key={item.label}>{item.label}<ArrowUpRight size={14} /></a>)}</div></div>
    <div className="footer-bottom"><span>© {new Date().getFullYear()} Northstar Docs. A demonstration website.</span>
      <span>Embedded assistant powered by Lumio.</span></div>
  </div></footer>;
}
