import sys
import os
import duckdb
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

FIXTURE_DB = ROOT / ".test-data" / "data.duckdb"
FIXTURE_DB.parent.mkdir(parents=True, exist_ok=True)
conn = duckdb.connect(str(FIXTURE_DB))
conn.execute("create schema if not exists dev")
conn.execute("drop table if exists dev.app_poll_outcome")
conn.execute(
    """
    create table dev.app_poll_outcome (
        poll_id BIGINT,
        poll_type VARCHAR,
        meeting_date TIMESTAMPTZ,
        adopted VARCHAR,
        case_step_title VARCHAR,
        case_step_type VARCHAR,
        case_title_short VARCHAR,
        case_category VARCHAR,
        case_reasoning VARCHAR,
        case_status VARCHAR,
        for_against_votes VARCHAR,
        absent_votes VARCHAR,
        for_against_proportionality DOUBLE,
        total_for_votes BIGINT,
        total_against_votes BIGINT,
        total_absent_votes BIGINT,
        total_abstain_votes BIGINT,
        total_for_against_array VARCHAR
    )
    """
)
conn.execute(
    """
    insert into dev.app_poll_outcome values
    (1, 'Endelig vedtagelse', TIMESTAMPTZ '2026-01-01 12:00:00+01', 'Vedtaget',
     '3. behandling', '3. behandling', 'Test case', 'Forslag', null, 'Stadfæstet',
     '[]', '[]', 1.0, 10, 2, 3, 0, '[]')
    """
)
conn.close()
os.environ["POLI_DB_PATH"] = str(FIXTURE_DB)
