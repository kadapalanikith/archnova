// Generates src/design.generated.ts from schema/design.schema.json.
// Usage: node scripts/generate-types.mjs [--check]
import { readFile, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { compile } from "json-schema-to-typescript";

const root = new URL("../", import.meta.url);
const schemaPath = fileURLToPath(new URL("schema/design.schema.json", root));
const outPath = fileURLToPath(new URL("src/design.generated.ts", root));

const schema = JSON.parse(await readFile(schemaPath, "utf8"));
const banner =
  "/* Generated from schema/design.schema.json by scripts/generate-types.mjs. Do not edit. */";
const ts = await compile(schema, "DesignDocument", {
  bannerComment: banner,
  additionalProperties: false,
  strictIndexSignatures: true,
  // Keep arrays as T[] rather than expanding min/max lengths into tuples.
  ignoreMinAndMaxItems: true,
  format: true,
});

if (process.argv.includes("--check")) {
  const current = await readFile(outPath, "utf8").catch(() => "");
  if (current !== ts) {
    console.error("src/design.generated.ts is stale; run `pnpm schema:generate`.");
    process.exit(1);
  }
  console.log("design.generated.ts is up to date.");
} else {
  await writeFile(outPath, ts);
  console.log("wrote src/design.generated.ts");
}
