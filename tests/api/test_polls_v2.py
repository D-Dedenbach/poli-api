import os

import duckdb
import pytest
from fastapi.testclient import TestClient


os.environ.setdefault("POLI_DB_PATH", os.environ.get("POLI_DB_PATH", ""))

from backend.run_api import app


client = TestClient(app)


def polls_by_id():
    return {poll["poll_id"]: poll for poll in client.get("/v2/polls/latest").json()}


def test_returns_lists():
    split = polls_by_id()[2]
    slices = [(s["party_abbr"], s["vote_type"], s["votes"], s["fill"]) for s in split["for_against_votes"]]
    assert slices == [("B", "For", 4, "#112233"), ("A", "For", 2, None), ("B", "Imod", 5, "#112233")]
    assert split["absent_votes"] == [{"party_abbr": "A", "vote_type": "Fravær", "votes": 3, "fill": None}]


def test_null_lists_are_empty():
    empty = polls_by_id()[3]
    assert empty["for_against_votes"] == []
    assert empty["absent_votes"] == []
    assert empty["for_against_proportionality"] is None


@pytest.mark.parametrize("stored", [
    "not json",
    '{"party_abbr": "A"}',
    '[{"party_abbr": "A", "vote_type": "Blank", "votes": 1, "fill": null}]',
])
def test_bad_vote_data_is_an_error(monkeypatch, stored):
    import backend.run_api as module

    database = duckdb.connect()
    database.execute("CREATE SCHEMA dev")
    database.execute(
        """
        CREATE TABLE dev.app_poll_outcome AS SELECT
            1 AS poll_id, 'type' AS poll_type, now() AS meeting_date, 'Vedtaget' AS adopted,
            'title' AS case_title_short, 'category' AS case_category,
            ?::VARCHAR AS for_against_votes, NULL::VARCHAR AS absent_votes,
            1.0 AS for_against_proportionality, 1 AS total_for_votes, 0 AS total_against_votes,
            0 AS total_absent_votes, 0 AS total_abstain_votes
        """,
        [stored],
    )
    monkeypatch.setattr(module, "conn", database)

    response = client.get("/v2/polls/latest")

    assert response.status_code == 500
    assert response.json() == {"detail": "Afstemningerne kan ikke hentes lige nu."}


def test_order_and_limits():
    ids = [poll["poll_id"] for poll in client.get("/v2/polls/latest").json()]
    assert ids == [3, 2, 1]
    assert [p["poll_id"] for p in client.get("/v2/polls/latest?skip=1&limit=1").json()] == [2]
    assert client.get("/v2/polls/latest?skip=-1").status_code == 422
    assert client.get("/v2/polls/latest?limit=0").status_code == 422
    assert client.get("/v2/polls/latest?limit=101").status_code == 422


def test_v1_endpoint_removed():
    assert client.get("/polls/latest").status_code == 404


def test_error_is_generic(monkeypatch):
    import backend.run_api as module

    monkeypatch.setattr(module, "query_v2_polls", lambda *_args: (_ for _ in ()).throw(RuntimeError("secret")))
    response = client.get("/v2/polls/latest")
    assert response.status_code == 500
    assert "secret" not in response.text
