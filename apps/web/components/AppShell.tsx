"use client";

import React, { useEffect } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  BarChart3,
  Bell,
  BookOpen,
  FileText,
  FlaskConical,
  FolderKanban,
  LayoutDashboard,
  LogOut,
  MessageSquareText,
  Network,
  Search,
  Settings,
  ShieldCheck,
  Sparkles,
  User as UserIcon,
} from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import { cn } from "@/lib/utils";

const NAV_GROUPS = [
  {
    label: "Workspace",
    items: [
      { href: "/dashboard", label: "Overview", icon: LayoutDashboard },
      { href: "/documents", label: "Documents", icon: FileText },
      { href: "/collections", label: "Collections", icon: FolderKanban },
    ],
  },
  {
    label: "Intelligence",
    items: [
      { href: "/assistant", label: "Research Assistant", icon: MessageSquareText },
      { href: "/search", label: "Hybrid Search", icon: Search },
      { href: "/knowledge-graph", label: "Knowledge Graph", icon: Network },
    ],
  },
  {
    label: "Insights",
    items: [
      { href: "/analytics", label: "Analytics", icon: BarChart3 },
      { href: "/evaluations", label: "Evaluation Lab", icon: FlaskConical },
      { href: "/activity", label: "Activity Log", icon: Activity },
    ],
  },
  {
    label: "Account",
    items: [
      { href: "/notifications", label: "Notifications", icon: Bell },
      { href: "/settings", label: "Workspace Settings", icon: Settings },
      { href: "/profile", label: "Profile & API Keys", icon: UserIcon },
    ],
  },
];

export function AppShell({
  title,
  subtitle,
  actions,
  children,
}: {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, workspaces, activeWorkspace, loading, setActiveWorkspaceId, logout } = useAuth();

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [loading, user, router]);

  if (loading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#09090d]">
        <div className="flex items-center gap-3 text-sm text-zinc-400">
          <div className="h-4 w-4 animate-spin rounded-full border-2 border-indigo-500 border-t-transparent" />
          Loading workspace…
        </div>
      </div>
    );
  }

  return (
    <div className="flex min-h-screen bg-[#09090d] text-zinc-100">
      {/* Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-white/[0.07] bg-[#0c0c12] lg:flex">
        <div className="flex h-14 items-center gap-2.5 border-b border-white/[0.06] px-5">
          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-gradient-to-br from-indigo-500 to-violet-600 shadow-sm">
            <BookOpen className="h-4 w-4 text-white" />
          </div>
          <Link href="/dashboard" className="text-sm font-semibold tracking-tight text-white">
            EvidenceOS
          </Link>
          <span className="ml-auto rounded border border-indigo-500/25 bg-indigo-500/10 px-1.5 py-0.5 text-[10px] font-medium text-indigo-300">
            v0.1
          </span>
        </div>

        {/* Workspace Switcher */}
        <div className="px-3 pt-3">
          <label className="mb-1 block px-2 text-[10px] font-medium uppercase tracking-wider text-zinc-500">
            Active Workspace
          </label>
          <select
            value={activeWorkspace?.id || ""}
            onChange={(e) => setActiveWorkspaceId(e.target.value)}
            className="w-full rounded-lg border border-white/10 bg-[#13131c] px-2.5 py-1.5 text-xs font-medium text-zinc-200 focus:border-indigo-500/60 focus:outline-none"
          >
            {workspaces.map((ws) => (
              <option key={ws.id} value={ws.id}>
                {ws.name}
              </option>
            ))}
          </select>
        </div>

        {/* Nav */}
        <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
          {NAV_GROUPS.map((group) => (
            <div key={group.label}>
              <div className="mb-1.5 px-2 text-[10px] font-medium uppercase tracking-wider text-zinc-500">
                {group.label}
              </div>
              <div className="space-y-0.5">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      className={cn(
                        "flex items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-[13px] font-medium transition",
                        active
                          ? "bg-indigo-500/15 text-indigo-200 ring-1 ring-indigo-500/25"
                          : "text-zinc-400 hover:bg-white/[0.04] hover:text-zinc-100"
                      )}
                    >
                      <Icon className={cn("h-4 w-4", active ? "text-indigo-400" : "text-zinc-500")} />
                      {item.label}
                    </Link>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        {/* User Footer */}
        <div className="border-t border-white/[0.06] p-3">
          <div className="flex items-center gap-2.5 rounded-lg px-2 py-1.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-full bg-indigo-500/20 text-xs font-semibold text-indigo-300">
              {(user.full_name || user.email).slice(0, 2).toUpperCase()}
            </div>
            <div className="min-w-0 flex-1">
              <div className="truncate text-xs font-medium text-zinc-200">
                {user.full_name || "Researcher"}
              </div>
              <div className="truncate text-[11px] text-zinc-500">{user.email}</div>
            </div>
            <button
              onClick={async () => {
                await logout();
                router.push("/login");
              }}
              title="Sign out"
              className="rounded-md p-1.5 text-zinc-500 hover:bg-white/[0.06] hover:text-zinc-200 transition"
            >
              <LogOut className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-white/[0.06] bg-[#09090d]/90 px-6 backdrop-blur-md">
          <div className="min-w-0">
            <h1 className="truncate text-sm font-semibold tracking-tight text-white">{title}</h1>
            {subtitle && <p className="truncate text-xs text-zinc-500">{subtitle}</p>}
          </div>
          <div className="flex items-center gap-2.5">{actions}</div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 p-6">{children}</main>
      </div>
    </div>
  );
}
