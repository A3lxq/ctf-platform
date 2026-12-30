from datetime import datetime

from pydantic import BaseModel, Field, field_validator, model_validator

from . import boxes_catalog
from .models import GameStatus, TeamInstanceStatus


class TeamRegisterRequest(BaseModel):
    name: str
    password: str
    confirm_password: str
    # Anti-abuse fields -- see api/auth.py for how these are checked.
    # website: honeypot, must stay empty; a bot's generic form-filler is
    # the one thing expected to populate it.
    website: str = ""
    form_token: str

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not (1 <= len(v) <= 64):
            raise ValueError("team name must be 1-64 characters")
        return v

    @field_validator("password")
    @classmethod
    def password_min_length(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("password must be at least 8 characters")
        return v


class TeamLoginRequest(BaseModel):
    name: str
    password: str


class AdminLoginRequest(BaseModel):
    username: str
    password: str


class TeamResponse(BaseModel):
    id: int
    name: str
    disabled: bool
    created_at: datetime

    class Config:
        from_attributes = True


class GameCreateRequest(BaseModel):
    name: str
    start_at: datetime | None = None
    end_at: datetime | None = None
    description: str | None = None
    flag_prefix: str | None = Field(default=None, pattern=r"^[A-Z0-9_]{1,16}$")


class GameUpdateRequest(BaseModel):
    name: str | None = None
    description: str | None = None
    flag_prefix: str | None = Field(default=None, pattern=r"^[A-Z0-9_]{1,16}$")


class GameDeleteRequest(BaseModel):
    # GitHub-style "type the name to confirm" -- compared against the
    # game's own current name server-side; a mismatch deletes nothing.
    confirm_name: str


class GameResponse(BaseModel):
    id: int
    name: str
    status: GameStatus
    start_at: datetime | None
    end_at: datetime | None
    created_at: datetime
    description: str | None
    banner_url: str | None
    flag_prefix: str

    class Config:
        from_attributes = True


class PlayerGameResponse(BaseModel):
    """One game as shown on the player's own /games browsing page --
    the completion indicator (solved/total) is computed per request,
    not stored, so it's always correct for whichever team asked."""

    id: int
    name: str
    status: GameStatus
    description: str | None
    banner_url: str | None
    start_at: datetime | None
    end_at: datetime | None
    solved: int
    total: int


class ChallengeCreateRequest(BaseModel):
    box_id: str
    flag_number: int
    title: str
    points: int
    description: str | None = None

    @field_validator("flag_number")
    @classmethod
    def flag_number_range(cls, v: int) -> int:
        if not (1 <= v <= 10):
            raise ValueError("flag_number must be 1-10")
        return v


class ChallengeUpdateRequest(BaseModel):
    # box_id/flag_number are deliberately not editable here -- changing
    # which flag a challenge checks would make any already-recorded
    # Solve rows for it nonsensical. Delete (blocked once solved) and
    # recreate instead if that's really what's needed.
    title: str
    points: int
    description: str | None = None


class ChallengeResponse(BaseModel):
    id: int
    game_id: int
    box_id: str
    flag_number: int
    title: str
    points: int
    description: str | None

    class Config:
        from_attributes = True


class ChallengeWithSolveResponse(BaseModel):
    id: int
    game_id: int
    box_id: str
    flag_number: int
    title: str
    points: int
    description: str | None
    solved: bool
    tier: str
    flag_prefix: str


class SubmissionRequest(BaseModel):
    challenge_id: int
    value: str


class SubmissionResult(BaseModel):
    correct: bool
    already_solved: bool = False


class TeamInstanceResponse(BaseModel):
    id: str
    team_id: int
    box_id: str
    status: TeamInstanceStatus
    entry_host: str | None
    entry_port: int | None
    ports: list | None
    created_at: datetime
    expires_at: datetime

    class Config:
        from_attributes = True

    @model_validator(mode="after")
    def _label_ports(self) -> "TeamInstanceResponse":
        self.ports = boxes_catalog.label_ports(self.box_id, self.ports)
        return self


class StartInstanceRequest(BaseModel):
    box_id: str


class RenewInstanceRequest(BaseModel):
    extra_minutes: int = Field(ge=1, le=1440)


class ScoreboardEntryResponse(BaseModel):
    rank: int
    team_id: int
    team_name: str
    score: int
    last_solve_at: datetime | None


class ScoreboardTimelinePoint(BaseModel):
    t: datetime
    score: int


class ScoreboardTimelineSeries(BaseModel):
    team_id: int
    team_name: str
    points: list[ScoreboardTimelinePoint]


class PublicGameScoreboardResponse(BaseModel):
    """One RUNNING game's full public scoreboard -- flat standings plus
    the score-over-time graph data -- in one response, so the public
    landing page, the player's /games screen, and the admin dashboard
    can all render the same thing from the same endpoint."""
    game_id: int
    game_name: str
    entries: list[ScoreboardEntryResponse]
    timeline: list[ScoreboardTimelineSeries]


class EventSettingsResponse(BaseModel):
    name: str
    description: str | None
    banner_url: str | None


class EventSettingsUpdateRequest(BaseModel):
    name: str | None = None
    description: str | None = None


class BoxDisplayResponse(BaseModel):
    box_id: str
    display_name: str
    description: str | None
    banner_url: str | None
    hidden: bool = False


class BoxDisplayUpdateRequest(BaseModel):
    display_name: str | None = None
    description: str | None = None
    hidden: bool | None = None


class AdminInstanceResponse(BaseModel):
    id: str
    team_id: int
    team_name: str
    box_id: str
    status: TeamInstanceStatus
    entry_host: str | None
    entry_port: int | None
    ports: list | None
    created_at: datetime
    expires_at: datetime
    last_synced_at: datetime

    @model_validator(mode="after")
    def _label_ports(self) -> "AdminInstanceResponse":
        self.ports = boxes_catalog.label_ports(self.box_id, self.ports)
        return self


class FlagShareResponse(BaseModel):
    id: int
    challenge_id: int
    challenge_title: str
    submitting_team_id: int
    submitting_team_name: str
    owning_team_id: int
    owning_team_name: str
    detected_at: datetime
