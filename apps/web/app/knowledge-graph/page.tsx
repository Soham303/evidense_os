"use client";

import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { Search } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

const TYPE_COLORS: Record<string, string> = {
  technology: "#6366f1",
  concept: "#8b5cf6",
  organization: "#10b981",
  person: "#f59e0b",
  topic: "#38bdf8",
};

export default function KnowledgeGraphPage() {
  const { activeWorkspace } = useAuth();
  const [graph, setGraph] = useState<{ nodes: any[]; edges: any[]; stats: any }>({
    nodes: [],
    edges: [],
    stats: { node_count: 0, edge_count: 0, types: {} },
  });
  const [typeFilter, setTypeFilter] = useState("all");
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<any>(null);

  useEffect(() => {
    if (!activeWorkspace) return;
    const params = new URLSearchParams({ workspace_id: activeWorkspace.id });
    if (typeFilter !== "all") params.set("entity_type", typeFilter);
    if (query.trim()) params.set("q", query.trim());
    apiFetch(`/knowledge-graph?${params}`).then(setGraph);
  }, [activeWorkspace, typeFilter, query]);

  const positionedNodes = useMemo(() => {
    const n = graph.nodes.length;
    const cx = 360;
    const cy = 240;
    return graph.nodes.map((node, i) => {
      const ring = i < 8 ? 115 : i < 20 ? 185 : 225;
      const angle = (2 * Math.PI * i) / Math.max(n, 1) - Math.PI / 2;
      return {
        ...node,
        x: cx + Math.cos(angle) * ring,
        y: cy + Math.sin(angle) * ring * 0.85,
      };
    });
  }, [graph.nodes]);

  const nodeMap = useMemo(() => {
    const m = new Map<string, any>();
    positionedNodes.forEach((n) => m.set(n.id, n));
    return m;
  }, [positionedNodes]);

  return (
    <AppShell
      title="Knowledge Graph"
      subtitle={`${graph.stats.node_count} entities · ${graph.stats.edge_count} relationships (NetworkX prominence)`}
    >
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-zinc-500" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter entities…"
            className="input-field pl-9"
          />
        </div>
        <select
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
          className="rounded-lg border border-white/10 bg-[#0d0d14] px-3 py-2.5 text-xs text-zinc-200"
        >
          <option value="all">All entity types</option>
          <option value="technology">Technology</option>
          <option value="concept">Concept</option>
          <option value="organization">Organization</option>
          <option value="person">Person</option>
          <option value="topic">Topic</option>
        </select>
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <div className="surface-card rounded-xl p-2 lg:col-span-2">
          {positionedNodes.length === 0 ? (
            <div className="flex h-[480px] items-center justify-center text-xs text-zinc-500">
              No entities extracted yet. Upload documents to populate the knowledge graph.
            </div>
          ) : (
            <svg viewBox="0 0 720 480" className="h-[480px] w-full">
              {graph.edges.map((e) => {
                const s = nodeMap.get(e.source);
                const t = nodeMap.get(e.target);
                if (!s || !t) return null;
                const highlight = selected && (selected.id === s.id || selected.id === t.id);
                return (
                  <line
                    key={e.id}
                    x1={s.x}
                    y1={s.y}
                    x2={t.x}
                    y2={t.y}
                    stroke={highlight ? "#818cf8" : "rgba(255,255,255,0.12)"}
                    strokeWidth={highlight ? 1.8 : 1}
                  />
                );
              })}
              {positionedNodes.map((n) => {
                const color = TYPE_COLORS[n.type] || "#94a3b8";
                const r = 7 + Math.min(n.prominence_score * 16, 12);
                const isSelected = selected?.id === n.id;
                return (
                  <g
                    key={n.id}
                    onClick={() => setSelected(n)}
                    className="cursor-pointer"
                  >
                    <circle
                      cx={n.x}
                      cy={n.y}
                      r={isSelected ? r + 3 : r}
                      fill={color}
                      fillOpacity={isSelected ? 0.95 : 0.72}
                      stroke={isSelected ? "#fff" : "rgba(0,0,0,0.4)"}
                      strokeWidth={isSelected ? 2 : 1}
                    />
                    <text
                      x={n.x}
                      y={n.y + r + 12}
                      textAnchor="middle"
                      fill="#d4d4e0"
                      fontSize="10"
                    >
                      {n.name.slice(0, 18)}
                    </text>
                  </g>
                );
              })}
            </svg>
          )}
        </div>

        <aside className="surface-card rounded-xl p-5">
          <h3 className="text-sm font-semibold text-white">Entity Details</h3>
          {!selected ? (
            <p className="mt-2 text-xs text-zinc-500">
              Select a node on the graph to inspect prominence score, entity type, and linked documents.
            </p>
          ) : (
            <div className="mt-4 space-y-3 text-xs">
              <div>
                <div className="text-base font-semibold text-white">{selected.name}</div>
                <span
                  className="mt-1 inline-block rounded px-2 py-0.5 text-[10px] font-medium capitalize text-white"
                  style={{ backgroundColor: TYPE_COLORS[selected.type] || "#64748b" }}
                >
                  {selected.type}
                </span>
              </div>
              <div className="grid grid-cols-2 gap-2 pt-2">
                <div className="rounded-lg bg-white/[0.03] p-2.5">
                  <div className="text-[10px] text-zinc-500">Mentions</div>
                  <div className="mt-0.5 text-sm font-semibold text-white">{selected.mention_count}</div>
                </div>
                <div className="rounded-lg bg-white/[0.03] p-2.5">
                  <div className="text-[10px] text-zinc-500">Prominence</div>
                  <div className="mt-0.5 text-sm font-semibold text-white">{selected.prominence_score.toFixed(2)}</div>
                </div>
              </div>
              <div className="pt-2">
                <div className="mb-1.5 text-[11px] font-medium text-zinc-400">Linked Documents</div>
                <div className="space-y-1.5">
                  {(selected.documents || []).map((d: any) => (
                    <Link
                      key={d.id}
                      href={`/documents/${d.id}`}
                      className="block rounded-lg bg-white/[0.03] px-3 py-2 text-zinc-200 hover:bg-indigo-500/15"
                    >
                      {d.title}
                    </Link>
                  ))}
                </div>
              </div>
            </div>
          )}
        </aside>
      </div>
    </AppShell>
  );
}
