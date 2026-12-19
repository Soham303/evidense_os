/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: ["class", "selector"],
  content: [
    "./app/**/*.{js,ts,jsx,tsx}",
    "./pages/**/*.{js,ts,jsx,tsx}",
    "./components/**/*.{js,ts,jsx,tsx}",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        charcoal: "#0a0a0d",
        "charcoal-light": "#141418",
        "charcoal-medium": "#1c1c20",
        violet: "#8b5cf6",
        indigo: "#6366f1",
        "violet-light": "#a78bfa",
        "indigo-light": "#818cf8",
        "slate-50": "#f8fafc",
        "slate-100": "#f1f5f9",
        "slate-200": "#e2e8f0",
        "slate-300": "#cbd5e1",
        "slate-400": "#94a3b8",
        "slate-500": "#64748b",
        "slate-600": "#475569",
        "slate-700": "#1e293b",
        "slate-800": "#0f172a",
        "slate-900": "#020617",
        "slate-950": "#000000",
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        display: ["JetBrains Mono", "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
}