"""Business logic for verifying and recording a flag submission.
Submission (full audit log) is always written; Solve (the authoritative
duplicate-guard + scoring source) is written only on a genuinely new
correct submission -- see models.py's own docstrings on why these are
two separate tables."""
import hmac

from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import flags, models


class SubmissionServiceError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


def _detect_shared_flag(db: Session, submitting_team: models.Team, challenge: models.Challenge, submission: models.Submission, value: str) -> None:
    """A value that's wrong for the submitting team's own flag might
    still be the RIGHT flag for some other team -- i.e. it was copied
    rather than independently derived (see flags.py: flags are a
    per-team HMAC, never shared by design). Stops at the first match --
    a given flag value belongs to exactly one team, so there's at most
    one to find."""
    for other_team in db.execute(select(models.Team).where(models.Team.id != submitting_team.id)).scalars():
        owning_flag = flags.expected_flag(
            challenge.game.flag_prefix, challenge.box_id, other_team.team_secret, challenge.flag_number
        )
        if hmac.compare_digest(value, owning_flag):
            db.add(
                models.FlagShare(
                    submission_id=submission.id,
                    challenge_id=challenge.id,
                    submitting_team_id=submitting_team.id,
                    owning_team_id=other_team.id,
                )
            )
            return


def submit_flag(db: Session, team: models.Team, challenge: models.Challenge, value: str) -> bool:
    """Returns True if this submission is correct. Raises
    SubmissionServiceError(409, ...) up front if the team already
    solved this challenge -- a resubmit against an already-solved
    challenge is rejected before even writing a new Submission row,
    since there's nothing new to audit."""
    existing_solve = db.execute(
        select(models.Solve).where(models.Solve.team_id == team.id, models.Solve.challenge_id == challenge.id)
    ).scalar_one_or_none()
    if existing_solve is not None:
        raise SubmissionServiceError(409, "challenge already solved")

    expected = flags.expected_flag(challenge.game.flag_prefix, challenge.box_id, team.team_secret, challenge.flag_number)
    is_correct = hmac.compare_digest(value.strip(), expected)

    submission = models.Submission(
        team_id=team.id, challenge_id=challenge.id, submitted_value=value, is_correct=is_correct
    )
    db.add(submission)
    db.flush()  # need submission.id before building the Solve/FlagShare rows below

    if is_correct:
        db.add(models.Solve(team_id=team.id, challenge_id=challenge.id, submission_id=submission.id))
    else:
        _detect_shared_flag(db, team, challenge, submission, value.strip())

    db.commit()
    return is_correct
