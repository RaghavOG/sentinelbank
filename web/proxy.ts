import { NextResponse, type NextRequest } from "next/server";

const allowed = (process.env.ALLOWED_HOSTS ?? "localhost,127.0.0.1").split(",");

// The rewrite to the API would otherwise hide a DNS-rebinding request's real Host header.
export function proxy(request: NextRequest) {
  const host = (request.headers.get("host") ?? "").split(":")[0];
  return allowed.includes(host) ? NextResponse.next() : new NextResponse("Unknown host", { status: 400 });
}
