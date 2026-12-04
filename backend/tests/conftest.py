import copy
import json
from pathlib import Path
from typing import Any

import pytest

FIXTURES = Path(__file__).resolve().parents[2] / "packages" / "design-schema" / "fixtures"


@pytest.fixture
def reference_design() -> dict[str, Any]:
    """A fresh, mutable copy of the reference two-storey design."""
    raw = json.loads((FIXTURES / "two-storey-rectangular.v1.json").read_text(encoding="utf-8"))
    return copy.deepcopy(raw)
