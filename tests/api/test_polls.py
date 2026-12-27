import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
os.environ["POLI_DB_PATH"] = str(Path(__file__).resolve().parents[4] / "data" / "verify" / "baseline" / "data.duckdb")

from backend.run_api import get_latest_polls


def test_order_and_pagination():
    result = get_latest_polls(skip=0, limit=20)
    assert isinstance(result, list)
    if len(result) >= 2:
        assert (result[0]["meeting_date"], result[0]["poll_id"]) >= (result[-1]["meeting_date"], result[-1]["poll_id"])


def test_empty_result(monkeypatch):
    class EmptyConnection:
        description = []
        def execute(self, *args):
            return self
        def fetchall(self):
            return []

    import backend.run_api as api
    monkeypatch.setattr(api, "conn", EmptyConnection())
    assert api.get_latest_polls(skip=0, limit=20) == []
