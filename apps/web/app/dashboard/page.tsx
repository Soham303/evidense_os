"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  FileText,
  FlaskConical,
  Layers,
  MessageSquareText,
  Network,
  Search,
  Upload,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch, type DocumentItem } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { formatDate } from "@/lib/utils";

export default function DashboardPage() {
  const { activeWorkspace } = useAuth();
  const [analytics, setAnalytics] = useState<any>(null);
  const [recentDocs, setRecentDocs] = useState<DocumentItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!activeWorkspace) return;
    setLoading(true);
    Promise.all([
      apiFetch(`/analytics?workspace_id=${activeWorkspace.id}`),
      apiFetch<DocumentItem[]>(`/documents?workspace_id=${activeWorkspace.id}&limit=6`),
    ])
      .then(([a, docs]) => {
        setAnalytics(a);
        setRecentDocs(docs);
      })
      .finally(() => setLoading(false));
  }, [activeWorkspace]);

  const s = analytics?.summary || {};
  const cards = [
    { label: "Documents", value: s.total_documents ?? 0, sub: `${s.processed_documents ?? 0} indexed`, icon: FileText },
    { label: "Indexed Chunks", value: s.total_chunks ?? 0, sub: `${s.total_pages ?? 0} pages extracted`, icon: Layers },
    { label: "Graph Entities", value: s.total_entities ?? 0, sub: `${s.total_relationships ?? 0} relationships`, icon: Network },
    { label: "Searches Run", value: s.total_searches ?? 0, sub: `${s.avg_search_latency_ms ?? 0} ms avg`, icon: Search },
  ];

  return (
    <AppShell
      title={activeWorkspace?.name || "Overview"}
      subtitle="Live database-backed research workspace overview"
      actions={
        <Link href="/documents" className="btn-primary">
          <Upload className="h-3.5 w-3.5" />
          Upload document
        </Link>
      }
    >
      {/* KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {cards.map((c) => {
          const Icon = c.icon;
          return (
            <div key={c.label} className="surface-card rounded-xl p-5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-zinc-400">{c.label}</span>
                <Icon className="h-4 w-4 text-indigo-400" />
              </div>
              <div className="mt-3 text-2xl font-semibold tracking-tight text-white">
                {loading ? "—" : c.value}
              </div>
              <div className="mt-1 text-xs text-zinc-500">{c.sub}</div>
            </div>
          );
        })}
      </div>

      {/* Quick Actions */}
      <div className="mt-6 grid gap-4 sm:grid-cols-3">
        {[
          { href: "/assistant", title: "Ask Research Assistant", desc: "Get citation-verified answers from your documents", icon: MessageSquareText },
          { href: "/knowledge-graph", title: "Explore Knowledge Graph", desc: "Inspect extracted entities and cross-document links", icon: Network },
          { href: "/evaluations", title: "Run Evaluation Lab", desc: "Benchmark Precision@K, Recall@K, MRR, and NDCG", icon: FlaskConical },
        ].map((item) => {
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              className="surface-card flex items-start gap-3.5 rounded-xl p-4 transition hover:border-indigo-500/35"
            >
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-indigo-500/10 text-indigo-400">
                <Icon className="h-4 w-4" />
              </div>
              <div>
                <div className="text-sm font-medium text-white">{item.title}</div>
                <div className="mt-0.5 text-xs text-zinc-400">{item.desc}</div>
              </div>
            </Link>
          );
        })}
      </div>

      {/* Recent Documents */}
      <div className="surface-card mt-6 rounded-xl">
        <div className="flex items-center justify-between border-b border-white/[0.06] px-5 py-3.5">
          <h2 className="text-sm font-semibold text-white">Recent Documents</h2>
          <Link href="/documents" className="text-xs font-medium text-indigo-400 hover:text-indigo-300">
            View all
          </Link>
        </div>
        {recentDocs.length === 0 ? (
          <div className="p-10 text-center">
            <p className="text-sm text-zinc-400">No documents uploaded yet.</p>
            <p className="mt-1 text-xs text-zinc-500">
              Upload a PDF, DOCX, TXT, Markdown, or HTML file to start building your index.
            </p>
            <Link href="/documents" className="btn-primary mt-4">
              <Upload className="h-3.5 w-3.5" />
              Upload your first document
            </Link>
          </div>
        ) : (
          <div className="divide-y divide-white/[0.05]">
            {recentDocs.map((doc) => (
              <Link
                key={doc.id}
                href={`/documents/${doc.id}`}
                className="flex items-center justify-between px-5 py-3.5 hover:bg-white/[0.02] transition"
              >
                <div className="min-w-0">
                  <div className="truncate text-sm font-medium text-zinc-100">{doc.title}</div>
                  <div className="mt-0.5 text-xs text-zinc-500">
                    {doc.document_type.toUpperCase()} · {doc.chunk_count} chunks · {doc.entity_count} entities
                  </div>
                </div>
                <div className="flex items-center gap-3">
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
                  <span className="text-xs text-zinc-500">{formatDate(doc.created_at)}</span>
                </div>
              </Link>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}
