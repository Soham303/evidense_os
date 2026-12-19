"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { apiFetch, clearTokens, getToken, setTokens, type User, type Workspace } from "./api";

interface AuthContextValue {
  user: User | null;
  workspaces: Workspace[];
  activeWorkspace: Workspace | null;
  loading: boolean;
  setActiveWorkspaceId: (id: string) => void;
  refreshWorkspaces: () => Promise<void>;
  login: (email: string, password: string) => Promise<void>;
  register: (fullName: string, email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [activeWorkspaceId, setActiveId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const loadSession = useCallback(async () => {
    const token = getToken();
    if (!token) {
      setUser(null);
      setWorkspaces([]);
      setLoading(false);
      return;
    }
    try {
      const [me, wsList] = await Promise.all([
        apiFetch<User>("/users/me"),
        apiFetch<Workspace[]>("/workspaces"),
      ]);
      setUser(me);
      setWorkspaces(wsList);
      const savedId = typeof window !== "undefined" ? localStorage.getItem("evidenceos_workspace_id") : null;
      if (savedId && wsList.some((w) => w.id === savedId)) {
        setActiveId(savedId);
      } else if (wsList.length > 0) {
        setActiveId(wsList[0].id);
        localStorage.setItem("evidenceos_workspace_id", wsList[0].id);
      }
    } catch {
      clearTokens();
      setUser(null);
      setWorkspaces([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSession();
  }, [loadSession]);

  const setActiveWorkspaceId = (id: string) => {
    setActiveId(id);
    if (typeof window !== "undefined") {
      localStorage.setItem("evidenceos_workspace_id", id);
    }
  };

  const refreshWorkspaces = async () => {
    const wsList = await apiFetch<Workspace[]>("/workspaces");
    setWorkspaces(wsList);
    if (!activeWorkspaceId && wsList.length > 0) {
      setActiveWorkspaceId(wsList[0].id);
    }
  };

  const login = async (email: string, password: string) => {
    const res = await apiFetch<{ access_token: string; refresh_token: string; user: User }>(
      "/auth/login",
      { method: "POST", body: JSON.stringify({ email, password }) }
    );
    setTokens(res.access_token, res.refresh_token);
    await loadSession();
  };

  const register = async (fullName: string, email: string, password: string) => {
    const res = await apiFetch<{ access_token: string; refresh_token: string; user: User }>(
      "/auth/register",
      { method: "POST", body: JSON.stringify({ full_name: fullName, email, password }) }
    );
    setTokens(res.access_token, res.refresh_token);
    await loadSession();
  };

  const logout = async () => {
    try {
      await apiFetch("/auth/logout", { method: "POST" });
    } catch {
      // ignore network error on logout
    }
    clearTokens();
    setUser(null);
    setWorkspaces([]);
    setActiveId(null);
  };

  const activeWorkspace = workspaces.find((w) => w.id === activeWorkspaceId) || workspaces[0] || null;

  return (
    <AuthContext.Provider
      value={{
        user,
        workspaces,
        activeWorkspace,
        loading,
        setActiveWorkspaceId,
        refreshWorkspaces,
        login,
        register,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
