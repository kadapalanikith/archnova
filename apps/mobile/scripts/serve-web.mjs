// Serves the exported web build (dist/) as a single-page app, with the
// security headers a production host should also send. Used by the e2e tests
// and for previewing a build locally; it is not a production server.
//
// Usage: node scripts/serve-web.mjs [--port 8201] [--api http://127.0.0.1:8000/api/v1]
import { createReadStream, existsSync, statSync } from "node:fs";
import { createServer } from "node:http";
import { extname, join, normalize, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const args = process.argv.slice(2);
const arg = (name, fallback) => {
  const i = args.indexOf(`--${name}`);
  return i >= 0 && args[i + 1] ? args[i + 1] : fallback;
};
const port = Number(arg("port", process.env.PORT ?? "8201"));
const api = new URL(arg("api", process.env.EXPO_PUBLIC_ARCHNOVA_API_URL ?? "http://127.0.0.1:8000/api/v1"));
const root = resolve(fileURLToPath(new URL("../dist", import.meta.url)));

if (!existsSync(join(root, "index.html"))) {
  console.error("dist/index.html not found: run `pnpm export:web` first.");
  process.exit(1);
}

const TYPES = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".json": "application/json",
  ".css": "text/css",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".svg": "image/svg+xml",
  ".ico": "image/x-icon",
  ".ttf": "font/ttf",
  ".woff2": "font/woff2",
};

// Scripts only from this origin (the export has no inline scripts), so an
// injected <script> cannot run; network access only to the API.
const CSP = [
  "default-src 'self'",
  "script-src 'self'",
  "style-src 'self' 'unsafe-inline'", // react-native-web injects style rules
  "img-src 'self' data: blob:",
  "font-src 'self' data:",
  `connect-src 'self' ${api.origin}`,
  "frame-ancestors 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "object-src 'none'",
].join("; ");

const HEADERS = {
  "Content-Security-Policy": CSP,
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "strict-origin-when-cross-origin",
  "X-Frame-Options": "DENY",
  "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
  "Cross-Origin-Opener-Policy": "same-origin",
};

createServer((req, res) => {
  const url = new URL(req.url ?? "/", "http://localhost");
  let file = normalize(join(root, decodeURIComponent(url.pathname)));
  if (!file.startsWith(root)) {
    res.writeHead(400).end();
    return;
  }
  const isFile = existsSync(file) && statSync(file).isFile();
  if (!isFile) {
    // Unknown asset paths are 404s; everything else is a client-side route.
    if (url.pathname.startsWith("/_expo/") || url.pathname.startsWith("/assets/")) {
      res.writeHead(404, HEADERS).end("Not found");
      return;
    }
    file = join(root, "index.html");
  }
  const type = TYPES[extname(file)] ?? "application/octet-stream";
  const cache = file.includes(`${join("_expo", "static")}`) ? "public, max-age=31536000, immutable" : "no-cache";
  res.writeHead(200, { ...HEADERS, "Content-Type": type, "Cache-Control": cache });
  createReadStream(file).pipe(res);
}).listen(port, "127.0.0.1", () => {
  console.log(`ArchNova web build on http://127.0.0.1:${port} (API ${api.origin})`);
});
