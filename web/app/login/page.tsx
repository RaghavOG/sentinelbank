"use client";

import { Login } from "@/components/login";

export default function LoginPage() {
  // A full load, so the middleware sees the new cookie.
  return <Login onDone={() => window.location.assign("/")} />;
}
