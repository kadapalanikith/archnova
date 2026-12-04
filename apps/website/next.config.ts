import type { NextConfig } from "next";

const securityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
];

const config: NextConfig = {
  // The design-schema package ships TypeScript source.
  transpilePackages: ["@archnova/design-schema"],
  poweredByHeader: false,
  reactStrictMode: true,
  typedRoutes: true,
  // The dev server is reached at 127.0.0.1 as well as localhost (Windows
  // resolves localhost to IPv6 first). Dev-only; ignored by production builds.
  allowedDevOrigins: ["127.0.0.1"],
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
};

export default config;
