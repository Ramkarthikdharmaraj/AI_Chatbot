"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
import { ArrowRight, LockKeyhole, Sparkles } from "lucide-react";
import { api } from "@/lib/api";
import { loginSchema, registerSchema, validationMessage } from "@/lib/validation";
import { useAuth } from "./AuthProvider";

export default function AuthForm({ mode }: { mode: "login" | "register" }) {
  const router = useRouter();
  const { setUser } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const registering = mode === "register";

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setError("");
    const parsed = registering
      ? registerSchema.safeParse({ email, password, display_name: displayName })
      : loginSchema.safeParse({ email, password });
    if (!parsed.success) { setError(validationMessage(parsed.error)); return; }
    setBusy(true);
    try {
      const user = registering
        ? await api.register({ email, password, display_name: displayName })
        : await api.login({ email, password });
      setUser(user);
      router.replace("/");
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Unable to continue"); }
    finally { setBusy(false); }
  }

  return <div className="auth-page page-enter"><div className="auth-card">
    <div className="auth-emblem"><Sparkles size={24} /></div>
    <span className="card-kicker">YOUR PRIVATE KNOWLEDGE WORKSPACE</span>
    <h1>{registering ? "Create your account" : "Welcome back"}</h1>
    <p>{registering ? "Keep your documents and conversations in your own space." : "Sign in to access your documents and conversations."}</p>
    <form onSubmit={submit} noValidate>
      {registering && <label>Display name<input value={displayName} onChange={event => setDisplayName(event.target.value)}
        autoComplete="name" maxLength={60} placeholder="Your name" required /></label>}
      <label>Email address<input type="email" value={email} onChange={event => setEmail(event.target.value)}
        autoComplete="email" maxLength={255} placeholder="you@example.com" required /></label>
      <label>Password<input type="password" value={password} onChange={event => setPassword(event.target.value)}
        autoComplete={registering ? "new-password" : "current-password"} maxLength={128} placeholder="••••••••••••" required /></label>
      {registering && <small className="auth-help">Use 12 or more characters with uppercase, lowercase, a number, and a symbol.</small>}
      {error && <div className="alert-error" role="alert">{error}</div>}
      <button className="button-primary auth-submit" disabled={busy} type="submit">{busy ? "Please wait…" : registering ? "Create account" : "Sign in"}<ArrowRight size={17} /></button>
    </form>
    <div className="auth-switch">{registering ? "Already have an account?" : "New to Lumio?"} <Link href={registering ? "/login" : "/register"}>
      {registering ? "Sign in" : "Create an account"}</Link></div>
    <div className="auth-trust"><LockKeyhole size={15} /> Your workspace is protected with signed sessions.</div>
  </div></div>;
}
