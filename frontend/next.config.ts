import type { NextConfig } from "next";

// The browser only ever talks to this Next.js origin. /api/* is proxied to Django, so the session
// cookie and CSRF cookie are same-origin (no CORS, no cross-site cookie settings).
const BACKEND_URL = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  // Cache Components is switched off: this app is an authenticated, client-fetched UI with nothing to cache.
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${BACKEND_URL}/api/:path*` }];
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
