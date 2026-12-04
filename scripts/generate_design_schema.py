"""Export the canonical design schema (Pydantic) to JSON Schema.

Usage (from the repo root, with the backend virtualenv active):
    python scripts/generate_design_schema.py          # write the file
    python scripts/generate_design_schema.py --check  # fail if it is stale

The TypeScript types are generated from the JSON Schema afterwards by
``pnpm --filter @archnova/design-schema generate:types``; ``pnpm schema:generate``
runs both steps.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.schemas.design import DESIGN_SCHEMA_VERSION, DesignDocument  # noqa: E402

OUTPUT = ROOT / "packages" / "design-schema" / "schema" / "design.schema.json"


def _strip_property_titles(node: object) -> None:
    """Drop Pydantic's auto-generated per-property titles ("Widthmm", ...).

    They add no information and make generated TypeScript emit one alias per
    field. Model-level titles (the $defs names) are kept.
    """
    if isinstance(node, dict):
        properties = node.get("properties")
        if isinstance(properties, dict):
            for prop in properties.values():
                if isinstance(prop, dict):
                    prop.pop("title", None)
        for value in node.values():
            _strip_property_titles(value)
    elif isinstance(node, list):
        for item in node:
            _strip_property_titles(item)


def render() -> str:
    schema = DesignDocument.model_json_schema(by_alias=True, mode="validation")
    _strip_property_titles(schema)
    document = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": f"https://archnova.app/schemas/design/{DESIGN_SCHEMA_VERSION}.json",
        "x-generated": "Generated from backend/app/schemas/design/models.py. Do not edit.",
        **schema,
    }
    return json.dumps(document, indent=2, ensure_ascii=False) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="fail if the file is out of date")
    args = parser.parse_args()
    content = render()
    if args.check:
        current = OUTPUT.read_text(encoding="utf-8") if OUTPUT.exists() else ""
        if current != content:
            print(f"{OUTPUT.relative_to(ROOT)} is stale; run `pnpm schema:generate`.")
            return 1
        print("design.schema.json is up to date.")
        return 0
    OUTPUT.write_text(content, encoding="utf-8", newline="\n")
    print(f"wrote {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
