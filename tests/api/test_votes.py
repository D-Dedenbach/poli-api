import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
os.environ["POLI_DB_PATH"] = str(ROOT / "data" / "verify" / "baseline" / "data.duckdb")

import duckdb
import pytest

from backend.run_api import get_votes


def test_known_broken_endpoint_unchanged():
    with pytest.raises(duckdb.CatalogException):
        get_votes(actor_id=1)
