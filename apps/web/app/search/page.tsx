"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Clock, FileText, Search } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch, type SearchResult } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

export default function SearchPage() {
  const { activeWorkspace } = useAuth();
  const [query, setQuery] = useState("");
  const [mode, setMode] = useState<"hybrid" | "semantic" | "keyword">("hybrid");
  const [results, setResults] = useState<SearchResult[]>([]);
  const [latency, setLatency] = useState<number | null>(null);
  const [history, setHistory] = useState<any[]>([]);
  const [searching, setSearching] = useState(false);

  const loadHistory = async () => {
    if (!activeWorkspace) return;
    const h = await apiFetch<any[]>(`/search/history?workspace_id=${activeWorkspace.id}&limit=10`);
    setHistory(h);
  };

  useEffect(() => {
    loadHistory();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeWorkspace]);

  const handleSearch = async (e?: React.FormEvent, overrideQuery?: string) => {
    e?.preventDefault();
    const q = (overrideQuery ?? query).trim();
    if (!activeWorkspace || !q) return;
    setSearching(true);
    try {
      const res = await apiFetch<{ results: SearchResult[]; latency_ms: number }>("/search", {
        method: "POST",
        body: JSON.stringify({ workspace_id: activeWorkspace.id, query: q, mode, top_k: 12 }),
      });
      setResults(res.results);
      setLatency(res.latency_ms);
      await loadHistory();
    } finally {
      setSearching(false);
    }
  };

  return (
    <AppShell title="Hybrid Search" subtitle="BM25 keyword + dense vector search with Reciprocal Rank Fusion">
      <form onSubmit={handleSearch} className="surface-card flex flex-wrap items-center gap-3 rounded-xl p-4">
        <div className="relative flex-1 min-w-[260px]">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-zinc-500" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search concepts, methods, citations, or exact phrases…"
            className="input-field pl-9"
          />
        </div>
        <select
          value={mode}
          onChange={(e) => setMode(e.target.value as any)}
          className="rounded-lg border border-white/10 bg-[#0d0d14] px-3 py-2.5 text-xs text-zinc-200"
        >
          <option value="hybrid">Hybrid (RRF)</option>
          <option value="semantic">Semantic Vector</option>
          <option value="keyword">BM25 Keyword</option>
        </select>
        <button type="submit" disabled={searching} className="btn-primary h-10">
          {searching ? "Searching…" : "Search"}
        </button>
      </form>

      <div className="mt-6 grid gap-6 lg:grid-cols-4">
        <div className="space-y-3 lg:col-span-3">
          {latency !== null && (
            <div className="text-xs text-zinc-500">
              {results.length} result(s) in {latency} ms ({mode})
            </div>
          )}
          {results.length === 0 ? (
            <div className="surface-card rounded-xl p-12 text-center text-xs text-zinc-500">
              Run a query to inspect ranked chunks with BM25, vector, and rerank scores.
            </div>
          ) : (
            results.map((r) => (
              <div key={r.chunk_id} className="surface-card rounded-xl p-5">
                <div className="flex items-start justify-between gap-4">
                  <Link
                    href={`/documents/${r.document_id}`}
                    className="flex items-center gap-2 text-sm font-semibold text-white hover:text-indigo-300"
                  >
                    <FileText className="h-4 w-4 text-indigo-400" />
                    {r.document_title}
                  </Link>
                  <div className="flex shrink-0 gap-1.5 text-[10px]">
                    <span className="rounded bg-indigo-500/15 px-2 py-0.5 text-indigo-300">
                      Score {r.score.toFixed(2)}
                    </span>
                    <span className="rounded bg-white/[0.05] px-2 py-0.5 text-zinc-400">
                      BM25 {r.bm25_score.toFixed(2)}
                    </span>
                    <span className="rounded bg-white/[0.05] px-2 py-0.5 text-zinc-400">
                      Vec {r.vector_score.toFixed(2)}
                    </span>
                  </div>
                </div>
                <p className="mt-2.5 text-xs leading-relaxed text-zinc-300">{r.content}</p>
                <div className="mt-3 text-[11px] text-zinc-500">
                  Pages: {r.page_numbers?.join(", ") || "—"} {r.section_title ? `· ${r.section_title}` : ""}
                </div>
              </div>
            ))
          )}
        </div>

        <aside className="surface-card h-fit rounded-xl p-4">
          <div className="mb-3 flex items-center gap-2 text-xs font-semibold text-zinc-300">
            <Clock className="h-3.5 w-3.5 text-zinc-500" />
            Recent Searches
          </div>
          {history.length === 0 ? (
            <p className="text-xs text-zinc-500">No history yet.</p>
          ) : (
            <div className="space-y-1.5">
              {history.map((h) => (
                <button
                  key={h.id}
                  onClick={() => {
                    setQuery(h.query);
                    handleSearch(undefined, h.query);
                  }}
                  className="block w-full rounded-lg px-2.5 py-2 text-left text-xs text-zinc-400 hover:bg-white/[0.04] hover:text-zinc-100 transition"
                >
                  <div className="truncate">{h.query}</div>
                  <div className="mt-0.5 text-[10px] text-zinc-500">
                    {h.mode} · {h.result_count} hits · {h.latency_ms} ms
                  </div>
                </button>
              ))}
            </div>
          )}
        </aside>
      </div>
    </AppShell>
  );
}
