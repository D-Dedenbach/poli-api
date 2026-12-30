from fastapi import FastAPI, Query, HTTPException
from pydantic import BaseModel
from typing import List, Literal
from datetime import datetime
import duckdb
import json
import logging

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

def get_db_path() -> str:
    value = os.environ.get("POLI_DB_PATH")
    if not value:
        raise RuntimeError("POLI_DB_PATH is required")
    path = os.path.abspath(value)
    if not os.path.isfile(path):
        raise RuntimeError(f"POLI_DB_PATH does not exist: {path}")
    return path


app = FastAPI()

db_path = get_db_path()
conn = duckdb.connect(database=db_path, read_only=True)


class VoteSlice(BaseModel):
    party_abbr: str
    vote_type: Literal["For", "Imod", "Fravær"]
    votes: int
    fill: str | None


class PollOutcome(BaseModel):
    poll_id: int
    poll_type: str
    meeting_date: datetime
    adopted: str
    case_title_short: str
    case_category: str
    for_against_proportionality: float | None
    total_for_votes: int
    total_against_votes: int
    total_absent_votes: int
    total_abstain_votes: int
    for_against_votes: List[VoteSlice]
    absent_votes: List[VoteSlice]


def parse_vote_slices(value: str | None) -> list[dict]:
    if value is None:
        return []
    slices = json.loads(value)
    if not isinstance(slices, list):
        raise ValueError("Vote breakdown is not a list")
    return slices


def query_v2_polls(
    skip: int,
    limit: int,
    before_date: datetime | None = None,
    before_id: int | None = None,
    q: str | None = None,
    outcome: Literal["Vedtaget", "Forkastet"] | None = None,
) -> list[dict]:
    query = """
        SELECT poll_id, poll_type, meeting_date, adopted, case_title_short, case_category,
               for_against_votes, absent_votes, for_against_proportionality,
               total_for_votes, total_against_votes, total_absent_votes, total_abstain_votes
        FROM dev.app_poll_outcome
    """
    parameters: list = []
    conditions: list[str] = []
    if before_date is not None and before_id is not None:
        conditions.append("(meeting_date < ? OR (meeting_date = ? AND poll_id < ?))")
        parameters.extend([before_date, before_date, before_id])
    for word in (q or "").split():
        conditions.append(
            "(contains(lower(case_title_short), lower(?)) "
            "OR contains(lower(case_title), lower(?)))"
        )
        parameters.extend([word, word])
    if outcome is not None:
        conditions.append("adopted = ?")
        parameters.append(outcome)
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += """
        ORDER BY meeting_date DESC, poll_id DESC
        LIMIT ? OFFSET ?
    """
    parameters.extend([limit, skip])
    cursor = conn.cursor()
    result = cursor.execute(query, parameters).fetchall()
    columns = [description[0] for description in cursor.description]
    polls = [dict(zip(columns, row)) for row in result]

    for poll in polls:
        poll["for_against_votes"] = parse_vote_slices(poll["for_against_votes"])
        poll["absent_votes"] = parse_vote_slices(poll["absent_votes"])
    return polls


@app.get(
    "/v2/polls/latest",
    response_model=List[PollOutcome],
    summary="Latest poll outcomes",
    description="Returns the 20 latest poll outcomes by default.",
)
def get_latest_polls_v2(
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(20, ge=1, le=100, description="Number of records to return"),
    before_date: datetime | None = Query(
        None, description="Meeting date of the last poll already shown; requires before_id"
    ),
    before_id: int | None = Query(
        None, description="ID of the last poll already shown; requires before_date"
    ),
    q: str | None = Query(
        None,
        max_length=200,
        description="Every space-separated word must occur in either case title",
    ),
    outcome: Literal["Vedtaget", "Forkastet"] | None = Query(
        None, description="Optional adopted outcome filter"
    ),
):
    if (before_date is None) != (before_id is None):
        raise HTTPException(
            status_code=422,
            detail="before_date and before_id must be supplied together",
        )
    if before_date is not None and (
        before_date.tzinfo is None or before_date.utcoffset() is None
    ):
        raise HTTPException(
            status_code=422,
            detail="before_date must include a timezone offset",
        )
    try:
        return [
            PollOutcome.model_validate(poll)
            for poll in query_v2_polls(
                skip, limit, before_date, before_id, q, outcome
            )
        ]
    except Exception as error:
        logging.exception("Unable to query latest poll outcomes")
        raise HTTPException(status_code=500, detail="Afstemningerne kan ikke hentes lige nu.")

@app.get("/votes/{actor_id}")
def get_votes(actor_id: int):
    """
    Endpoint to retrieve all votes for a given actor_id as defined on oda.ft.dk. 
    Returns a JSON object containing the actor_id and a list of votes.
    Each vote includes: vote_id, poll_id, actor_id, actor_name, actor_type_id, and updated_at.

    Currently no pagination is required, the results are ordered by updated at in inverse chronological order.
    """
    query = f"""
    SELECT 
        vote_id
        , poll_id
        , actor_id
        , actor_name
        , actor_type_id
        , updated_at
    FROM raw_app.app_votes
    WHERE actor_id = {actor_id}
    ORDER BY updated_at DESC
    """
    result = conn.execute(query).fetchall()

    if not result:
        return {"actor_id": actor_id, "votes": []}
    
    columns = [desc[0] for desc in conn.description]
    votes = [dict(zip(columns, row)) for row in result]

    return {"actor_id": actor_id, "votes": votes}



