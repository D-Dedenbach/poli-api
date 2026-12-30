import tomllib
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]
from backend.run_api import conn, query_v2_polls


def test_response_matches_polls_api_contract():
    contract = tomllib.loads((ROOT / "contracts" / "polls-api.toml").read_text(encoding="utf-8"))
    result = query_v2_polls(skip=0, limit=20)
    assert result
    for poll in result:
        assert set(contract["fields"]) == set(poll)
        for vote_slice in poll["for_against_votes"] + poll["absent_votes"]:
            assert set(contract["slice_fields"]) == set(vote_slice)
    assert any(poll["for_against_votes"] for poll in result)


def test_fixture_has_consumed_columns():
    contract = tomllib.loads(
        (ROOT / "contracts" / "consumed" / "marts.toml").read_text(encoding="utf-8")
    )
    assert contract["version"] == "1.1"
    assert contract["tables"]["app_poll_outcome"]["case_title"] == "VARCHAR"
    columns = {
        row[0]
        for row in conn.execute(
            "select column_name from information_schema.columns "
            "where table_schema = 'dev' and table_name = 'app_poll_outcome'"
        ).fetchall()
    }

    assert set(contract["tables"]["app_poll_outcome"]) <= columns
