export default function Page() {
  return (
    <main className="min-h-screen bg-slate-950 text-slate-50 flex flex-col items-center justify-center p-8">
      <div className="max-w-2xl text-center space-y-6">
        <h1 className="text-4xl font-bold tracking-tight bg-gradient-to-r from-indigo-400 to-violet-400 bg-clip-text text-transparent">
          EvidenceOS
        </h1>
        <p className="text-lg text-slate-400">
          Turn documents into connected knowledge. AI-powered research and intelligence platform.
        </p>
        <div className="p-6 rounded-xl bg-slate-900 border border-slate-800 text-left space-y-3">
          <div className="flex items-center space-x-2 text-indigo-400 font-medium">
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse"></span>
            <span>System Status: Foundation Initialized</span>
          </div>
          <p className="text-sm text-slate-400">
            Monorepo foundation, FastAPI backend, Next.js frontend, and Docker Compose infrastructure are configured and ready for component implementation.
          </p>
        </div>
      </div>
    </main>
  )
}
