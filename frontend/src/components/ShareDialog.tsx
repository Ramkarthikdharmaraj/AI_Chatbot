"use client";

import { FormEvent, useEffect, useState } from "react";
import { api, SharedUser } from "@/lib/api";

export default function ShareDialog({ sessionId, title, onClose }: {
  sessionId: string; title: string; onClose: () => void;
}) {
  const [email, setEmail] = useState("");
  const [users, setUsers] = useState<SharedUser[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    api.shares(sessionId).then(items => { if (active) setUsers(items); })
      .catch(cause => { if (active) setError(cause instanceof Error ? cause.message : "Could not load shares"); });
    return () => { active = false; };
  }, [sessionId]);

  async function share(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError("");
    try {
      const user = await api.shareSession(sessionId, email);
      setUsers(previous => previous.some(item => item.id === user.id) ? previous : [...previous, user]);
      setEmail("");
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Could not share conversation"); }
    finally { setBusy(false); }
  }

  async function revoke(userId: string) {
    setBusy(true); setError("");
    try { await api.revokeShare(sessionId, userId); setUsers(previous => previous.filter(item => item.id !== userId)); }
    catch (cause) { setError(cause instanceof Error ? cause.message : "Could not remove access"); }
    finally { setBusy(false); }
  }

  return <div className="dialog-backdrop" onMouseDown={event => { if (event.target === event.currentTarget) onClose(); }}>
    <div role="dialog" aria-modal="true" aria-labelledby="share-dialog-title" className="dialog-card"
      onKeyDown={event => { if (event.key === "Escape" && !busy) onClose(); }}>
      <h2 id="share-dialog-title">Share conversation</h2>
      <p>Give a registered user read-only access to “{title}”. They can view the full conversation and citations.</p>
      <form onSubmit={share}><label className="dialog-field">User email
        <input type="email" autoFocus value={email} onChange={event => setEmail(event.target.value)}
          placeholder="colleague@example.com" required maxLength={255} /></label>
        <button type="submit" className="button-primary" disabled={busy || !email.trim()}>Share view only</button></form>
      <div className="shared-users"><strong>People with access</strong>
        {users.length === 0 ? <p>No one else has access yet.</p> : users.map(user =>
          <div className="shared-user" key={user.id}><span><b>{user.display_name}</b><small>{user.email}</small></span>
            <button type="button" onClick={() => void revoke(user.id)} disabled={busy}>Remove</button></div>)}</div>
      {error && <div className="alert-error" role="alert">{error}</div>}
      <div className="dialog-actions"><button className="outline-button" onClick={onClose} disabled={busy}>Done</button></div>
    </div>
  </div>;
}
