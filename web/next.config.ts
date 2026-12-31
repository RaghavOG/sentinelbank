import type { NextConfig } from "next";

const api = process.env.API_URL ?? "http://127.0.0.1:8100";

const config: NextConfig = {
  outputFileTracingRoot: process.cwd(),
  // The browser only ever talks to this origin; Next forwards to the FastAPI service.
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${api}/:path*` }];
  },
};

export default config;
