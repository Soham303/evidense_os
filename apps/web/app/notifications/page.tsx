"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Bell, CheckCheck } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";
import { formatDate } from "@/lib/utils";

export default function NotificationsPage() {
  const [items, setItems] = useState<any[]>([]);

  const load = useCallback(async () => {
    const data = await apiFetch<any[]>("/notifications");
    setItems(data);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const markAll = async () => {
    await apiFetch("/notifications/read-all", { method: "POST" });
    await load();
  };

  return (
    <AppShell
      title="Notifications"
      subtitle="Ingestion status alerts and workspace collaboration updates"
      actions={
        <button onClick={markAll} className="btn-secondary">
          <CheckCheck className="h-3.5 w-3.5" />
          Mark all read
        </button>
      }
    >
      <div className="surface-card divide-y divide-white/[0.05] rounded-xl">
        {items.length === 0 ? (
          <div className="p-12 text-center text-xs text-zinc-500">All caught up — no notifications.</div>
        ) : (
          items.map((n) => (
            <div key={n.id} className={`flex items-start justify-between px-5 py-4 ${n.is_read ? "opacity-60" : ""}`}>
              <div className="flex items-start gap-3">
                <Bell className={`mt-0.5 h-4 w-4 ${n.is_read ? "text-zinc-500" : "text-indigo-400"}`} />
                <div>
                  <div className="text-sm font-medium text-zinc-100">{n.title}</div>
                  <div className="mt-0.5 text-xs text-zinc-400">{n.message}</div>
                  {n.action_url && (
                    <Link href={n.action_url} className="mt-1 inline-block text-xs text-indigo-400 hover:underline">
                      Open item →
                    </Link>
                  )}
                </div>
              </div>
              <span className="text-xs text-zinc-500">{formatDate(n.created_at)}</span>
            </div>
          ))
        )}
      </div>
    </AppShell>
  );
}
