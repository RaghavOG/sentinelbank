import type { NextConfig } from "next";

const api = process.env.API_URL ?? "http://127.0.0.1:8100";

const config: NextConfig = {
  outputFileTracingRoot: process.cwd(),
  async headers() {
    const csp =
      "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; " +
      "img-src 'self' data:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'";
    return [
      {
        source: "/:path*",
        headers: [
          { key: "Content-Security-Policy", value: csp },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "no-referrer" },
        ],
      },
    ];
  },
  // The browser only ever talks to this origin; Next forwards to the FastAPI service.
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${api}/:path*` }];
  },
};

export default config;
