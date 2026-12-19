"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Plus, UserPlus } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

export default function SettingsPage() {
  const { activeWorkspace, refreshWorkspaces } = useAuth();
  const [members, setMembers] = useState<any[]>([]);
  const [name, setName] = useState("");
  const [strategy, setStrategy] = useState("recursive");
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState("editor");
  const [newWsName, setNewWsName] = useState("");
  const [message, setMessage] = useState("");

  const load = useCallback(async () => {
    if (!activeWorkspace) return;
    setName(activeWorkspace.name);
    setStrategy(activeWorkspace.default_chunking_strategy || "recursive");
    const m = await apiFetch<any[]>(`/workspaces/${activeWorkspace.id}/members`);
    setMembers(m);
  }, [activeWorkspace]);

  useEffect(() => {
    load();
  }, [load]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace) return;
    await apiFetch(`/workspaces/${activeWorkspace.id}`, {
      method: "PATCH",
      body: JSON.stringify({ name, default_chunking_strategy: strategy }),
    });
    await refreshWorkspaces();
    setMessage("Workspace settings saved.");
  };

  const handleInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace || !inviteEmail.trim()) return;
    await apiFetch(`/workspaces/${activeWorkspace.id}/invitations`, {
      method: "POST",
      body: JSON.stringify({ email: inviteEmail.trim(), role: inviteRole }),
    });
    setInviteEmail("");
    setMessage("Invitation created.");
  };

  const handleCreateWs = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newWsName.trim()) return;
    await apiFetch("/workspaces", {
      method: "POST",
      body: JSON.stringify({ name: newWsName.trim() }),
    });
    setNewWsName("");
    await refreshWorkspaces();
    setMessage("New workspace created.");
  };

  return (
    <AppShell title="Workspace Settings" subtitle="Manage configuration, members, roles, and multi-tenant workspaces">
      {message && (
        <div className="mb-4 rounded-lg border border-emerald-500/25 bg-emerald-500/10 px-4 py-2 text-xs text-emerald-300">
          {message}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <form onSubmit={handleSave} className="surface-card space-y-4 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-white">General Configuration</h2>
          <div>
            <label className="mb-1 block text-xs text-zinc-400">Workspace name</label>
            <input value={name} onChange={(e) => setName(e.target.value)} className="input-field" />
          </div>
          <div>
            <label className="mb-1 block text-xs text-zinc-400">Default chunking strategy</label>
            <select value={strategy} onChange={(e) => setStrategy(e.target.value)} className="input-field">
              <option value="recursive">Recursive</option>
              <option value="paragraph">Paragraph-aware</option>
              <option value="semantic">Semantic shift</option>
              <option value="fixed">Fixed-size</option>
            </select>
          </div>
          <button type="submit" className="btn-primary">Save changes</button>
        </form>

        <form onSubmit={handleCreateWs} className="surface-card space-y-4 rounded-xl p-5">
          <h2 className="text-sm font-semibold text-white">Create Another Workspace</h2>
          <p className="text-xs text-zinc-400">Workspaces enforce strict server-side multi-tenant data isolation.</p>
          <input value={newWsName} onChange={(e) => setNewWsName(e.target.value)} placeholder="e.g. Biomedical Research" className="input-field" required />
          <button type="submit" className="btn-secondary">
            <Plus className="h-3.5 w-3.5" />
            Create workspace
          </button>
        </form>
      </div>

      <div className="surface-card mt-6 rounded-xl p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-sm font-semibold text-white">Members & Invitations</h2>
          <form onSubmit={handleInvite} className="flex flex-wrap items-center gap-2">
            <input value={inviteEmail} onChange={(e) => setInviteEmail(e.target.value)} type="email" placeholder="colleague@org.dev" className="input-field w-56" required />
            <select value={inviteRole} onChange={(e) => setInviteRole(e.target.value)} className="rounded-lg border border-white/10 bg-[#0d0d14] px-3 py-2.5 text-xs text-zinc-200">
              <option value="viewer">Viewer</option>
              <option value="editor">Editor</option>
              <option value="admin">Admin</option>
            </select>
            <button type="submit" className="btn-primary">
              <UserPlus className="h-3.5 w-3.5" />
              Invite
            </button>
          </form>
        </div>

        <div className="divide-y divide-white/[0.05]">
          {members.map((m) => (
            <div key={m.id} className="flex items-center justify-between py-3 text-xs">
              <div>
                <div className="font-medium text-zinc-100">{m.full_name || m.email}</div>
                <div className="text-zinc-500">{m.email}</div>
              </div>
              <span className="rounded-full bg-indigo-500/10 px-2.5 py-0.5 text-[11px] capitalize text-indigo-300">
                {m.role}
              </span>
            </div>
          ))}
        </div>
      </div>
    </AppShell>
  );
}
