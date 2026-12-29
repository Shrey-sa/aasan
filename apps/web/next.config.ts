import type { NextConfig } from "next";

const securityHeaders = [
  // Other sites cannot show Aasan inside a frame and trick people into clicking.
  {
    key: "Content-Security-Policy",
    value: "frame-ancestors 'none'; base-uri 'self'; object-src 'none'",
  },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
];

const config: NextConfig = {
  output: "standalone",
  // The repository's root, so that the shared packages are included in the build.
  outputFileTracingRoot: new URL("../..", import.meta.url).pathname,
  transpilePackages: ["@aasan/contracts"],
  poweredByHeader: false,
  headers: async () => [{ source: "/:path*", headers: securityHeaders }],
};

export default config;
