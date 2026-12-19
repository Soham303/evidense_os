"use client";

import React, { useCallback, useEffect, useState } from "react";
import { KeyRound, Plus, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { formatDate } from "@/lib/utils";

export default function ProfilePage() {
  const { user } = useAuth();
  const [keys, setKeys] = useState<any[]>([]);
  const [keyName, setKeyName] = useState("");
  const [createdKey, setCreatedKey] = useState<string | null>(null);

  const loadKeys = useCallback(async () => {
    const data = await apiFetch<any[]>("/users/me/api-keys");
    setKeys(data);
  }, []);

  useEffect(() => {
    loadKeys();
  }, [loadKeys]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!keyName.trim()) return;
    const res = await apiFetch<{ secret_key: string }>("/users/me/api-keys", {
      method: "POST",
      body: JSON.stringify({ name: keyName.trim() }),
    });
    setCreatedKey(res.secret_key);
    setKeyName("");
    await loadKeys();
  };

  const handleRevoke = async (id: string) => {
    await apiFetch(`/users/me/api-keys/${id}`, { method: "DELETE" });
    await loadKeys();
  };

  return (
    <AppShell title="Profile & API Keys" subtitle="Manage your identity and programmatic access keys">
      <div className="surface-card rounded-xl p-5">
        <div className="text-sm font-semibold text-white">{user?.full_name || "Researcher"}</div>
        <div className="mt-0.5 text-xs text-zinc-400">{user?.email}</div>
        <div className="mt-2 inline-block rounded bg-white/[0.06] px-2 py-0.5 text-[10px] uppercase text-zinc-300">
          Role: {user?.role}
        </div>
      </div>

      <div className="surface-card mt-6 rounded-xl p-5">
        <div className="mb-4 flex items-center gap-2">
          <KeyRound className="h-4 w-4 text-indigo-400" />
          <h2 className="text-sm font-semibold text-white">API Keys</h2>
        </div>

        <form onSubmit={handleCreate} className="flex gap-2">
          <input value={keyName} onChange={(e) => setKeyName(e.target.value)} placeholder="Key label (e.g. CLI Automation)" className="input-field max-w-sm" required />
          <button type="submit" className="btn-primary">
            <Plus className="h-3.5 w-3.5" />
            Generate key
          </button>
        </form>

        {createdKey && (
          <div className="mt-4 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
            Copy this key now — it will not be shown again:
            <code className="mt-1 block break-all rounded bg-black/40 p-2 font-mono text-[11px] text-white">
              {createdKey}
            </code>
          </div>
        )}

        <div className="mt-5 divide-y divide-white/[0.05]">
          {keys.length === 0 ? (
            <p className="py-4 text-xs text-zinc-500">No active API keys.</p>
          ) : (
            keys.map((k) => (
              <div key={k.id} className="flex items-center justify-between py-3 text-xs">
                <div>
                  <div className="font-medium text-zinc-200">{k.name}</div>
                  <div className="font-mono text-[11px] text-zinc-500">{k.key_prefix}•••••••• · Created {formatDate(k.created_at)}</div>
                </div>
                <button onClick={() => handleRevoke(k.id)} className="text-zinc-500 hover:text-red-400 transition">
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))
          )}
        </div>
      </div>
    </AppShell>
  );
}
