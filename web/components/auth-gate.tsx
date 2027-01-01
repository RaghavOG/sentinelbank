"use client";

import { usePathname } from "next/navigation";
import { useEffect } from "react";
import { Nav } from "@/components/nav";

// The middleware does the guarding. This only sends a page whose session has ended back to sign in.
export function AuthGate({ children }: { children: React.ReactNode }) {
  const path = usePathname();
  const signingIn = path === "/login";
  useEffect(() => {
    if (signingIn) return;
    fetch("/api/accounts", { cache: "no-store" })
      .then((r) => {
        if (r.status === 401) window.location.assign("/login");
      })
      .catch(() => {});
  }, [path, signingIn]);

  if (signingIn) return <main className="px-4">{children}</main>;
  return (
    <div className="lg:flex">
      <Nav />
      <main className="mx-auto w-full max-w-6xl min-w-0 flex-1 px-4 py-6">{children}</main>
    </div>
  );
}
