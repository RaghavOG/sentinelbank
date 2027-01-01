// The browser only ever talks to this origin. Hosted, this is also the only way to reach the API,
// which has no public route of its own.
const base = () => process.env.BACKEND_INTERNAL_URL ?? process.env.API_URL ?? "http://127.0.0.1:8100";

// Proves to the API that a request came through this app, not from something else that can reach it.
async function serviceToken(secret: string) {
  const key = await crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );
  const signature = await crypto.subtle.sign("HMAC", key, new TextEncoder().encode("sentinel-web"));
  return Array.from(new Uint8Array(signature), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

async function forward(request: Request, { params }: { params: Promise<{ path: string[] }> }) {
  const { path } = await params;
  if (path.some((part) => part === "." || part === ".." || part.includes("/") || part.includes("\\")))
    return new Response("Bad path", { status: 400 });
  const url = new URL(path.map(encodeURIComponent).join("/"), base().replace(/\/?$/, "/"));
  url.search = new URL(request.url).search;
  const headers = new Headers();
  for (const name of ["cookie", "content-type"]) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  // Set by us, so a caller cannot choose the address its login attempts are counted against.
  headers.set("x-client-ip", request.headers.get("x-real-ip") ?? "local");
  if (process.env.SESSION_SECRET) headers.set("x-service-token", await serviceToken(process.env.SESSION_SECRET));
  const body = ["GET", "HEAD"].includes(request.method) ? undefined : await request.text();
  if (body && body.length > 20_000) return new Response("Too large", { status: 413 });
  // The browser's abort is passed on, so a stopped reply stops costing money.
  const answer = await fetch(url, { method: request.method, headers, body, cache: "no-store", signal: request.signal });
  // no-transform keeps the framework from compressing, which would hold a stream back until it ended.
  const out = new Headers({ "cache-control": "no-store, no-transform", "x-accel-buffering": "no" });
  for (const name of ["content-type", "content-disposition", "set-cookie"]) {
    const value = answer.headers.get(name);
    if (value) out.set(name, value);
  }
  return new Response(answer.body, { status: answer.status, headers: out });
}

export const GET = forward;
export const POST = forward;
export const DELETE = forward;
