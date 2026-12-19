"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { apiFetch, AuthUser } from "@/lib/api";

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  dark: boolean;
  toggleDark: () => void;
  setSession: (token: string, refresh: string, user: AuthUser) => void;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside Providers");
  return ctx;
}

export function Providers({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: { queries: { staleTime: 15_000, retry: 1 } },
      })
  );
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [dark, setDark] = useState(false);

  useEffect(() => {
    const savedDark = window.localStorage.getItem("av_theme") === "dark";
    setDark(savedDark);
    document.documentElement.classList.toggle("dark", savedDark);

    const token = window.localStorage.getItem("av_access_token");
    if (!token) {
      setLoading(false);
      return;
    }
    apiFetch<{ id: string; email: string; full_name: string; roles: string[]; institution?: { id: string } }>("/auth/me")
      .then((me) => {
        setUser({
          id: me.id,
          email: me.email,
          full_name: me.full_name,
          roles: me.roles,
          institution_id: me.institution?.id ?? null,
        });
      })
      .catch(() => {
        window.localStorage.removeItem("av_access_token");
        window.localStorage.removeItem("av_refresh_token");
      })
      .finally(() => setLoading(false));
  }, []);

  const toggleDark = () => {
    setDark((prev) => {
      const next = !prev;
      window.localStorage.setItem("av_theme", next ? "dark" : "light");
      document.documentElement.classList.toggle("dark", next);
      return next;
    });
  };

  const setSession = (token: string, refresh: string, nextUser: AuthUser) => {
    window.localStorage.setItem("av_access_token", token);
    window.localStorage.setItem("av_refresh_token", refresh);
    setUser(nextUser);
  };

  const logout = () => {
    apiFetch("/auth/logout", { method: "POST" }).catch(() => {});
    window.localStorage.removeItem("av_access_token");
    window.localStorage.removeItem("av_refresh_token");
    setUser(null);
    queryClient.clear();
  };

  return (
    <QueryClientProvider client={queryClient}>
      <AuthContext.Provider value={{ user, loading, dark, toggleDark, setSession, logout }}>
        {children}
      </AuthContext.Provider>
    </QueryClientProvider>
  );
}
