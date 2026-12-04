// Checks that the generated JSON Schema accepts the fixtures and rejects
// obviously malformed documents. JSON Schema covers *shape* only; reference
// and orientation rules are enforced by the backend (the authority).
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFile, readdir } from "node:fs/promises";
import Ajv2020 from "ajv/dist/2020.js";

const read = async (rel) => JSON.parse(await readFile(new URL(rel, import.meta.url), "utf8"));
const schema = await read("../schema/design.schema.json");
const ajv = new Ajv2020({ allErrors: true, strict: false });
const validate = ajv.compile(schema);

const fixtureDir = new URL("../fixtures/", import.meta.url);
const fixtures = (await readdir(fixtureDir)).filter((f) => f.endsWith(".json"));

test("there is at least one fixture", () => {
  assert.ok(fixtures.length > 0);
});

for (const name of fixtures) {
  test(`fixture ${name} matches the JSON Schema`, async () => {
    const doc = await read(`../fixtures/${name}`);
    assert.ok(validate(doc), JSON.stringify(validate.errors, null, 2));
  });
}

test("unknown properties are rejected", async () => {
  const doc = await read(`../fixtures/${fixtures[0]}`);
  doc.building.floors[0].rooms[0].colour = "red";
  assert.equal(validate(doc), false);
});

test("wrong schema version is rejected", async () => {
  const doc = await read(`../fixtures/${fixtures[0]}`);
  doc.schemaVersion = "2.0.0";
  assert.equal(validate(doc), false);
});

test("polygons need at least three vertices", async () => {
  const doc = await read(`../fixtures/${fixtures[0]}`);
  doc.site.boundary = doc.site.boundary.slice(0, 2);
  assert.equal(validate(doc), false);
});
