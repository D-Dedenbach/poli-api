import tomllib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
from backend.run_api import get_latest_polls


def test_response_matches_polls_api_contract():
    contract = tomllib.loads((ROOT / "contracts" / "polls-api.toml").read_text(encoding="utf-8"))
    result = get_latest_polls(skip=0, limit=20)
    if result:
        assert set(contract["fields"]).issubset(result[0])
