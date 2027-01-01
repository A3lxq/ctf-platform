import enum
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    event,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker
from sqlalchemy.types import TypeDecorator

from . import config


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UTCDateTime(TypeDecorator):
    """SQLite silently drops tzinfo on DateTime(timezone=True) round-trips
    -- confirmed empirically: write a timezone-aware UTC datetime, read it
    back in a fresh session, tzinfo is None, same wall-clock value. Left
    naive, this value serializes to JSON with no 'Z'/offset suffix, and a
    browser's `new Date(...)` then parses it as LOCAL time instead of UTC
    -- for any player not in UTC+0, every countdown/expiry computed from
    it is wrong by their own UTC offset (this is the actual root cause
    behind "says expired immediately" and "time not synced to the
    server"). Every aware datetime this app ever constructs is already
    UTC (utcnow() above is the only thing that builds one), so
    re-attaching UTC tzinfo on read is correct and sufficient -- never a
    silent misinterpretation of what the value actually means."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is not None and value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value

    def process_result_value(self, value, dialect):
        if value is not None and value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value


class Base(DeclarativeBase):
    pass


class GameStatus(str, enum.Enum):
    DRAFT = "draft"
    RUNNING = "running"
    ENDED = "ended"


class TeamInstanceStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    ERROR = "error"
    DESTROYED = "destroyed"


class Team(Base):
    __tablename__ = "teams"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(256))
    password_salt: Mapped[str] = mapped_column(String(64))
    # Generated once at registration (secrets.token_hex(32)), never shown
    # to anyone, never regenerated -- the root of every flag this team
    # will ever derive. No endpoint anywhere reads or writes this after
    # creation except the internal call to the orchestrator.
    team_secret: Mapped[str] = mapped_column(String(64))
    disabled: Mapped[bool] = mapped_column(Boolean, default=False)
    # Bumped on logout and on an admin password reset -- the session
    # cookie carries the version it was issued under (see api/auth.py),
    # and current_team rejects a mismatch. Without this, Starlette's
    # stateless signed cookie had no server-side revocation at all: a
    # captured cookie (or one from before a password reset) stayed valid
    # for its full 14-day max_age regardless of logout (confirmed live).
    session_version: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)

    solves: Mapped[list["Solve"]] = relationship(back_populates="team")
    instances: Mapped[list["TeamInstance"]] = relationship(back_populates="team")


class Admin(Base):
    """Deliberately a separate table from Team, not an is_admin flag --
    see the plan's Decisions section: an is_admin flag on Team would mean
    every team-listing query (scoreboard, admin team view, CSV export)
    must remember to filter it out, forever. An admin account has no
    team-shaped fields anyway (no team_secret, no scoreboard entry, no
    orchestrator instances)."""

    __tablename__ = "admins"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(256))
    password_salt: Mapped[str] = mapped_column(String(64))
    # See Team.session_version's comment -- same logout-revocation fix.
    session_version: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class Game(Base):
    __tablename__ = "games"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # unique=True same as Team.name above -- unlike Team, this had no
    # uniqueness at all before, so admin "Create Game" could (and did,
    # confirmed live) create two different games with the identical
    # name, with no way for an admin to tell them apart in any list view.
    name: Mapped[str] = mapped_column(String(128), unique=True)
    status: Mapped[GameStatus] = mapped_column(Enum(GameStatus), default=GameStatus.DRAFT)
    start_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    end_at: Mapped[datetime | None] = mapped_column(UTCDateTime(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    # A game's own blurb + poster, shown on its card in /games and on
    # its own challenge/scoreboard pages -- same pattern as
    # EventSettings/BoxDisplay's banner_path (relative to
    # config.UPLOADS_DIR, served through the existing /static mount).
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    banner_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # Wraps every flag this game's boxes compute (see flags.py) -- not
    # part of the HMAC input itself, so changing it never invalidates
    # an already-recorded Solve, only what a player must type/paste.
    flag_prefix: Mapped[str] = mapped_column(String(16), default="HLC", server_default="HLC")
    # Multiple games may be RUNNING at once -- no app-level invariant
    # here any more (removed; see services/games.py).

    challenges: Mapped[list["Challenge"]] = relationship(back_populates="game", cascade="all, delete-orphan")


class Challenge(Base):
    __tablename__ = "challenges"
    __table_args__ = (UniqueConstraint("game_id", "box_id", "flag_number"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    game_id: Mapped[int] = mapped_column(Integer, ForeignKey("games.id"), index=True)
    # Validated against boxes_catalog.py's static list of known box_ids,
    # not a DB-level foreign key -- the orchestrator owns that list.
    box_id: Mapped[str] = mapped_column(String(128))
    flag_number: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(128))
    points: Mapped[int] = mapped_column(Integer)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    game: Mapped[Game] = relationship(back_populates="challenges")
    solves: Mapped[list["Solve"]] = relationship(back_populates="challenge")


class Submission(Base):
    """Full audit log of every flag-submission attempt, correct or not --
    admin visibility into abuse/brute-forcing, honest audit trail. NOT
    what scoring/duplicate-checks query -- see Solve for that."""

    __tablename__ = "submissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    team_id: Mapped[int] = mapped_column(Integer, ForeignKey("teams.id"), index=True)
    challenge_id: Mapped[int] = mapped_column(Integer, ForeignKey("challenges.id"), index=True)
    submitted_value: Mapped[str] = mapped_column(String(256))
    is_correct: Mapped[bool] = mapped_column(Boolean)
    submitted_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class Solve(Base):
    """The authoritative 'already solved' + scoring source. UNIQUE on
    (team_id, challenge_id) is the real duplicate-resubmit guard;
    SUM(Challenge.points) JOIN Solve gives O(1) scoreboard computation
    with no need to ever scan the full Submission log."""

    __tablename__ = "solves"
    __table_args__ = (UniqueConstraint("team_id", "challenge_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    team_id: Mapped[int] = mapped_column(Integer, ForeignKey("teams.id"), index=True)
    challenge_id: Mapped[int] = mapped_column(Integer, ForeignKey("challenges.id"), index=True)
    submission_id: Mapped[int] = mapped_column(Integer, ForeignKey("submissions.id"))
    solved_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)

    team: Mapped[Team] = relationship(back_populates="solves")
    challenge: Mapped[Challenge] = relationship(back_populates="solves")


class FlagShare(Base):
    """Recorded when a wrong submission turns out to be the CORRECT
    flag for some other team on the same challenge -- flags are
    per-team unique (see flags.py), so this is strong evidence the
    value was copied/shared rather than independently derived.
    Detection never auto-disables anyone (see services/submissions.py);
    this is purely visibility for an admin to act on manually."""

    __tablename__ = "flag_shares"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    submission_id: Mapped[int] = mapped_column(Integer, ForeignKey("submissions.id"), index=True)
    challenge_id: Mapped[int] = mapped_column(Integer, ForeignKey("challenges.id"), index=True)
    submitting_team_id: Mapped[int] = mapped_column(Integer, ForeignKey("teams.id"), index=True)
    owning_team_id: Mapped[int] = mapped_column(Integer, ForeignKey("teams.id"), index=True)
    detected_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)


class TeamInstance(Base):
    """Local cache mirroring orchestrator state. Not a hard unique
    constraint on (team_id, box_id) -- the orchestrator is already
    idempotent there; worst case of a local race is one harmless extra
    GET against it."""

    __tablename__ = "team_instances"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)  # = orchestrator's instance_id
    team_id: Mapped[int] = mapped_column(Integer, ForeignKey("teams.id"), index=True)
    box_id: Mapped[str] = mapped_column(String(128), index=True)
    status: Mapped[TeamInstanceStatus] = mapped_column(Enum(TeamInstanceStatus), default=TeamInstanceStatus.PENDING)
    entry_host: Mapped[str | None] = mapped_column(String(255), nullable=True)
    entry_port: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # [{service_name, container_port, host_port, protocol}] -- populated
    # once the orchestrator's Phase-B ports-field patch lands; None until
    # then, UI falls back to entry_host/entry_port only.
    ports: Mapped[list | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime())
    last_synced_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utcnow)

    team: Mapped[Team] = relationship(back_populates="instances")


class EventSettings(Base):
    """Singleton row (always id=1) -- the site-wide name/description/
    banner shown on every page. Admin never has to touch this for the
    platform to keep working exactly as before Phase G: name defaults
    to today's hardcoded value, description/banner_path default to
    None (base.html/index.html simply don't render what isn't set)."""

    __tablename__ = "event_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    name: Mapped[str] = mapped_column(String(128), default="Halcyon Protocol")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Relative to /static/uploads/ -- served through the existing
    # StaticFiles mount, never through a DB blob.
    banner_path: Mapped[str | None] = mapped_column(String(255), nullable=True)


class BoxDisplay(Base):
    """Per-box display override (name/description/banner) -- PK is
    box_id itself, no FK to anything cross-service, same reasoning
    Challenge.box_id already uses (the orchestrator owns the real box
    catalog; this platform only overlays presentation on top of it).
    Falls back to boxes_catalog.py's static display_name (the 8
    built-ins) or the raw box_id (a freshly-uploaded custom box with no
    admin edit yet) wherever a row/field is missing -- see
    services/settings.py."""

    __tablename__ = "box_display"

    box_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    display_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    banner_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # P2.3: left out of player-facing challenge lists and refused at
    # start (see api/player.py) -- e.g. a k8s-only box on a host with
    # no cluster, or anything not ready to show players yet.
    hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default="0")


_engine = create_engine(config.DATABASE_URL, connect_args={"check_same_thread": False} if config.DATABASE_URL.startswith("sqlite") else {})

if config.DATABASE_URL.startswith("sqlite"):
    # Default rollback-journal mode takes a whole-file lock for the
    # duration of every write, so many teams submitting concurrently
    # (a real 12-team live event, confirmed under simulation) can hit
    # "database is locked" the instant two commits overlap -- WAL lets
    # readers and the single writer proceed without blocking each
    # other, and a generous busy_timeout makes writer-vs-writer
    # contention retry instead of failing outright.
    @event.listens_for(_engine, "connect")
    def _set_sqlite_pragmas(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=30000")
        cursor.close()

SessionLocal = sessionmaker(bind=_engine, autoflush=False, expire_on_commit=False)


def init_db() -> None:
    """Bring the database to the latest Alembic revision, creating it
    from scratch if it doesn't exist yet. Replaces the old bare
    create_all(), which only ever added whole new tables -- a later
    column added to an existing table silently never reached an
    already-running deployment's database."""
    from pathlib import Path

    from alembic import command
    from alembic.config import Config

    cfg = Config(str(Path(__file__).resolve().parent.parent / "alembic.ini"))
    command.upgrade(cfg, "head")


def get_session() -> Session:
    return SessionLocal()
