"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { BarChart3, ChevronRight, Eye, FileText, Globe2, LogOut, Menu, MessageSquareText, Moon,
  MoreHorizontal, PanelLeftClose, PanelLeftOpen, Plus, Sparkles, Sun, Upload } from "lucide-react";
import { api, ChatSession } from "@/lib/api";
import { COMPANY_NAME } from "@/lib/branding";
import { useAuth } from "./AuthProvider";
import ConfirmDialog from "./ConfirmDialog";
import ShareDialog from "./ShareDialog";

type Action = { kind: "rename" | "delete"; session: ChatSession } | { kind: "signout" };

const navigation = [
  { href: "/", label: "Overview", icon: BarChart3 },
  { href: "/chat", label: "Chat workspace", icon: MessageSquareText },
  { href: "/upload", label: "Documents", icon: FileText },
  { href: "/integrations", label: "Website embeds", icon: Globe2 },
];

export default function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, loading, logout } = useAuth();
  const authPage = pathname === "/login" || pathname === "/register";
  const embedPage = pathname.startsWith("/embed/");
  const [theme, setTheme] = useState<"light" | "dark">("light");
  const [menuOpen, setMenuOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [connected, setConnected] = useState<boolean | null>(null);
  const [actionsFor, setActionsFor] = useState<string | null>(null);
  const [action, setAction] = useState<Action | null>(null);
  const [shareTarget, setShareTarget] = useState<ChatSession | null>(null);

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
    setCollapsed(localStorage.getItem("lumio-sidebar-collapsed") === "true");
  }, []);
  useEffect(() => {
    if (!user) { setSessions([]); return; }
    refresh();
    window.addEventListener("lumio-data-updated", refresh);
    return () => window.removeEventListener("lumio-data-updated", refresh);
  }, [user, refresh]);
  useEffect(() => {
    if (loading || embedPage) return;
    if (!user && !authPage) router.replace("/login");
    if (user && authPage) router.replace("/");
  }, [loading, user, authPage, embedPage, router]);
  useEffect(() => { setMenuOpen(false); }, [pathname]);

  function toggleSidebar() {
    if (window.matchMedia("(max-width: 850px)").matches) { setMenuOpen(false); return; }
    setCollapsed(previous => { localStorage.setItem("lumio-sidebar-collapsed", String(!previous)); return !previous; });
  }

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
  async function confirmAction(value: string) {
    if (!action) return;
    if (action.kind === "signout") {
      await logout(); setAction(null); router.replace("/login"); return;
    }
    if (action.kind === "rename") await api.renameSession(action.session.id, value);
    if (action.kind === "delete") {
      await api.deleteSession(action.session.id);
      if (new URLSearchParams(window.location.search).get("session") === action.session.id)
        router.replace(`/chat?new=${Date.now()}`);
    }
    setAction(null); refresh(); window.dispatchEvent(new Event("lumio-data-updated"));
  }
  const title = pathname === "/upload" ? "Document library" : pathname === "/chat" ? "Chat workspace" :
    pathname === "/integrations" ? "Website embeds" : "Overview";

  if (embedPage) return <div className="embed-shell">{children}</div>;
  if (authPage) return <div className="auth-shell"><div className="auth-top"><Link href="/login" className="brand-lockup">
    <span className="brand-mark"><Sparkles size={19} /></span><span><strong>{COMPANY_NAME}</strong><small>DOCUMENT INTELLIGENCE</small></span>
  </Link><button className="icon-button" aria-label="Toggle color theme" onClick={toggleTheme}>{theme === "dark" ? <Sun size={19} /> : <Moon size={19} />}</button></div>{children}</div>;
  if (loading || !user) return <div className="auth-loading">Checking your session…</div>;

  return <div className={`app-frame ${collapsed ? "sidebar-is-collapsed" : ""}`}>
    {menuOpen && <button aria-label="Close navigation" className="mobile-scrim" onClick={() => setMenuOpen(false)} />}
    <aside className={`sidebar ${menuOpen ? "sidebar-open" : ""}`}>
      <div className="sidebar-top">
        <Link href="/" className="brand-lockup" onClick={() => setMenuOpen(false)}>
          <span className="brand-mark"><Sparkles size={19} strokeWidth={2.4} /></span>
          <span className="brand-copy"><strong>{COMPANY_NAME}</strong><small>DOCUMENT INTELLIGENCE</small></span>
        </Link>
        <button className="sidebar-close" aria-label={menuOpen ? "Close navigation" : collapsed ? "Expand sidebar" : "Collapse sidebar"}
          title={collapsed ? "Expand sidebar" : "Collapse sidebar"} onClick={toggleSidebar}>
          {collapsed ? <PanelLeftOpen size={18} /> : <PanelLeftClose size={18} />}</button>
      </div>
      <button className="new-chat" onClick={newChat} title="New conversation"><Plus size={18} /><span className="new-chat-text">New conversation</span></button>
      <div className="sidebar-label">WORKSPACE</div>
      <nav className="primary-nav" aria-label="Main navigation">{navigation.map(item => {
        const Icon = item.icon;
        const active = pathname === item.href;
        return <Link href={item.href} key={item.href} title={item.label} className={`nav-item ${active ? "nav-active" : ""}`} onClick={() => setMenuOpen(false)}>
          <Icon size={18} /><span>{item.label}</span>{active && <ChevronRight size={15} className="nav-arrow" />}
        </Link>;
      })}</nav>
      <div className="sidebar-label recent-label">RECENT CHATS <span>{sessions.length}</span></div>
      <div className="recent-list">{sessions.length === 0 ? <p className="recent-empty">Your conversations will appear here.</p> : sessions.map(session =>
        <div className="recent-entry" key={session.id}>
          <Link className="recent-item" href={`/chat?session=${encodeURIComponent(session.id)}`} title={session.title}
            onClick={() => { setMenuOpen(false); setActionsFor(null); }}>
            {session.view_only ? <Eye size={16} /> : <MessageSquareText size={16} />}
            <span>{session.title}</span>{session.view_only && <small>View Only</small>}
          </Link>
          {!session.view_only && <button className="recent-more" aria-label={`Actions for ${session.title}`}
            aria-expanded={actionsFor === session.id} onClick={() => setActionsFor(previous => previous === session.id ? null : session.id)}>
            <MoreHorizontal size={17} /></button>}
          {actionsFor === session.id && !session.view_only && <div className="recent-menu">
            <button onClick={() => { setAction({ kind: "rename", session }); setActionsFor(null); }}>Rename</button>
            <button onClick={() => { setShareTarget(session); setActionsFor(null); }}>Share view only</button>
            <button className="menu-danger" onClick={() => { setAction({ kind: "delete", session }); setActionsFor(null); }}>Delete</button>
          </div>}
        </div>)}</div>
      <div className="sidebar-bottom">
        <div className="workspace-card"><div className="workspace-icon">{user.display_name.slice(0, 1).toUpperCase()}</div>
          <div className="workspace-copy"><strong>{user.display_name}</strong><span>{user.email}</span></div></div>
        <button className="sign-out" title="Sign out" onClick={() => setAction({ kind: "signout" })}><LogOut size={15} /><span>Sign out</span></button>
        <div className="sidebar-foot"><span className="status-dot" data-online={connected === true} />
          {connected === null ? "Checking backend" : connected ? "Backend connected" : "Backend offline"}</div>
      </div>
    </aside>
    <div className="main-frame">
      <header className="topbar">
        <div className="topbar-left"><button className="icon-button mobile-menu" aria-label="Open navigation" onClick={() => setMenuOpen(true)}><Menu size={20} /></button>
          <span className="topbar-root">Workspace</span><ChevronRight size={15} className="topbar-divider" /><strong>{title}</strong></div>
        <div className="topbar-actions">
          <button className="icon-button" title={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"} aria-label="Toggle color theme" onClick={toggleTheme}>
            {theme === "dark" ? <Sun size={19} /> : <Moon size={19} />}
          </button>
          <Link href="/upload" className="top-upload"><Upload size={16} /><span>Upload</span></Link>
          <span className="avatar" aria-label={user.display_name}>{user.display_name.slice(0, 1).toUpperCase()}</span>
        </div>
      </header>
      <main className="main-content">{children}</main>
    </div>
    {action && <ConfirmDialog key={action.kind + ("session" in action ? action.session.id : "")}
      title={action.kind === "signout" ? "Sign out?" : action.kind === "delete" ? "Delete conversation?" : "Rename conversation?"}
      description={action.kind === "signout" ? "You will need to sign in again to access your workspace." :
        action.kind === "delete" ? `“${action.session.title}” and its complete history will be removed for everyone with access.` :
        `Choose a new name for “${action.session.title}”.`}
      confirmLabel={action.kind === "signout" ? "Sign out" : action.kind === "delete" ? "Delete conversation" : "Save name"}
      initialValue={action.kind === "rename" ? action.session.title : undefined}
      inputLabel={action.kind === "rename" ? "Conversation name" : undefined}
      danger={action.kind === "delete"} onClose={() => setAction(null)} onConfirm={confirmAction} />}
    {shareTarget && <ShareDialog sessionId={shareTarget.id} title={shareTarget.title} onClose={() => setShareTarget(null)} />}
  </div>;
}
