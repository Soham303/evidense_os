"use client";

import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

export default function AnalyticsPage() {
  const { activeWorkspace } = useAuth();
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    if (!activeWorkspace) return;
    apiFetch(`/analytics?workspace_id=${activeWorkspace.id}`).then(setData);
  }, [activeWorkspace]);

  const s = data?.summary || {};
  const metrics = [
    { label: "Total Documents", value: s.total_documents ?? 0 },
    { label: "Processed", value: s.processed_documents ?? 0 },
    { label: "Failed", value: s.failed_documents ?? 0 },
    { label: "Pages Extracted", value: s.total_pages ?? 0 },
    { label: "Indexed Chunks", value: s.total_chunks ?? 0 },
    { label: "Avg Ingestion", value: `${s.avg_processing_ms ?? 0} ms` },
    { label: "Search Queries", value: s.total_searches ?? 0 },
    { label: "Avg Search Latency", value: `${s.avg_search_latency_ms ?? 0} ms` },
  ];

  return (
    <AppShell title="Analytics" subtitle="Real database-backed ingestion, retrieval, and usage metrics">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {metrics.map((m) => (
          <div key={m.label} className="surface-card rounded-xl p-4">
            <div className="text-xs text-zinc-400">{m.label}</div>
            <div className="mt-2 text-2xl font-semibold text-white">{m.value}</div>
          </div>
        ))}
      </div>

      <div className="mt-6 grid gap-5 lg:grid-cols-2">
        <div className="surface-card rounded-xl p-5">
          <h3 className="mb-4 text-sm font-semibold text-white">Documents by Type</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.document_types || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                <XAxis dataKey="name" stroke="#71718a" fontSize={11} />
                <YAxis stroke="#71718a" fontSize={11} allowDecimals={false} />
                <Tooltip contentStyle={{ backgroundColor: "#111117", border: "1px solid rgba(255,255,255,0.1)", fontSize: 12 }} />
                <Bar dataKey="value" fill="#6366f1" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="surface-card rounded-xl p-5">
          <h3 className="mb-4 text-sm font-semibold text-white">Top Extracted Topics</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data?.popular_topics?.slice(0, 8) || []} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
                <XAxis type="number" stroke="#71718a" fontSize={11} allowDecimals={false} />
                <YAxis dataKey="name" type="category" width={120} stroke="#71718a" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: "#111117", border: "1px solid rgba(255,255,255,0.1)", fontSize: 12 }} />
                <Bar dataKey="mentions" fill="#8b5cf6" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
