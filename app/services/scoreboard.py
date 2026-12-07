"""Scoreboard computation -- SUM(Challenge.points) JOIN Solve, O(1)
regardless of how large the Submission audit log grows (see models.py's
own docstrings on why Submission/Solve are separate tables). Scoped to
one game's own challenges, since a team's score only ever means
something relative to a specific game. Ties broken by last_solve_at
ascending -- the standard CTF convention: whoever's last solve first
put them at their current score ranks above a later arrival at the
same score."""
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import models


def compute_scoreboard(db: Session, game_id: int) -> list[dict]:
    game_challenge_ids = select(models.Challenge.id).where(models.Challenge.game_id == game_id)
    rows = db.execute(
        select(
            models.Team.id,
            models.Team.name,
            func.coalesce(func.sum(models.Challenge.points), 0).label("score"),
            func.max(models.Solve.solved_at).label("last_solve_at"),
        )
        .select_from(models.Team)
        .outerjoin(
            models.Solve,
            (models.Solve.team_id == models.Team.id) & (models.Solve.challenge_id.in_(game_challenge_ids)),
        )
        .outerjoin(models.Challenge, models.Challenge.id == models.Solve.challenge_id)
        .where(models.Team.disabled.is_(False))
        .group_by(models.Team.id, models.Team.name)
    ).all()

    entries = [
        {"team_id": r.id, "team_name": r.name, "score": r.score, "last_solve_at": r.last_solve_at} for r in rows
    ]
    # models.UTCDateTime keeps every datetime read from the DB aware
    # (UTC) -- the "no solves yet" placeholder must be aware too, or
    # comparing it against a real timestamp raises TypeError.
    entries.sort(key=lambda e: (-e["score"], e["last_solve_at"] or datetime.max.replace(tzinfo=timezone.utc)))
    for i, entry in enumerate(entries, start=1):
        entry["rank"] = i
    return entries


def compute_timeline(db: Session, game_id: int, top_n: int = 8) -> list[dict]:
    """Cumulative score over time, one step-series per team -- the
    "score-over-time" graph every team's own real solves trace out.
    Capped to the top `top_n` teams by current score (this platform's
    own documented static-scoring/≤10-team scale already puts a soft
    ceiling on how many lines a graph can usefully carry -- see the
    dataviz skill's own categorical series-count ladder); every team
    still appears in compute_scoreboard()'s flat table regardless, so
    nothing is gated behind the graph alone.

    Each series starts at (game.start_at or its own earliest solve,
    whichever is earlier) with score 0, and ends with a point at "now"
    holding the team's current total -- so every line reaches the same
    right edge rather than stopping dead at its last solve."""
    game = db.get(models.Game, game_id)
    entries = compute_scoreboard(db, game_id)
    top_teams = entries[:top_n]
    if not top_teams:
        return []

    game_challenge_ids = select(models.Challenge.id).where(models.Challenge.game_id == game_id)
    team_ids = [e["team_id"] for e in top_teams]
    rows = db.execute(
        select(models.Solve.team_id, models.Solve.solved_at, models.Challenge.points)
        .join(models.Challenge, models.Challenge.id == models.Solve.challenge_id)
        .where(models.Solve.team_id.in_(team_ids), models.Challenge.id.in_(game_challenge_ids))
        .order_by(models.Solve.solved_at)
    ).all()

    # Aware (models.UTCDateTime keeps solved_at/start_at aware on read),
    # so this synthetic "now" point must be aware too, or it'd raise on
    # the start_t > ... compare below -- and a naive "now" would also
    # serialize to the frontend without a 'Z'/offset, reintroducing the
    # exact bug this type keeps everything else safe from.
    now = models.utcnow()
    solves_by_team: dict[int, list] = {tid: [] for tid in team_ids}
    for r in rows:
        solves_by_team[r.team_id].append((r.solved_at, r.points))

    series = []
    for entry in top_teams:
        tid = entry["team_id"]
        solves = solves_by_team[tid]
        start_t = (game.start_at if game and game.start_at else None) or (solves[0][0] if solves else now)
        if solves and start_t > solves[0][0]:
            start_t = solves[0][0]
        points = [{"t": start_t, "score": 0}]
        cumulative = 0
        for solved_at, pts in solves:
            cumulative += pts
            points.append({"t": solved_at, "score": cumulative})
        if points[-1]["t"] != now:
            points.append({"t": now, "score": cumulative})
        series.append({"team_id": tid, "team_name": entry["team_name"], "points": points})
    return series
