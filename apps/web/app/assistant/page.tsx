"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Download, MessageSquarePlus, Send, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { API_BASE, apiFetch, getToken, type ConversationItem, type MessageItem } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

export default function AssistantPage() {
  const { activeWorkspace } = useAuth();
  const [threads, setThreads] = useState<ConversationItem[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [messages, setMessages] = useState<MessageItem[]>([]);
  const [question, setQuestion] = useState("");
  const [sending, setSending] = useState(false);

  const loadThreads = useCallback(async () => {
    if (!activeWorkspace) return;
    const list = await apiFetch<ConversationItem[]>(`/conversations?workspace_id=${activeWorkspace.id}`);
    setThreads(list);
    if (!activeId && list.length > 0) setActiveId(list[0].id);
  }, [activeWorkspace, activeId]);

  useEffect(() => {
    loadThreads();
  }, [loadThreads]);

  useEffect(() => {
    if (!activeId) {
      setMessages([]);
      return;
    }
    apiFetch<ConversationItem>(`/conversations/${activeId}`).then((c) => {
      setMessages(c.messages || []);
    });
  }, [activeId]);

  const handleNewThread = async () => {
    if (!activeWorkspace) return;
    const c = await apiFetch<ConversationItem>("/conversations", {
      method: "POST",
      body: JSON.stringify({ workspace_id: activeWorkspace.id, scope: "workspace" }),
    });
    setActiveId(c.id);
    setMessages([]);
    await loadThreads();
  };

  const handleDeleteThread = async (id: string) => {
    await apiFetch(`/conversations/${id}`, { method: "DELETE" });
    if (activeId === id) {
      setActiveId(null);
      setMessages([]);
    }
    await loadThreads();
  };

  const handleAsk = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeWorkspace || !question.trim()) return;
    setSending(true);
    try {
      let threadId = activeId;
      if (!threadId) {
        const c = await apiFetch<ConversationItem>("/conversations", {
          method: "POST",
          body: JSON.stringify({ workspace_id: activeWorkspace.id, scope: "workspace" }),
        });
        threadId = c.id;
        setActiveId(c.id);
      }
      const res = await apiFetch<{ user_message: MessageItem; assistant_message: MessageItem }>(
        `/conversations/${threadId}/messages`,
        { method: "POST", body: JSON.stringify({ question: question.trim(), top_k: 6 }) }
      );
      setMessages((prev) => [...prev, res.user_message, res.assistant_message]);
      setQuestion("");
      await loadThreads();
    } finally {
      setSending(false);
    }
  };

  const handleExport = async () => {
    if (!activeId) return;
    const res = await fetch(`${API_BASE}/conversations/${activeId}/export`, {
      headers: { Authorization: `Bearer ${getToken()}` },
    });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `evidenceos-thread-${activeId.slice(0, 8)}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <AppShell
      title="Research Assistant"
      subtitle="Source-grounded RAG with verified citations and page references"
      actions={
        <div className="flex items-center gap-2">
          {activeId && (
            <button onClick={handleExport} className="btn-secondary">
              <Download className="h-3.5 w-3.5" />
              Export MD
            </button>
          )}
          <button onClick={handleNewThread} className="btn-primary">
            <MessageSquarePlus className="h-3.5 w-3.5" />
            New thread
          </button>
        </div>
      }
    >
      <div className="grid gap-5 lg:grid-cols-4" style={{ minHeight: "calc(100vh - 180px)" }}>
        {/* Thread list */}
        <aside className="surface-card flex flex-col rounded-xl p-3">
          <div className="mb-2 px-2 text-[11px] font-medium uppercase tracking-wider text-zinc-500">
            Conversations
          </div>
          <div className="flex-1 space-y-1 overflow-y-auto">
            {threads.length === 0 ? (
              <p className="px-2 py-4 text-xs text-zinc-500">No threads yet.</p>
            ) : (
              threads.map((t) => (
                <div
                  key={t.id}
                  onClick={() => setActiveId(t.id)}
                  className={`group flex cursor-pointer items-center justify-between rounded-lg px-2.5 py-2 text-xs transition ${
                    activeId === t.id
                      ? "bg-indigo-500/15 text-indigo-200"
                      : "text-zinc-400 hover:bg-white/[0.04] hover:text-zinc-100"
                  }`}
                >
                  <span className="truncate">{t.title}</span>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      handleDeleteThread(t.id);
                    }}
                    className="opacity-0 group-hover:opacity-100 text-zinc-500 hover:text-red-400"
                  >
                    <Trash2 className="h-3 w-3" />
                  </button>
                </div>
              ))
            )}
          </div>
        </aside>

        {/* Chat pane */}
        <div className="surface-card flex flex-col rounded-xl lg:col-span-3">
          <div className="flex-1 space-y-4 overflow-y-auto p-5">
            {messages.length === 0 ? (
              <div className="flex h-full flex-col items-center justify-center py-20 text-center">
                <p className="text-sm font-medium text-zinc-300">Ask a question about your research corpus</p>
                <p className="mt-1 max-w-md text-xs text-zinc-500">
                  Every answer retrieves ranked evidence via hybrid search and cites exact source chunks and pages. If evidence is missing, it explicitly says so.
                </p>
              </div>
            ) : (
              messages.map((m) => (
                <div
                  key={m.id}
                  className={`rounded-xl p-4 ${
                    m.role === "user"
                      ? "ml-12 bg-indigo-500/15 border border-indigo-500/20"
                      : "mr-6 bg-white/[0.03] border border-white/[0.06]"
                  }`}
                >
                  <div className="mb-1.5 flex items-center justify-between text-[11px] text-zinc-500">
                    <span className="font-medium text-zinc-300">
                      {m.role === "user" ? "You" : "EvidenceOS Assistant"}
                    </span>
                    <div className="flex items-center gap-2">
                      {m.role === "assistant" && m.insufficient_evidence && (
                        <span className="rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] text-amber-300">
                          Insufficient evidence
                        </span>
                      )}
                      {m.latency_ms ? <span>{m.latency_ms} ms</span> : null}
                    </div>
                  </div>
                  <div className="whitespace-pre-wrap text-xs leading-relaxed text-zinc-200">
                    {m.content}
                  </div>
                  {m.citations && m.citations.length > 0 && (
                    <div className="mt-3 grid gap-2 border-t border-white/[0.06] pt-3 sm:grid-cols-2">
                      {m.citations.slice(0, 4).map((c) => (
                        <div key={c.id} className="rounded-lg bg-[#0d0d14] p-2.5 text-[11px]">
                          <div className="flex items-center justify-between font-medium text-indigo-300">
                            <Link href={c.document_id ? `/documents/${c.document_id}` : "#"} className="truncate hover:underline">
                              [{c.citation_index}] {c.document_title}
                            </Link>
                            <span className="ml-2 shrink-0 text-[10px] text-zinc-500">
                              p. {c.page_numbers?.join(", ") || "—"}
                            </span>
                          </div>
                          <p className="mt-1 line-clamp-2 text-zinc-400">{c.excerpt}</p>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ))
            )}
          </div>

          <form onSubmit={handleAsk} className="flex gap-2 border-t border-white/[0.06] p-4">
            <input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask anything grounded in your uploaded documents…"
              className="input-field"
              disabled={sending}
            />
            <button type="submit" disabled={sending || !question.trim()} className="btn-primary shrink-0">
              <Send className="h-3.5 w-3.5" />
              {sending ? "Synthesizing…" : "Ask"}
            </button>
          </form>
        </div>
      </div>
    </AppShell>
  );
}
