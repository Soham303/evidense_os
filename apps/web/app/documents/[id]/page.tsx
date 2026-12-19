"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { ArrowLeft, MessageSquare, RefreshCw, Trash2 } from "lucide-react";
import Link from "next/link";
import { AppShell } from "@/components/AppShell";
import { apiFetch, type DocumentItem } from "@/lib/api";
import { formatBytes, formatDate } from "@/lib/utils";

export default function DocumentDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const [doc, setDoc] = useState<DocumentItem | null>(null);
  const [chunks, setChunks] = useState<any[]>([]);
  const [comments, setComments] = useState<any[]>([]);
  const [tab, setTab] = useState<"chunks" | "preview" | "comments">("chunks");
  const [newComment, setNewComment] = useState("");
  const [reprocessing, setReprocessing] = useState(false);

  const load = useCallback(async () => {
    if (!params.id) return;
    const [d, ch, cm] = await Promise.all([
      apiFetch<DocumentItem>(`/documents/${params.id}`),
      apiFetch<any[]>(`/documents/${params.id}/chunks`),
      apiFetch<any[]>(`/documents/${params.id}/comments`),
    ]);
    setDoc(d);
    setChunks(ch);
    setComments(cm);
  }, [params.id]);

  useEffect(() => {
    load();
  }, [load]);

  const handleReprocess = async () => {
    if (!doc) return;
    setReprocessing(true);
    try {
      await apiFetch(`/documents/${doc.id}/reprocess`, { method: "POST" });
      await load();
    } finally {
      setReprocessing(false);
    }
  };

  const handleDelete = async () => {
    if (!doc) return;
    await apiFetch(`/documents/${doc.id}`, { method: "DELETE" });
    router.push("/documents");
  };

  const handleAddComment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!doc || !newComment.trim()) return;
    await apiFetch(`/documents/${doc.id}/comments`, {
      method: "POST",
      body: JSON.stringify({ content: newComment.trim() }),
    });
    setNewComment("");
    await load();
  };

  return (
    <AppShell
      title={doc?.title || "Document Details"}
      subtitle={doc ? `${doc.original_filename} · ${formatBytes(doc.file_size)} · ${doc.chunking_strategy}` : ""}
      actions={
        <div className="flex items-center gap-2">
          <Link href="/documents" className="btn-secondary">
            <ArrowLeft className="h-3.5 w-3.5" />
            Back
          </Link>
          <button onClick={handleReprocess} disabled={reprocessing} className="btn-secondary">
            <RefreshCw className={`h-3.5 w-3.5 ${reprocessing ? "animate-spin" : ""}`} />
            Reprocess
          </button>
          <button onClick={handleDelete} className="btn-secondary text-red-300 border-red-500/30">
            <Trash2 className="h-3.5 w-3.5" />
            Delete
          </button>
        </div>
      }
    >
      {doc && (
        <>
          <div className="grid gap-4 sm:grid-cols-4">
            {[
              { label: "Status", value: doc.status.toUpperCase() },
              { label: "Pages", value: doc.page_count },
              { label: "Chunks", value: doc.chunk_count },
              { label: "Entities", value: doc.entity_count },
            ].map((m) => (
              <div key={m.label} className="surface-card rounded-xl p-4">
                <div className="text-[11px] uppercase tracking-wider text-zinc-500">{m.label}</div>
                <div className="mt-1 text-lg font-semibold text-white">{m.value}</div>
              </div>
            ))}
          </div>

          <div className="mt-6 flex gap-2 border-b border-white/[0.06]">
            {(["chunks", "preview", "comments"] as const).map((t) => (
              <button
                key={t}
                onClick={() => setTab(t)}
                className={`border-b-2 px-4 py-2.5 text-xs font-medium capitalize transition ${
                  tab === t
                    ? "border-indigo-500 text-indigo-300"
                    : "border-transparent text-zinc-400 hover:text-zinc-200"
                }`}
              >
                {t} {t === "chunks" ? `(${chunks.length})` : t === "comments" ? `(${comments.length})` : ""}
              </button>
            ))}
          </div>

          {tab === "chunks" && (
            <div className="mt-4 space-y-3">
              {chunks.map((c) => (
                <div key={c.id} className="surface-card rounded-xl p-4">
                  <div className="mb-2 flex items-center justify-between text-[11px] text-zinc-500">
                    <span>
                      Chunk #{c.chunk_index + 1} · Pages {c.page_numbers?.join(", ") || "—"} · {c.token_count} words
                    </span>
                    <span className="capitalize">{c.chunking_strategy}</span>
                  </div>
                  <p className="whitespace-pre-wrap text-xs leading-relaxed text-zinc-300">{c.content}</p>
                  {c.keywords?.length > 0 && (
                    <div className="mt-3 flex flex-wrap gap-1.5">
                      {c.keywords.map((kw: string) => (
                        <span key={kw} className="rounded bg-indigo-500/10 px-1.5 py-0.5 text-[10px] text-indigo-300">
                          {kw}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}

          {tab === "preview" && (
            <div className="surface-card mt-4 rounded-xl p-6">
              <pre className="whitespace-pre-wrap font-sans text-xs leading-relaxed text-zinc-300">
                {doc.extracted_text || "No extracted text available."}
              </pre>
            </div>
          )}

          {tab === "comments" && (
            <div className="mt-4 space-y-4">
              <form onSubmit={handleAddComment} className="flex gap-2">
                <input
                  value={newComment}
                  onChange={(e) => setNewComment(e.target.value)}
                  placeholder="Add a research annotation or comment…"
                  className="input-field"
                />
                <button type="submit" className="btn-primary shrink-0">
                  <MessageSquare className="h-3.5 w-3.5" />
                  Post
                </button>
              </form>
              <div className="space-y-2.5">
                {comments.length === 0 ? (
                  <div className="surface-card rounded-xl p-8 text-center text-xs text-zinc-500">
                    No annotations yet.
                  </div>
                ) : (
                  comments.map((cm) => (
                    <div key={cm.id} className="surface-card rounded-xl p-4">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-medium text-zinc-200">{cm.author_name}</span>
                        <span className="text-zinc-500">{formatDate(cm.created_at)}</span>
                      </div>
                      <p className="mt-1.5 text-xs text-zinc-300">{cm.content}</p>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </>
      )}
    </AppShell>
  );
}
