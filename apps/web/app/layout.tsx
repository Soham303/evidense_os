import "./globals.css";
import type { Metadata } from "next";
import { AuthProvider } from "@/lib/auth-context";

export const metadata: Metadata = {
  title: "EvidenceOS — Turn documents into connected knowledge",
  description:
    "AI-powered research and knowledge intelligence platform combining hybrid retrieval, source-grounded RAG, knowledge graphs, and evaluation analytics.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen bg-[#09090d] text-zinc-100 antialiased selection:bg-indigo-500/40 selection:text-white">
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  );
}
