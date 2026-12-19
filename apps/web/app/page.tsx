import Link from "next/link";
import {
  ArrowRight,
  BarChart3,
  BookOpen,
  FileSearch,
  FlaskConical,
  MessageSquareQuote,
  Network,
  ShieldCheck,
} from "lucide-react";

const CAPABILITIES = [
  {
    icon: FileSearch,
    title: "Hybrid Retrieval Engine",
    description:
      "Combines BM25 keyword precision with dense vector search via Reciprocal Rank Fusion and configurable reranking.",
  },
  {
    icon: MessageSquareQuote,
    title: "Source-Grounded Assistant",
    description:
      "Answers every research question strictly from indexed evidence with verifiable page references and excerpts.",
  },
  {
    icon: Network,
    title: "Connected Knowledge Graph",
    description:
      "Automatically extracts people, organizations, concepts, and technologies with NetworkX prominence scoring.",
  },
  {
    icon: FlaskConical,
    title: "AI Evaluation Laboratory",
    description:
      "Measure Precision@K, Recall@K, MRR, NDCG, faithfulness, and citation precision across retrieval experiments.",
  },
  {
    icon: BarChart3,
    title: "Real-Time Analytics",
    description:
      "Database-backed metrics across processed documents, chunks, latency, search activity, and topic trends.",
  },
  {
    icon: ShieldCheck,
    title: "Multi-Tenant Isolation",
    description:
      "Workspace RBAC (Owner, Admin, Editor, Viewer), JWT rotation, API keys, and audit logs enforced server-side.",
  },
];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-[#09090d] text-zinc-100">
      {/* Header */}
      <header className="sticky top-0 z-30 border-b border-white/[0.06] bg-[#09090d]/85 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-6">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-indigo-500 to-violet-600">
              <BookOpen className="h-4 w-4 text-white" />
            </div>
            <span className="text-sm font-semibold tracking-tight text-white">EvidenceOS</span>
          </Link>
          <div className="flex items-center gap-3">
            <Link
              href="/login"
              className="rounded-lg px-3.5 py-2 text-sm font-medium text-zinc-300 hover:text-white transition"
            >
              Sign in
            </Link>
            <Link href="/register" className="btn-primary">
              Get started
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="mx-auto max-w-5xl px-6 pb-20 pt-24 text-center">
        <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-indigo-500/25 bg-indigo-500/10 px-3.5 py-1 text-xs font-medium text-indigo-300">
          Open-source research intelligence platform
        </div>
        <h1 className="mx-auto max-w-3xl text-4xl font-semibold tracking-tight text-white sm:text-5xl lg:text-6xl">
          Turn documents into{" "}
          <span className="bg-gradient-to-r from-indigo-400 via-violet-400 to-indigo-300 bg-clip-text text-transparent">
            connected knowledge.
          </span>
        </h1>
        <p className="mx-auto mt-6 max-w-2xl text-base leading-relaxed text-zinc-400">
          Ingest PDFs, DOCX, Markdown, and HTML. Build hybrid semantic indexes, map entity
          relationships, interrogate your corpus with citation-verified RAG, and benchmark retrieval
          quality in one disciplined workspace.
        </p>
        <div className="mt-10 flex flex-wrap items-center justify-center gap-4">
          <Link href="/register" className="btn-primary px-6 py-2.5 text-sm">
            Create research workspace
            <ArrowRight className="h-4 w-4" />
          </Link>
          <Link href="/login" className="btn-secondary px-6 py-2.5 text-sm">
            Open existing workspace
          </Link>
        </div>

        {/* Architecture preview strip */}
        <div className="surface-card mx-auto mt-16 grid max-w-4xl grid-cols-2 divide-x divide-white/[0.06] rounded-xl sm:grid-cols-4">
          {[
            { label: "Ingestion", value: "5 Formats · 4 Chunkers" },
            { label: "Retrieval", value: "BM25 + Vector + RRF" },
            { label: "Grounding", value: "Page-Level Citations" },
            { label: "Evaluation", value: "P@K · MRR · NDCG" },
          ].map((stat) => (
            <div key={stat.label} className="px-4 py-5 text-center">
              <div className="text-[11px] font-medium uppercase tracking-wider text-zinc-500">
                {stat.label}
              </div>
              <div className="mt-1 text-xs font-medium text-zinc-200">{stat.value}</div>
            </div>
          ))}
        </div>
      </section>

      {/* Capabilities Grid */}
      <section className="mx-auto max-w-6xl px-6 pb-24">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {CAPABILITIES.map((cap) => {
            const Icon = cap.icon;
            return (
              <div
                key={cap.title}
                className="surface-card rounded-xl p-6 transition hover:border-indigo-500/30"
              >
                <div className="mb-4 flex h-9 w-9 items-center justify-center rounded-lg border border-indigo-500/20 bg-indigo-500/10 text-indigo-400">
                  <Icon className="h-4 w-4" />
                </div>
                <h3 className="text-sm font-semibold text-white">{cap.title}</h3>
                <p className="mt-2 text-xs leading-relaxed text-zinc-400">{cap.description}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-white/[0.06] py-8">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 text-xs text-zinc-500">
          <span>EvidenceOS — Open-source under MIT License</span>
          <span>Local-first · Zero mandatory paid API keys</span>
        </div>
      </footer>
    </div>
  );
}
