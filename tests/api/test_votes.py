import duckdb
import pytest

from backend.run_api import get_votes


def test_known_broken_endpoint_unchanged():
    with pytest.raises(duckdb.CatalogException):
        get_votes(actor_id=1)
