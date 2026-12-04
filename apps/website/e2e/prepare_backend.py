"""Recreate and migrate the end-to-end test database, then exit.

Run from the backend directory with the backend's virtualenv Python (the
Playwright config does this before starting the API for the e2e run). Reuses
the backend test suite's helpers so both suites prepare databases the same way.
"""

import os
import sys

# The backend directory is the working directory; make its packages importable.
sys.path.insert(0, os.getcwd())

from alembic import command  # noqa: E402

from tests.conftest import alembic_config, recreate_database  # noqa: E402

url = os.environ["ARCHNOVA_DATABASE_URL"]
recreate_database(url)
command.upgrade(alembic_config(url), "head")
print("e2e database ready")
