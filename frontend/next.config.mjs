const BACKEND = process.env.BACKEND_URL || "http://localhost:8000";
const isProd = process.env.NODE_ENV === "production";

// Browser security headers. The CSP keeps 'unsafe-inline' for scripts/styles because Next.js injects inline bootstrap
// scripts and MUI/Emotion injects inline styles; moving to per-request nonces would let that be removed.
// 'unsafe-eval' is needed only by the dev server (hot reload).
const csp = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${isProd ? "" : " 'unsafe-eval'"}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self' data:",
  `connect-src 'self'${isProd ? "" : " ws: wss:"}`,
  "frame-ancestors 'none'", // nobody may embed the app in a frame (clickjacking)
  "base-uri 'self'",
  "form-action 'self'",
  "object-src 'none'",
].join("; ");

const securityHeaders = [
  { key: "Content-Security-Policy", value: csp },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
  // HSTS only in production: on http://localhost it would be ignored, and it must only be sent over HTTPS.
  ...(isProd ? [{ key: "Strict-Transport-Security", value: "max-age=31536000; includeSubDomains" }] : []),
];

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  // Next's built-in proxy gives up after 30 s by default and answers 500. A chat turn waits on a language model
  // (slow on CPU), so allow longer than the gateway's AGENT_TIMEOUT.
  experimental: { proxyTimeout: 180_000 },
  // Lets a second dev server (e.g. end-to-end tests) run beside yours without fighting over the build folder.
  distDir: process.env.NEXT_DIST_DIR || ".next",
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
  // Browser calls /api/* on the Next origin; Next forwards to FastAPI. No CORS needed.
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${BACKEND}/:path*` }];
  },
};

export default nextConfig;
