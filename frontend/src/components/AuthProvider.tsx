"use client";

import { createContext, useContext, useEffect, useState } from "react";
import { api, User } from "@/lib/api";

type AuthState = { user: User | null; loading: boolean; setUser: (user: User | null) => void;
                   logout: () => Promise<void> };
const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    if (window.location.pathname.startsWith("/embed/")) { setLoading(false); return; }
    let active = true;
    api.me().then(value => { if (active) setUser(value); })
      .catch(() => { if (active) setUser(null); })
      .finally(() => { if (active) setLoading(false); });
    const unauthorized = () => setUser(null);
    window.addEventListener("lumio-unauthorized", unauthorized);
    return () => { active = false; window.removeEventListener("lumio-unauthorized", unauthorized); };
  }, []);
  async function logout() { await api.logout(); setUser(null); }
  return <AuthContext.Provider value={{ user, loading, setUser, logout }}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const value = useContext(AuthContext);
  if (!value) throw new Error("AuthProvider is missing");
  return value;
}
