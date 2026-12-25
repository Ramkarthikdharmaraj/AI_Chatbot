"use client";

import { useState } from "react";
import { ArrowUpRight, Menu, X } from "lucide-react";
import { site } from "@/config/site";

export default function Navbar() {
  const [open, setOpen] = useState(false);

  return <header className="site-nav">
    <div className="shell nav-inner">
      <a href="#home" className="brand" aria-label="Northstar Docs home" onClick={() => setOpen(false)}>
        <span className="brand-mark" aria-hidden="true"><span /></span>
        <span>northstar<span className="brand-light">docs</span><span className="brand-dot">.</span></span>
      </a>
      <nav className="desktop-nav" aria-label="Main navigation">
        {site.navigation.map(item => <a key={item.label} href={item.href}>{item.label}</a>)}
      </nav>
      <a className="nav-cta" href="#documentation">Explore docs <ArrowUpRight size={16} /></a>
      <button className="mobile-toggle" type="button" aria-label={open ? "Close menu" : "Open menu"}
        aria-expanded={open} aria-controls="mobile-navigation" onClick={() => setOpen(value => !value)}>
        {open ? <X size={22} /> : <Menu size={22} />}
      </button>
    </div>
    <nav id="mobile-navigation" className={`mobile-nav ${open ? "is-open" : ""}`} aria-label="Mobile navigation">
      {site.navigation.map(item => <a key={item.label} href={item.href} onClick={() => setOpen(false)}>{item.label}<ArrowUpRight size={16} /></a>)}
    </nav>
  </header>;
}
