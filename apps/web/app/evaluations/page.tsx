"use client";

import React, { useCallback, useEffect, useState } from "react";
import { FlaskConical, Play, Plus } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { formatPercent } from "@/lib/utils";

export default function EvaluationsPage() {
  const { activeWorkspace } = useAuth();
  const [datasets, setDatasets] = useState<any[]>([]);
  const [runs, setRuns] = useState<any[]>([]);
  const [dsName, setDsName] = useState("");
  const [selectedDs, setSelectedDs] = useState("");
  const [runName, setRunName] = useState("");
  const [mode, setMode] = useState("hybrid");
  const [running, setRunning] = useState(false);

  const load = useCallback(async () => {
    if (!activeWorkspace) return;
    const [d, r] = await Promise.all([
      apiFetch<any[]>(`/evaluations/datasets?workspace_id=${activeWorkspace.id}`),
      apiFetch<any[]>(`/evaluations/runs?workspace_id=${activeWorkspace.id}`),
    ]);
    setDatasets(d);
    setRuns(r);
    if (!selectedDs && d.length > 0) setSelectedDs(d[0].id);
  }, [activeWorkspace, selectedDs]);

  useEffect(() => {
    load();
  }, [load]);

  const handleCreateDataset = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace || !dsName.trim()) return;
    const ds = await apiFetch("/evaluations/datasets", {
      method: "POST",
      body: JSON.stringify({ workspace_id: activeWorkspace.id, name: dsName.trim() }),
    });
    setDsName("");
    setSelectedDs(ds.id);
    await load();
  };

  const handleRunEval = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedDs || !runName.trim()) return;
    setRunning(true);
    try {
      await apiFetch("/evaluations/runs", {
        method: "POST",
        body: JSON.stringify({
          dataset_id: selectedDs,
          name: runName.trim(),
          retrieval_mode: mode,
          top_k: 5,
        }),
      });
      setRunName("");
      await load();
    } finally {
      setRunning(false);
    }
  };

  return (
    <AppShell
      title="AI Evaluation Laboratory"
      subtitle="Deterministic IR metrics (P@K, R@K, MRR, NDCG) and heuristic groundedness tracking"
    >
      <div className="grid gap-4 lg:grid-cols-2">
        <form onSubmit={handleCreateDataset} className="surface-card flex items-end gap-3 rounded-xl p-4">
          <div className="flex-1">
            <label className="mb-1 block text-xs text-zinc-400">New evaluation dataset</label>
            <input value={dsName} onChange={(e) => setDsName(e.target.value)} placeholder="e.g. RAG Retrieval v1" className="input-field" required />
          </div>
          <button type="submit" className="btn-secondary h-10">
            <Plus className="h-3.5 w-3.5" />
            Create
          </button>
        </form>

        <form onSubmit={handleRunEval} className="surface-card flex flex-wrap items-end gap-2.5 rounded-xl p-4">
          <select value={selectedDs} onChange={(e) => setSelectedDs(e.target.value)} className="rounded-lg border border-white/10 bg-[#0d0d14] px-3 py-2.5 text-xs text-zinc-200">
            <option value="">Select dataset…</option>
            {datasets.map((d) => (
              <option key={d.id} value={d.id}>{d.name} ({d.question_count} Qs)</option>
            ))}
          </select>
          <select value={mode} onChange={(e) => setMode(e.target.value)} className="rounded-lg border border-white/10 bg-[#0d0d14] px-3 py-2.5 text-xs text-zinc-200">
            <option value="hybrid">Hybrid</option>
            <option value="semantic">Semantic</option>
            <option value="keyword">Keyword</option>
          </select>
          <input value={runName} onChange={(e) => setRunName(e.target.value)} placeholder="Experiment name" className="input-field flex-1 min-w-[140px]" required />
          <button type="submit" disabled={running || !selectedDs} className="btn-primary h-10">
            <Play className="h-3.5 w-3.5" />
            {running ? "Running…" : "Run"}
          </button>
        </form>
      </div>

      <div className="surface-card mt-6 overflow-x-auto rounded-xl">
        <div className="flex items-center gap-2 border-b border-white/[0.06] px-5 py-3.5">
          <FlaskConical className="h-4 w-4 text-indigo-400" />
          <h2 className="text-sm font-semibold text-white">Experiment Comparison</h2>
        </div>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-white/[0.06] bg-white/[0.02] text-[10px] uppercase tracking-wider text-zinc-500">
            <tr>
              <th className="px-4 py-3">Experiment</th>
              <th className="px-4 py-3">Mode</th>
              <th className="px-4 py-3">P@K</th>
              <th className="px-4 py-3">R@K</th>
              <th className="px-4 py-3">MRR</th>
              <th className="px-4 py-3">NDCG</th>
              <th className="px-4 py-3">Hit Rate</th>
              <th className="px-4 py-3">Faithfulness</th>
              <th className="px-4 py-3">Cite Prec.</th>
              <th className="px-4 py-3">Latency</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-white/[0.05]">
            {runs.length === 0 ? (
              <tr>
                <td colSpan={10} className="px-4 py-10 text-center text-zinc-500">
                  No evaluation runs yet. Create a dataset, add QA pairs via the API, and trigger a run.
                </td>
              </tr>
            ) : (
              runs.map((r) => (
                <tr key={r.id} className="hover:bg-white/[0.02]">
                  <td className="px-4 py-3 font-medium text-zinc-100">{r.name}</td>
                  <td className="px-4 py-3 capitalize text-indigo-300">{r.retrieval_mode}</td>
                  <td className="px-4 py-3">{formatPercent(r.precision_at_k)}</td>
                  <td className="px-4 py-3">{formatPercent(r.recall_at_k)}</td>
                  <td className="px-4 py-3">{formatPercent(r.mrr)}</td>
                  <td className="px-4 py-3">{formatPercent(r.ndcg)}</td>
                  <td className="px-4 py-3 text-emerald-400">{formatPercent(r.hit_rate)}</td>
                  <td className="px-4 py-3">{formatPercent(r.faithfulness)}</td>
                  <td className="px-4 py-3">{formatPercent(r.citation_precision)}</td>
                  <td className="px-4 py-3 text-zinc-400">{r.avg_latency_ms} ms</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </AppShell>
  );
}
