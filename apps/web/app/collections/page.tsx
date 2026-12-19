"use client";

import React, { useCallback, useEffect, useState } from "react";
import { FolderKanban, Plus, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch, type CollectionItem } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

export default function CollectionsPage() {
  const { activeWorkspace } = useAuth();
  const [collections, setCollections] = useState<CollectionItem[]>([]);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [color, setColor] = useState("#6366f1");

  const load = useCallback(async () => {
    if (!activeWorkspace) return;
    const data = await apiFetch<CollectionItem[]>(`/collections?workspace_id=${activeWorkspace.id}`);
    setCollections(data);
  }, [activeWorkspace]);

  useEffect(() => {
    load();
  }, [load]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace || !name.trim()) return;
    await apiFetch("/collections", {
      method: "POST",
      body: JSON.stringify({
        workspace_id: activeWorkspace.id,
        name: name.trim(),
        description: description.trim() || undefined,
        color,
      }),
    });
    setName("");
    setDescription("");
    await load();
  };

  const handleDelete = async (id: string) => {
    await apiFetch(`/collections/${id}`, { method: "DELETE" });
    await load();
  };

  return (
    <AppShell title="Collections" subtitle="Group related papers, specs, and notes for scoped RAG queries">
      <form onSubmit={handleCreate} className="surface-card flex flex-wrap items-end gap-3 rounded-xl p-5">
        <div className="flex-1 min-w-[200px]">
          <label className="mb-1 block text-xs text-zinc-400">Collection name</label>
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Retrieval Papers" className="input-field" required />
        </div>
        <div className="flex-1 min-w-[220px]">
          <label className="mb-1 block text-xs text-zinc-400">Description</label>
          <input value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Optional focus summary" className="input-field" />
        </div>
        <div>
          <label className="mb-1 block text-xs text-zinc-400">Color</label>
          <input type="color" value={color} onChange={(e) => setColor(e.target.value)} className="h-10 w-12 cursor-pointer rounded-lg border border-white/10 bg-[#0d0d14] p-1" />
        </div>
        <button type="submit" className="btn-primary h-10">
          <Plus className="h-4 w-4" />
          Create
        </button>
      </form>

      <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {collections.length === 0 ? (
          <div className="surface-card col-span-full rounded-xl p-12 text-center text-xs text-zinc-500">
            No collections yet. Create one above to organize workspace documents.
          </div>
        ) : (
          collections.map((c) => (
            <div key={c.id} className="surface-card flex flex-col rounded-xl p-5">
              <div className="flex items-start justify-between">
                <div className="flex h-9 w-9 items-center justify-center rounded-lg" style={{ backgroundColor: `${c.color}22`, color: c.color }}>
                  <FolderKanban className="h-4 w-4" />
                </div>
                <button onClick={() => handleDelete(c.id)} className="text-zinc-500 hover:text-red-400 transition">
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
              <h3 className="mt-3 text-sm font-semibold text-white">{c.name}</h3>
              <p className="mt-1 text-xs text-zinc-400">{c.description || "Shared workspace collection"}</p>
              <div className="mt-4 text-[11px] text-zinc-500">{c.document_count} document(s)</div>
            </div>
          ))
        )}
      </div>
    </AppShell>
  );
}
