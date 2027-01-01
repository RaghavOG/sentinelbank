import { NextResponse, type NextRequest } from "next/server";

// Runs before every page and API call. Everything needs a sign-in except the sign-in itself.
// The API checks the same cookie again, so this is the first lock and not the only one.
// The demo video is meant to be shared, so it alone is public besides the sign-in.
const OPEN = ["/login", "/api/login", "/demo.mp4"];
const hosted = Boolean(process.env.VERCEL);
const allowedHosts = (process.env.ALLOWED_HOSTS ?? "localhost,127.0.0.1").split(",");

async function signedIn(token: string) {
  const secret = process.env.SESSION_SECRET;
  // Locally the API makes its own key, so only it can check the signature.
  if (!secret) return !hosted && token !== "";
  const [expires, nonce, signature, extra] = token.split(".");
  if (!signature || extra !== undefined || !(Number(expires) * 1000 > Date.now())) return false;
  if (!/^[0-9a-f]{64}$/.test(signature)) return false;
  const key = await crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["verify"],
  );
  const bytes = Uint8Array.from(signature.match(/../g)!, (pair) => parseInt(pair, 16));
  return crypto.subtle.verify("HMAC", key, bytes, new TextEncoder().encode(`${expires}.${nonce}`));
}

export async function proxy(request: NextRequest) {
  const host = request.headers.get("host") ?? "";
  // Hosted, the platform only routes its own domains here. Locally this stops DNS rebinding.
  if (!hosted && !allowedHosts.includes(host.split(":")[0])) return new NextResponse("Unknown host", { status: 400 });

  const path = request.nextUrl.pathname;
  const api = path.startsWith("/api/");
  const origin = request.headers.get("origin");
  if (!["GET", "HEAD"].includes(request.method) && origin && new URL(origin).host !== host)
    return NextResponse.json({ detail: "cross-site request refused" }, { status: 403 });

  if (OPEN.includes(path) || (await signedIn(request.cookies.get("sentinel_session")?.value ?? "")))
    return NextResponse.next();
  return api
    ? NextResponse.json({ detail: "sign in first" }, { status: 401 })
    : NextResponse.redirect(new URL("/login", request.url));
}

export const config = { matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"] };
