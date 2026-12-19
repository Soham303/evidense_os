"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  FileText,
  RefreshCw,
  Search,
  Trash2,
  Upload,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch, type DocumentItem } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { formatBytes, formatDate } from "@/lib/utils";

export default function DocumentsPage() {
  const { activeWorkspace } = useAuth();
  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [selected, setSelected] = useState<Set<string>>(new Set());

  const [uploading, setUploading] = useState(false);
  const [dragOver, setDragOver] = useState(false);
  const [strategy, setStrategy] = useState("recursive");
  const [chunkSize, setChunkSize] = useState(1000);
  const [tags, setTags] = useState("");
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const loadDocs = useCallback(async () => {
    if (!activeWorkspace) return;
    setLoading(true);
    try {
      const params = new URLSearchParams({ workspace_id: activeWorkspace.id });
      if (query) params.set("q", query);
      if (statusFilter) params.set("status", statusFilter);
      const data = await apiFetch<DocumentItem[]>(`/documents?${params}`);
      setDocs(data);
    } finally {
      setLoading(false);
    }
  }, [activeWorkspace, query, statusFilter]);

  useEffect(() => {
    loadDocs();
  }, [loadDocs]);

  const handleFiles = async (fileList: FileList | null) => {
    if (!fileList || !activeWorkspace) return;
    setUploading(true);
    setFeedback(null);
    let okCount = 0;
    let lastErr = "";
    for (const file of Array.from(fileList)) {
      const form = new FormData();
      form.append("workspace_id", activeWorkspace.id);
      form.append("file", file);
      form.append("chunking_strategy", strategy);
      form.append("chunk_size", String(chunkSize));
      if (tags.trim()) form.append("tags", tags.trim());
      try {
        await apiFetch("/documents/upload", { method: "POST", body: form });
        okCount += 1;
      } catch (err: any) {
        lastErr = err.message || "Upload failed";
      }
    }
    setUploading(false);
    if (okCount > 0) {
      setFeedback({ type: "ok", text: `Uploaded and indexed ${okCount} document(s).` });
      await loadDocs();
    } else if (lastErr) {
      setFeedback({ type: "err", text: lastErr });
    }
  };

  const handleBulkDelete = async () => {
    if (!activeWorkspace || selected.size === 0) return;
    await apiFetch("/documents/bulk-delete", {
      method: "POST",
      body: JSON.stringify({
        workspace_id: activeWorkspace.id,
        document_ids: Array.from(selected),
      }),
    });
    setSelected(new Set());
    await loadDocs();
  };

  const toggleSelect = (id: string) => {
    const next = new Set(selected);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    setSelected(next);
  };

  return (
    <AppShell
      title="Documents"
      subtitle="Upload, validate, chunk, embed, and manage workspace sources"
      actions={
        <div className="flex items-center gap-2">
          {selected.size > 0 && (
            <button onClick={handleBulkDelete} className="btn-secondary text-red-300 border-red-500/30">
              <Trash2 className="h-3.5 w-3.5" />
              Delete ({selected.size})
            </button>
          )}
          <button onClick={loadDocs} className="btn-secondary">
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        </div>
      }
    >
      {/* Upload Dropzone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragOver(false);
          handleFiles(e.dataTransfer.files);
        }}
        className={`surface-card rounded-xl border-dashed p-6 transition ${
          dragOver ? "border-indigo-500 bg-indigo-500/10" : "border-white/15"
        }`}
      >
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex items-center gap-4">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-indigo-500/15 text-indigo-400">
              <Upload className="h-5 w-5" />
            </div>
            <div>
              <div className="text-sm font-medium text-white">
                {uploading ? "Ingesting & indexing documents…" : "Drop files here to ingest"}
              </div>
              <div className="mt-0.5 text-xs text-zinc-400">
                Supports PDF, DOCX, TXT, Markdown, and HTML (up to 50 MB)
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <select
              value={strategy}
              onChange={(e) => setStrategy(e.target.value)}
              className="rounded-lg border border-white/10 bg-[#0d0d14] px-3 py-2 text-xs text-zinc-200"
              title="Chunking strategy"
            >
              <option value="recursive">Recursive chunking</option>
              <option value="paragraph">Paragraph-aware</option>
              <option value="semantic">Semantic shift</option>
              <option value="fixed">Fixed-size</option>
            </select>
            <input
              type="number"
              min={120}
              max={8000}
              value={chunkSize}
              onChange={(e) => setChunkSize(Number(e.target.value) || 1000)}
              className="w-24 rounded-lg border border-white/10 bg-[#0d0d14] px-3 py-2 text-xs text-zinc-200"
              title="Chunk size"
            />
            <input
              type="text"
              value={tags}
              onChange={(e) => setTags(e.target.value)}
              placeholder="Tags (comma-sep)"
              className="w-36 rounded-lg border border-white/10 bg-[#0d0d14] px-3 py-2 text-xs text-zinc-200 placeholder:text-zinc-500"
            />
            <label className="btn-primary cursor-pointer">
              <Upload className="h-3.5 w-3.5" />
              Browse files
              <input
                type="file"
                multiple
                accept=".pdf,.docx,.txt,.md,.html,.htm"
                className="hidden"
                onChange={(e) => handleFiles(e.target.files)}
              />
            </label>
          </div>
        </div>

        {feedback && (
          <div
            className={`mt-4 rounded-lg px-3 py-2 text-xs ${
              feedback.type === "ok"
                ? "border border-emerald-500/25 bg-emerald-500/10 text-emerald-300"
                : "border border-red-500/25 bg-red-500/10 text-red-300"
            }`}
          >
            {feedback.text}
          </div>
        )}
      </div>

      {/* Filters */}
      <div className="mt-5 flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-zinc-500" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter documents by title or filename…"
            className="input-field pl-9"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-white/10 bg-[#0d0d14] px-3 py-2.5 text-sm text-zinc-200"
        >
          <option value="">All statuses</option>
          <option value="completed">Completed</option>
          <option value="failed">Failed</option>
          <option value="uploaded">Uploaded</option>
        </select>
      </div>

      {/* Table */}
      <div className="surface-card mt-4 overflow-hidden rounded-xl">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-white/[0.06] bg-white/[0.02] text-[11px] font-medium uppercase tracking-wider text-zinc-500">
            <tr>
              <th className="w-10 px-4 py-3" />
              <th className="px-4 py-3">Document</th>
              <th className="px-4 py-3">Type</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Chunks</th>
              <th className="px-4 py-3">Entities</th>
              <th className="px-4 py-3">Size</th>
              <th className="px-4 py-3">Added</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-white/[0.05]">
            {loading ? (
              <tr>
                <td colSpan={8} className="px-4 py-10 text-center text-xs text-zinc-500">
                  Loading documents…
                </td>
              </tr>
            ) : docs.length === 0 ? (
              <tr>
                <td colSpan={8} className="px-4 py-12 text-center text-xs text-zinc-500">
                  No documents found. Drop files above to ingest them into this workspace.
                </td>
              </tr>
            ) : (
              docs.map((doc) => (
                <tr key={doc.id} className="hover:bg-white/[0.02] transition">
                  <td className="px-4 py-3">
                    <input
                      type="checkbox"
                      checked={selected.has(doc.id)}
                      onChange={() => toggleSelect(doc.id)}
                      className="rounded border-white/20 bg-transparent text-indigo-500"
                    />
                  </td>
                  <td className="px-4 py-3">
                    <Link
                      href={`/documents/${doc.id}`}
                      className="flex items-center gap-2.5 font-medium text-zinc-100 hover:text-indigo-300"
                    >
                      <FileText className="h-4 w-4 shrink-0 text-indigo-400" />
                      <span className="truncate max-w-xs">{doc.title}</span>
                    </Link>
                    {doc.tags?.length > 0 && (
                      <div className="mt-1 flex flex-wrap gap-1 pl-6">
                        {doc.tags.map((t) => (
                          <span
                            key={t}
                            className="rounded bg-white/[0.05] px-1.5 py-0.5 text-[10px] text-zinc-400"
                          >
                            {t}
                          </span>
                        ))}
                      </div>
                    )}
                  </td>
                  <td className="px-4 py-3 text-xs text-zinc-400">{doc.document_type.toUpperCase()}</td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                        doc.status === "completed"
                          ? "bg-emerald-500/10 text-emerald-400"
                          : doc.status === "failed"
                          ? "bg-red-500/10 text-red-400"
                          : "bg-indigo-500/10 text-indigo-300"
                      }`}
                    >
                      {doc.status}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-xs text-zinc-300">{doc.chunk_count}</td>
                  <td className="px-4 py-3 text-xs text-zinc-300">{doc.entity_count}</td>
                  <td className="px-4 py-3 text-xs text-zinc-400">{formatBytes(doc.file_size)}</td>
                  <td className="px-4 py-3 text-xs text-zinc-500">{formatDate(doc.created_at)}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </AppShell>
  );
}
