import os
import shutil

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


def test_before_continues_after_poll():
    response = client.get(
        "/v2/polls/latest?before_date=2026-02-01T12:00:00%2B01:00&before_id=3"
    )

    assert response.status_code == 200
    assert [poll["poll_id"] for poll in response.json()] == [2, 1]


def test_new_poll_does_not_repeat(monkeypatch, tmp_path):
    import backend.run_api as module

    first = client.get("/v2/polls/latest?limit=1").json()[0]
    copied = tmp_path / "data.duckdb"
    shutil.copyfile(os.environ["POLI_DB_PATH"], copied)
    database = duckdb.connect(str(copied))
    database.execute(
        """
        INSERT INTO dev.app_poll_outcome
        VALUES (
            99, 'Endelig vedtagelse', TIMESTAMPTZ '2026-03-01 12:00:00+01', 'Vedtaget',
            '3. behandling', '3. behandling', 'Full new title', 'New title',
            'Forslag', NULL, 'Stadfæstet', '[]', '[]', 1.0, 1, 0, 0, 0, '[]'
        )
        """
    )
    monkeypatch.setattr(module, "conn", database)
    response = client.get(
        "/v2/polls/latest",
        params={"before_date": first["meeting_date"], "before_id": first["poll_id"]},
    )
    assert 99 not in [poll["poll_id"] for poll in response.json()]
    assert [poll["poll_id"] for poll in response.json()] == [2, 1]


def test_before_needs_both():
    assert client.get(
        "/v2/polls/latest?before_date=2026-02-01T12:00:00%2B01:00"
    ).status_code == 422
    assert client.get("/v2/polls/latest?before_id=3").status_code == 422
    assert client.get(
        "/v2/polls/latest",
        params={"before_date": "2026-02-01T12:00:00", "before_id": 3},
    ).status_code == 422


def test_search_matches_either_title():
    full_title = client.get("/v2/polls/latest", params={"q": "miljøbeskyttelse"}).json()
    short_title = client.get("/v2/polls/latest", params={"q": "Split"}).json()

    assert [poll["poll_id"] for poll in full_title] == [1]
    assert [poll["poll_id"] for poll in short_title] == [2]


def test_search_needs_every_word_any_order():
    response = client.get("/v2/polls/latest", params={"q": "lagring test co2"})

    assert [poll["poll_id"] for poll in response.json()] == [1]


def test_search_ignores_case_danish():
    response = client.get("/v2/polls/latest", params={"q": "æBLE Ål"})

    assert [poll["poll_id"] for poll in response.json()] == [1]


@pytest.mark.parametrize("text", ["%", "_", "'", "<"])
def test_search_special_characters_literal(text):
    assert client.get("/v2/polls/latest", params={"q": text}).json() == []


def test_blank_search_ignored():
    assert client.get("/v2/polls/latest", params={"q": "   "}).json() == client.get(
        "/v2/polls/latest"
    ).json()


def test_search_too_long_422():
    assert client.get("/v2/polls/latest", params={"q": "x" * 201}).status_code == 422


def test_outcome_filter():
    response = client.get("/v2/polls/latest", params={"outcome": "Forkastet"})

    assert [poll["poll_id"] for poll in response.json()] == [2]


def test_outcome_combines_with_search_and_before():
    response = client.get(
        "/v2/polls/latest",
        params={
            "q": "case",
            "outcome": "Vedtaget",
            "before_date": "2026-02-01T12:00:00+01:00",
            "before_id": 3,
        },
    )

    assert [poll["poll_id"] for poll in response.json()] == [1]


def test_unknown_outcome_422():
    assert client.get(
        "/v2/polls/latest", params={"outcome": "Udsat"}
    ).status_code == 422


def test_v1_endpoint_removed():
    assert client.get("/polls/latest").status_code == 404


def test_error_is_generic(monkeypatch):
    import backend.run_api as module

    monkeypatch.setattr(module, "query_v2_polls", lambda *_args: (_ for _ in ()).throw(RuntimeError("secret")))
    response = client.get("/v2/polls/latest")
    assert response.status_code == 500
    assert "secret" not in response.text
