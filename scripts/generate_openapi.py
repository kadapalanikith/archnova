"""Export the API's OpenAPI document for ``packages/shared-types``.

Usage (from the repo root, with the backend virtualenv active):
    python scripts/generate_openapi.py          # write the file
    python scripts/generate_openapi.py --check  # fail if it is stale

TypeScript types are generated from it afterwards by
``pnpm --filter @archnova/shared-types generate:types``; ``pnpm api:generate``
runs both steps.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402

OUTPUT = ROOT / "packages" / "shared-types" / "openapi" / "openapi.json"


def render() -> str:
    app = create_app(Settings(env="test", database_url=None))
    return json.dumps(app.openapi(), indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="fail if the file is out of date")
    args = parser.parse_args()
    content = render()
    if args.check:
        current = OUTPUT.read_text(encoding="utf-8") if OUTPUT.exists() else ""
        if current != content:
            print(f"{OUTPUT.relative_to(ROOT)} is stale; run `pnpm api:generate`.")
            return 1
        print("openapi.json is up to date.")
        return 0
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(content, encoding="utf-8", newline="\n")
    print(f"wrote {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
