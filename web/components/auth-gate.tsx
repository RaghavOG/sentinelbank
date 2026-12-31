"use client";

import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { Login } from "@/components/login";
import { Nav } from "@/components/nav";

// These pages hold only published results and notes, so they need no sign-in.
const PUBLIC = ["/evals", "/scores", "/security"];

export function AuthGate({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const [auth, setAuth] = useState<"checking" | "out" | "in">("checking");
  const check = () =>
    fetch("/api/accounts", { cache: "no-store" })
      .then((r) => setAuth(r.status === 401 ? "out" : "in"))
      .catch(() => setAuth("out"));
  useEffect(() => {
    void check();
  }, [path]);

  const open = PUBLIC.includes(path);
  if (!open && auth === "checking") return <p className="p-8 text-sm text-muted-foreground">Loading…</p>;
  if (!open && auth === "out") return <Login onDone={check} />;
  return (
    <div className="lg:flex">
      <Nav signedIn={auth === "in"} />
      <main className="mx-auto w-full max-w-6xl min-w-0 flex-1 px-4 py-6">{children}</main>
    </div>
  );
}
