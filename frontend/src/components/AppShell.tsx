"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { BarChart3, ChevronRight, FileText, LogOut, Menu, MessageSquareText, Moon,
  PanelLeftClose, Plus, Search, Sparkles, Sun, Upload } from "lucide-react";
import { api, ChatSession } from "@/lib/api";
import { useAuth } from "./AuthProvider";

const navigation = [
  { href: "/", label: "Overview", icon: BarChart3 },
  { href: "/chat", label: "Chat workspace", icon: MessageSquareText },
  { href: "/upload", label: "Documents", icon: FileText },
];

export default function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, loading, logout } = useAuth();
  const authPage = pathname === "/login" || pathname === "/register";
  const [theme, setTheme] = useState<"light" | "dark">("light");
  const [menuOpen, setMenuOpen] = useState(false);
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [connected, setConnected] = useState<boolean | null>(null);

  const refresh = useCallback(() => {
    if (!user) return;
    api.sessions().then(setSessions).catch(() => setSessions([]));
    api.health().then(() => setConnected(true)).catch(() => setConnected(false));
  }, [user]);
  useEffect(() => {
    const saved = localStorage.getItem("lumio-theme");
    const initial = saved === "dark" || saved === "light" ? saved :
      window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
    setTheme(initial);
    document.documentElement.dataset.theme = initial;
  }, []);
  useEffect(() => {
    if (!user) { setSessions([]); return; }
    refresh();
    window.addEventListener("lumio-data-updated", refresh);
    return () => window.removeEventListener("lumio-data-updated", refresh);
  }, [user, refresh]);
  useEffect(() => {
    if (loading) return;
    if (!user && !authPage) router.replace("/login");
    if (user && authPage) router.replace("/");
  }, [loading, user, authPage, router]);
  useEffect(() => { setMenuOpen(false); }, [pathname]);

  function toggleTheme() {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    localStorage.setItem("lumio-theme", next);
    document.documentElement.dataset.theme = next;
  }
  function newChat() {
    setMenuOpen(false);
    router.push(`/chat?new=${Date.now()}`);
  }
  const title = pathname === "/upload" ? "Document library" : pathname === "/chat" ? "Chat workspace" : "Overview";

  if (authPage) return <div className="auth-shell"><div className="auth-top"><Link href="/login" className="brand-lockup">
    <span className="brand-mark"><Sparkles size={19} /></span><span><strong>lumio<span className="brand-dot">.</span></strong><small>DOCUMENT INTELLIGENCE</small></span>
  </Link><button className="icon-button" aria-label="Toggle color theme" onClick={toggleTheme}>{theme === "dark" ? <Sun size={19} /> : <Moon size={19} />}</button></div>{children}</div>;
  if (loading || !user) return <div className="auth-loading">Checking your session…</div>;

  return <div className="app-frame">
    {menuOpen && <button aria-label="Close navigation" className="mobile-scrim" onClick={() => setMenuOpen(false)} />}
    <aside className={`sidebar ${menuOpen ? "sidebar-open" : ""}`}>
      <div className="sidebar-top">
        <Link href="/" className="brand-lockup" onClick={() => setMenuOpen(false)}>
          <span className="brand-mark"><Sparkles size={19} strokeWidth={2.4} /></span>
          <span><strong>lumio<span className="brand-dot">.</span></strong><small>DOCUMENT INTELLIGENCE</small></span>
        </Link>
        <button className="sidebar-close" aria-label="Close navigation" onClick={() => setMenuOpen(false)}><PanelLeftClose size={18} /></button>
      </div>
      <button className="new-chat" onClick={newChat}><Plus size={18} /> New conversation <span>⌘ K</span></button>
      <div className="sidebar-label">WORKSPACE</div>
      <nav className="primary-nav" aria-label="Main navigation">{navigation.map(item => {
        const Icon = item.icon;
        const active = pathname === item.href;
        return <Link href={item.href} key={item.href} className={`nav-item ${active ? "nav-active" : ""}`} onClick={() => setMenuOpen(false)}>
          <Icon size={18} /><span>{item.label}</span>{active && <ChevronRight size={15} className="nav-arrow" />}
        </Link>;
      })}</nav>
      <div className="sidebar-label recent-label">RECENT CHATS <span>{sessions.length}</span></div>
      <div className="recent-list">{sessions.length === 0 ? <p className="recent-empty">Your conversations will appear here.</p> : sessions.slice(0, 8).map(session =>
        <Link className="recent-item" href={`/chat?session=${encodeURIComponent(session.id)}`} key={session.id} onClick={() => setMenuOpen(false)}>
          <MessageSquareText size={16} /><span>{session.title}</span>
        </Link>)}</div>
      <div className="sidebar-bottom">
        <div className="workspace-card"><div className="workspace-icon">{user.display_name.slice(0, 1).toUpperCase()}</div>
          <div><strong>{user.display_name}</strong><span>{user.email}</span></div></div>
        <button className="sign-out" onClick={() => void logout().then(() => router.replace("/login"))}><LogOut size={15} /> Sign out</button>
        <div className="sidebar-foot"><span className="status-dot" data-online={connected === true} />
          {connected === null ? "Checking backend" : connected ? "Backend connected" : "Backend offline"}</div>
      </div>
    </aside>
    <div className="main-frame">
      <header className="topbar">
        <div className="topbar-left"><button className="icon-button mobile-menu" aria-label="Open navigation" onClick={() => setMenuOpen(true)}><Menu size={20} /></button>
          <span className="topbar-root">Workspace</span><ChevronRight size={15} className="topbar-divider" /><strong>{title}</strong></div>
        <div className="topbar-actions">
          <span className="topbar-hint"><Search size={15} /> Search your knowledge</span>
          <button className="icon-button" title={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"} aria-label="Toggle color theme" onClick={toggleTheme}>
            {theme === "dark" ? <Sun size={19} /> : <Moon size={19} />}
          </button>
          <Link href="/upload" className="top-upload"><Upload size={16} /><span>Upload</span></Link>
          <span className="avatar" aria-label={user.display_name}>{user.display_name.slice(0, 1).toUpperCase()}</span>
        </div>
      </header>
      <main className="main-content">{children}</main>
    </div>
  </div>;
}
