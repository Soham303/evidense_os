import './globals.css'
import type { Metadata } from 'next'

export const metadata: Metadata = {
  title: 'EvidenceOS — Turn documents into connected knowledge',
  description: 'AI-powered research and knowledge intelligence platform',
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en" className="dark">
      <body className="bg-slate-950 text-slate-100 antialiased selection:bg-indigo-500 selection:text-white">
        {children}
      </body>
    </html>
  )
}
