// Generates src/api.generated.ts from openapi/openapi.json.
// Usage: node scripts/generate-types.mjs [--check]
import { readFile, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import openapiTS, { astToString } from "openapi-typescript";

const root = new URL("../", import.meta.url);
const specPath = fileURLToPath(new URL("openapi/openapi.json", root));
const outPath = fileURLToPath(new URL("src/api.generated.ts", root));

const spec = JSON.parse(await readFile(specPath, "utf8"));
const banner = "/* Generated from openapi/openapi.json by scripts/generate-types.mjs. Do not edit. */\n";
const ast = await openapiTS(spec, { alphabetize: true, exportType: true });
const ts = banner + astToString(ast);

if (process.argv.includes("--check")) {
  const current = await readFile(outPath, "utf8").catch(() => "");
  if (current !== ts) {
    console.error("src/api.generated.ts is stale; run `pnpm api:generate`.");
    process.exit(1);
  }
  console.log("api.generated.ts is up to date.");
} else {
  await writeFile(outPath, ts);
  console.log("wrote src/api.generated.ts");
}
