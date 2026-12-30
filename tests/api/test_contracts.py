import tomllib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
from backend.run_api import query_v2_polls


def test_response_matches_polls_api_contract():
    contract = tomllib.loads((ROOT / "contracts" / "polls-api.toml").read_text(encoding="utf-8"))
    result = query_v2_polls(skip=0, limit=20)
    assert result
    for poll in result:
        assert set(contract["fields"]) == set(poll)
        for vote_slice in poll["for_against_votes"] + poll["absent_votes"]:
            assert set(contract["slice_fields"]) == set(vote_slice)
    assert any(poll["for_against_votes"] for poll in result)
