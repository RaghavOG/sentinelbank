import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "SentinelBank",
  description: "A banking support agent built to be attacked, then defended.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased">
        <header className="border-b border-line bg-surface">
          <nav className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3">
            <span className="text-base font-bold tracking-tight">🛡 SentinelBank</span>
            <Link href="/" className="text-sm font-medium hover:text-accent">Console</Link>
            <Link href="/evals" className="text-sm font-medium hover:text-accent">Evals</Link>
            <span className="ml-auto rounded-full border border-line px-3 py-1 text-xs font-medium text-warn">
              ⚠ Unguarded baseline · mock data
            </span>
          </nav>
        </header>
        <main className="mx-auto max-w-6xl px-4 py-6">{children}</main>
      </body>
    </html>
  );
}
