"use client";

import React, { useEffect, useState } from "react";
import { Activity } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { formatDate } from "@/lib/utils";

export default function ActivityPage() {
  const { activeWorkspace } = useAuth();
  const [logs, setLogs] = useState<any[]>([]);

  useEffect(() => {
    if (!activeWorkspace) return;
    apiFetch<any[]>(`/workspaces/${activeWorkspace.id}/activity?limit=100`).then(setLogs);
  }, [activeWorkspace]);

  return (
    <AppShell title="Activity Log" subtitle="Immutable workspace audit trail">
      <div className="surface-card divide-y divide-white/[0.05] rounded-xl">
        {logs.length === 0 ? (
          <div className="p-12 text-center text-xs text-zinc-500">No recorded activity yet.</div>
        ) : (
          logs.map((log) => (
            <div key={log.id} className="flex items-center justify-between px-5 py-3.5 text-xs">
              <div className="flex items-center gap-3">
                <Activity className="h-3.5 w-3.5 text-indigo-400" />
                <div>
                  <span className="font-medium text-zinc-100">{log.action}</span>
                  <span className="ml-2 text-zinc-500">{log.resource_type}</span>
                </div>
              </div>
              <span className="text-zinc-500">{formatDate(log.created_at)}</span>
            </div>
          ))
        )}
      </div>
    </AppShell>
  );
}
