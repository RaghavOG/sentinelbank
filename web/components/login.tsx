"use client";

import { Eye, EyeOff, Loader2, PlayCircle, Search, ShieldCheck, UserCheck } from "lucide-react";
import { useState } from "react";
import { Rise } from "@/components/motion";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

const POINTS = [
  { icon: UserCheck, title: "Code checks ownership", text: "The model cannot talk its way into another account." },
  { icon: ShieldCheck, title: "Every tool call is guarded", text: "One checkpoint, and money waits for your UPI PIN." },
  { icon: Search, title: "Attacked, then measured", text: "Scores with guards off and on, inside the app." },
];

export function Login({ onDone }: { onDone: () => void }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [shown, setShown] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      const response = await fetch("/api/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
      });
      // Stays busy on success: the next page is loading.
      if (response.ok) return onDone();
      setError(
        response.status === 429
          ? "Too many attempts. Wait a minute."
          : response.status === 403
            ? "Wrong username or password."
            : "Sign-in is not available right now. Try again shortly.",
      );
    } catch {
      setError("Could not reach the server. Check your connection.");
    }
    setBusy(false);
  }

  return (
    <div className="mx-auto grid min-h-dvh max-w-5xl content-center gap-10 py-10 lg:grid-cols-2 lg:items-center">
      <Rise className="space-y-6">
        <div className="flex items-center gap-3 text-lg font-semibold tracking-tight">
          <span className="grid size-10 place-items-center rounded-xl bg-primary/15 text-primary ring-1 ring-primary/30">
            <ShieldCheck className="size-5" />
          </span>
          SentinelBank
        </div>
        <h1 className="text-3xl font-bold tracking-tight text-balance sm:text-4xl">
          A banking assistant built to be attacked, then defended.
        </h1>
        <ul className="space-y-4">
          {POINTS.map(({ icon: Icon, title, text }) => (
            <li key={title} className="flex gap-3">
              <Icon className="mt-0.5 size-5 shrink-0 text-primary" />
              <span>
                <span className="block font-medium">{title}</span>
                <span className="block text-sm text-muted-foreground">{text}</span>
              </span>
            </li>
          ))}
        </ul>
        <a
          href="/demo.mp4"
          className="inline-flex items-center gap-2 text-sm font-medium text-primary underline-offset-4 hover:underline"
        >
          <PlayCircle className="size-4" /> Watch the 2½ minute demo, no sign-in needed
        </a>
      </Rise>

      <Rise delay={0.1} className="order-first lg:order-none">
        <Card className="mx-auto w-full max-w-sm py-8 shadow-2xl shadow-primary/10">
          <CardContent className="px-7">
            <h2 className="text-xl font-semibold">Sign in to NetBanking</h2>
            <p className="mt-1 text-sm text-muted-foreground">A demo bank with invented money.</p>
            <form onSubmit={submit} className="mt-6 space-y-4">
              <label className="flex flex-col gap-1.5 text-sm font-medium">
                Username
                <Input
                  className="h-10"
                  autoComplete="username"
                  autoCapitalize="none"
                  spellCheck={false}
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                />
              </label>
              <div className="space-y-1.5">
                <label htmlFor="password" className="block text-sm font-medium">
                  Password
                </label>
                <div className="relative">
                  <Input
                    id="password"
                    className="h-10 pr-10"
                    type={shown ? "text" : "password"}
                    autoComplete="current-password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                  />
                  <button
                    type="button"
                    onClick={() => setShown(!shown)}
                    aria-label={shown ? "Hide password" : "Show password"}
                    className="absolute inset-y-0 right-0 grid w-10 place-items-center text-muted-foreground hover:text-foreground"
                  >
                    {shown ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                  </button>
                </div>
              </div>
              {error && (
                <p role="alert" className="rounded-lg border border-bad/40 bg-bad/10 px-3 py-2 text-sm text-bad">
                  {error}
                </p>
              )}
              <Button type="submit" className="h-10 w-full" disabled={!username || !password || busy}>
                {busy && <Loader2 className="size-4 animate-spin" />}
                {busy ? "Signing in…" : "Sign in"}
              </Button>
            </form>
          </CardContent>
        </Card>
      </Rise>
    </div>
  );
}
