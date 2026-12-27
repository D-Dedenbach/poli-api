import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_fails_when_unset_or_missing(tmp_path):
    env = os.environ.copy()
    env.pop("POLI_DB_PATH", None)
    result = subprocess.run(
        ["uv", "run", "python", "-c", "import backend.run_api"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    env["POLI_DB_PATH"] = str(tmp_path / "missing.duckdb")
    result = subprocess.run(
        ["uv", "run", "python", "-c", "import backend.run_api"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
