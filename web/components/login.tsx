"use client";

import { Lock } from "lucide-react";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";

export function Login({ onDone }: { onDone: () => void }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const response = await fetch("/api/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    });
    if (response.ok) return onDone();
    setError(response.status === 429 ? "Too many attempts. Wait a minute." : "Wrong username or password.");
  }

  return (
    <Card className="mx-auto mt-16 max-w-sm">
      <CardContent>
        <h1 className="flex items-center gap-2 text-lg font-semibold">
          <Lock className="size-4 text-primary" /> SentinelBank NetBanking
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">A demo bank with invented money. Sign in to continue.</p>
        <form onSubmit={submit} className="mt-4 space-y-3">
          <Input
            aria-label="Username"
            placeholder="Username"
            autoComplete="username"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
          />
          <Input
            aria-label="Password"
            placeholder="Password"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          {error && (
            <p role="alert" className="text-sm text-bad">
              {error}
            </p>
          )}
          <Button type="submit" className="w-full" disabled={!username || !password}>
            Sign in
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}
