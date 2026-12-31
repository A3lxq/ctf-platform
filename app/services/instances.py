"""Business logic for starting/renewing/stopping a team's orchestrator
instances, called by api/player.py and api/admin.py. The only place
this platform talks to orchestrator_client.py for instance lifecycle --
no handler makes that HTTP call directly."""
import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import boxes_catalog, models, orchestrator_client

logger = logging.getLogger("ctf_platform.services.instances")


class InstanceServiceError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


def apply_remote(row: models.TeamInstance, remote: dict) -> None:
    """Defensively merge an orchestrator payload into the local cache.

    Missing fields preserve the row's previous values (utcnow() only for
    a brand-new row with no expires_at yet); an unknown/missing/non-dict
    status is logged and mapped to ERROR instead of raising, so one
    malformed payload cannot poison a caller or a whole sweep."""
    if not isinstance(remote, dict):
        logger.warning(
            "apply_remote: non-dict remote payload for instance %s: %r; marking ERROR",
            getattr(row, "id", None),
            remote,
        )
        row.status = models.TeamInstanceStatus.ERROR
        if getattr(row, "expires_at", None) is None:
            row.expires_at = models.utcnow()
        row.last_synced_at = models.utcnow()
        return
    raw_status = remote.get("status")
    try:
        row.status = models.TeamInstanceStatus(raw_status)
    except (TypeError, ValueError):
        logger.warning(
            "apply_remote: unknown status %r for instance %s; marking ERROR",
            raw_status,
            getattr(row, "id", None),
        )
        row.status = models.TeamInstanceStatus.ERROR
    entry_host = remote.get("entry_host")
    if entry_host is not None:
        row.entry_host = entry_host
    entry_port = remote.get("entry_port")
    if entry_port is not None:
        try:
            if isinstance(entry_port, bool):
                raise ValueError("boolean is not a port")
            row.entry_port = int(entry_port)
        except (TypeError, ValueError, OverflowError):
            logger.warning(
                "apply_remote: unparsable entry_port %r for instance %s; keeping %r",
                entry_port,
                getattr(row, "id", None),
                getattr(row, "entry_port", None),
            )
    ports = remote.get("ports")
    if ports is not None:
        row.ports = ports
    expires_raw = remote.get("expires_at")
    if expires_raw is not None:
        try:
            if isinstance(expires_raw, datetime):
                parsed = expires_raw
            elif isinstance(expires_raw, str):
                text = expires_raw.strip()
                if text.endswith(("Z", "z")):
                    text = text[:-1] + "+00:00"
                parsed = datetime.fromisoformat(text)
            else:
                raise ValueError(f"unsupported expires_at type: {type(expires_raw).__name__}")
            row.expires_at = (
                parsed.replace(tzinfo=timezone.utc)
                if parsed.tzinfo is None
                else parsed.astimezone(timezone.utc)
            )
        except (TypeError, ValueError, OverflowError):
            logger.warning(
                "apply_remote: unparsable expires_at %r for instance %s; keeping %r",
                expires_raw,
                getattr(row, "id", None),
                getattr(row, "expires_at", None),
            )
            if getattr(row, "expires_at", None) is None:
                row.expires_at = models.utcnow()
    elif getattr(row, "expires_at", None) is None:
        row.expires_at = models.utcnow()
    # The orchestrator can report RUNNING a beat before its own port
    # mapping is readable back out (confirmed: reproduces on a fresh
    # create_instance call, not just a stale resync) -- start_instance's
    # reuse path already treats a RUNNING-without-entry-data row as
    # unusable (see its own missing_entry check), but that row is built
    # by calling this function first. Downgrading it to PENDING here,
    # at the one place both the fresh-create and reuse paths funnel
    # through, means a brand-new instance never gets handed to a player
    # (or reconciled into the DB) claiming to be reachable when it
    # isn't -- the frontend's existing "Provisioning..." state covers
    # it correctly until a later sync (periodic refresh or the
    # reconciliation sweep) sees real entry_host/entry_port.
    if row.status == models.TeamInstanceStatus.RUNNING and (not row.entry_host or row.entry_port is None):
        row.status = models.TeamInstanceStatus.PENDING
    row.last_synced_at = models.utcnow()


def get_team_instance(db: Session, team_id: int, box_id: str) -> models.TeamInstance | None:
    # Newest-first .first() rather than scalar_one_or_none(): duplicates
    # (e.g. from a raced double-start before the loser adopts the winner)
    # must never raise MultipleResultsFound here -- the newest
    # non-DESTROYED row is the live one callers want.
    return (
        db.execute(
            select(models.TeamInstance)
            .where(
                models.TeamInstance.team_id == team_id,
                models.TeamInstance.box_id == box_id,
                models.TeamInstance.status != models.TeamInstanceStatus.DESTROYED,
            )
            .order_by(models.TeamInstance.created_at.desc())
        )
        .scalars()
        .first()
    )


def list_team_instances(db: Session, team_id: int) -> list[models.TeamInstance]:
    return list(db.execute(select(models.TeamInstance).where(models.TeamInstance.team_id == team_id)).scalars())


_BAD_STATUSES = (
    models.TeamInstanceStatus.ERROR,
    models.TeamInstanceStatus.PENDING,
    models.TeamInstanceStatus.DESTROYED,
)


def start_instance(db: Session, team: models.Team, box_id: str) -> models.TeamInstance:
    # NOTE: no box_id validation here -- api/player.py already gates on
    # boxes_catalog.is_known_box_id(), which (since 4c219f1) also falls
    # back to the orchestrator's live catalog for admin-uploaded custom
    # boxes. A static-check here would re-break custom boxes.
    existing = get_team_instance(db, team.id, box_id)
    if existing is not None:
        # Re-sync against the orchestrator rather than trusting the
        # local cache -- the background reconciliation sweep (see
        # reconciliation.py) only runs periodically, so the cache could
        # be stale by up to its interval.
        pre_status = existing.status
        try:
            remote = orchestrator_client.get_instance(existing.id)
        except orchestrator_client.OrchestratorError as e:
            raise InstanceServiceError(502, f"orchestrator error: {e.detail}") from e
        if remote is not None:
            apply_remote(existing, remote)
            # A cached row that is (was locally, or now remotely)
            # ERROR/PENDING/DESTROYED is unusable: retire it (existing
            # DESTROYED convention) and fall through to provision a
            # fresh one rather than returning a dead/pending row to the
            # player. apply_remote() itself now downgrades a
            # RUNNING-without-entry_host/entry_port row to PENDING, so
            # that case is already covered by the PENDING check here --
            # it never reaches this line still claiming RUNNING.
            if pre_status in _BAD_STATUSES or existing.status in _BAD_STATUSES:
                existing.status = models.TeamInstanceStatus.DESTROYED
                db.commit()
            else:
                # RUNNING with entry_host/entry_port: idempotent return.
                db.commit()
                db.refresh(existing)
                return existing
        else:
            # The orchestrator has no record of it anymore (its own reaper
            # already destroyed it) -- mark it locally and fall through to
            # provision a fresh one instead of returning a stale row.
            existing.status = models.TeamInstanceStatus.DESTROYED
            db.commit()

    # Deferred import: games.py imports this module (instances_service)
    # for its own end_game/delete_game teardown sweep, so importing it
    # back at module level here would be circular.
    from . import games as games_service

    try:
        remote = orchestrator_client.create_instance(
            team.id,
            box_id,
            team.team_secret,
            backend=boxes_catalog.get_box_backend(box_id),
            flag_prefix=games_service.get_flag_prefix_for_box(db, box_id),
        )
    except orchestrator_client.OrchestratorError as e:
        if e.status_code == 429:
            raise InstanceServiceError(429, e.detail) from e
        raise InstanceServiceError(502, f"orchestrator error: {e.detail}") from e

    if not isinstance(remote, dict) or not remote.get("instance_id"):
        raise InstanceServiceError(
            502, f"orchestrator error: create_instance response missing instance_id: {remote!r}"
        )
    instance_id = remote["instance_id"]
    row = models.TeamInstance(id=instance_id, team_id=team.id, box_id=box_id, expires_at=models.utcnow())
    apply_remote(row, remote)
    # A fresh ERROR row is returned once as-is (not retried/pinned in
    # this call); the pre_status check above makes the NEXT start
    # retire and recreate it. No box catalog check -- see note above.
    db.add(row)
    try:
        db.commit()
    except IntegrityError as e:
        # A concurrent start won the race and inserted this same
        # instance_id first -- adopt the winner instead of 500ing.
        db.rollback()
        winner = db.get(models.TeamInstance, instance_id)
        if winner is None:
            winner = get_team_instance(db, team.id, box_id)
        if winner is None:
            raise InstanceServiceError(
                502, f"orchestrator error: failed to persist instance {instance_id!r}"
            ) from e
        if winner.status == models.TeamInstanceStatus.DESTROYED and winner.id == instance_id:
            # Same id as the row just retired above (the orchestrator is
            # idempotent per team/box): resurrect it to match the fresh
            # create response rather than returning a DESTROYED row.
            winner.team_id = team.id
            winner.box_id = box_id
            apply_remote(winner, remote)
            db.commit()
        db.refresh(winner)
        return winner
    db.refresh(row)
    return row


def renew_instance(db: Session, team: models.Team, box_id: str, extra_minutes: int) -> models.TeamInstance:
    row = get_team_instance(db, team.id, box_id)
    if row is None:
        raise InstanceServiceError(404, "no active instance for this box")
    # Pre-sync: never renew blind off the local cache -- the instance
    # may have expired/been reaped remotely since it was last synced.
    try:
        remote = orchestrator_client.get_instance(row.id)
    except orchestrator_client.OrchestratorError as e:
        if e.status_code == 404:
            # Client normally translates this to a None return; treat a
            # raised 404 the same way rather than masking it as a 502.
            remote = None
        else:
            raise InstanceServiceError(502, f"orchestrator error: {e.detail}") from e
    if remote is None:
        row.status = models.TeamInstanceStatus.DESTROYED
        row.last_synced_at = models.utcnow()
        db.commit()
        raise InstanceServiceError(404, "no active instance for this box")
    apply_remote(row, remote)
    db.commit()  # persist the pre-sync before deciding anything
    if row.status == models.TeamInstanceStatus.DESTROYED:
        raise InstanceServiceError(409, "instance is destroyed (not running), start a new instance")
    if row.status in (models.TeamInstanceStatus.ERROR, models.TeamInstanceStatus.PENDING):
        # Also catches unknown remote statuses, which apply_remote maps
        # to ERROR.
        raise InstanceServiceError(409, "instance is not running, start a new instance")
    try:
        renewed = orchestrator_client.renew_instance(row.id, extra_minutes)
    except orchestrator_client.OrchestratorError as e:
        if e.status_code == 404:
            raise InstanceServiceError(404, e.detail or "no active instance for this box") from e
        if e.status_code in (409, 410, 429):
            raise InstanceServiceError(e.status_code, e.detail) from e
        raise InstanceServiceError(502, f"orchestrator error: {e.detail}") from e
    apply_remote(row, renewed)
    renewed_status = row.status
    db.commit()  # persist even on the error paths below -- it is the truth
    if renewed_status == models.TeamInstanceStatus.DESTROYED:
        raise InstanceServiceError(
            409, "instance is destroyed (not running), start a new instance"
        )
    if renewed_status == models.TeamInstanceStatus.ERROR:
        raise InstanceServiceError(502, "orchestrator error: renew_instance returned error status")
    db.refresh(row)
    return row


def stop_instance(db: Session, team: models.Team, box_id: str) -> None:
    row = get_team_instance(db, team.id, box_id)
    if row is None:
        return  # idempotent, matches the orchestrator's own DELETE semantics
    try:
        orchestrator_client.destroy_instance(row.id)
    except orchestrator_client.OrchestratorError as e:
        raise InstanceServiceError(502, f"orchestrator error: {e.detail}") from e
    row.status = models.TeamInstanceStatus.DESTROYED
    db.commit()


def list_all_instances(db: Session, staleness_seconds: int) -> list[models.TeamInstance]:
    """Admin monitoring view across every team. Serves the local cache,
    refreshing only rows whose last_synced_at is older than
    staleness_seconds -- same "don't hit the orchestrator on every page
    load" reasoning as the plan's own admin-dashboard design, mirrored
    from reconciliation.py's periodic sweep but synchronous and
    on-demand here since an admin page load is already a request."""
    rows = list(db.execute(select(models.TeamInstance)).scalars())
    # models.UTCDateTime keeps last_synced_at aware (UTC) on read, so
    # this threshold must stay aware too, or the >= compare below raises
    # TypeError.
    threshold = models.utcnow() - timedelta(seconds=staleness_seconds)
    for row in rows:
        if row.status == models.TeamInstanceStatus.DESTROYED or row.last_synced_at >= threshold:
            continue
        try:
            remote = orchestrator_client.get_instance(row.id)
        except orchestrator_client.OrchestratorError:
            logger.exception("admin instance list: failed to refresh instance %s", row.id)
            continue
        if remote is None:
            row.status = models.TeamInstanceStatus.DESTROYED
            row.last_synced_at = models.utcnow()
        else:
            apply_remote(row, remote)
    db.commit()
    return rows


def force_stop_instance(db: Session, instance_id: str) -> models.TeamInstance:
    row = db.get(models.TeamInstance, instance_id)
    if row is None:
        raise InstanceServiceError(404, "instance not found")
    try:
        orchestrator_client.destroy_instance(row.id)
    except orchestrator_client.OrchestratorError as e:
        raise InstanceServiceError(502, f"orchestrator error: {e.detail}") from e
    row.status = models.TeamInstanceStatus.DESTROYED
    db.commit()
    db.refresh(row)
    return row


def mass_teardown_for_game(db: Session, game: models.Game) -> int:
    """Tears down every still-non-DESTROYED TeamInstance, across every
    team, for a box_id this game actually used -- called when a game
    ends (services/games.py's end_game), so nothing accumulates
    unbounded in the orchestrator after the event. Best-effort: a
    destroy failure for one instance is logged and skipped rather than
    aborting the whole sweep."""
    box_ids = {
        row[0] for row in db.execute(select(models.Challenge.box_id).where(models.Challenge.game_id == game.id)).all()
    }
    if not box_ids:
        return 0
    rows = list(
        db.execute(
            select(models.TeamInstance).where(
                models.TeamInstance.box_id.in_(box_ids),
                models.TeamInstance.status != models.TeamInstanceStatus.DESTROYED,
            )
        ).scalars()
    )
    torn_down = 0
    for row in rows:
        try:
            orchestrator_client.destroy_instance(row.id)
            row.status = models.TeamInstanceStatus.DESTROYED
            torn_down += 1
        except orchestrator_client.OrchestratorError:
            logger.exception("mass teardown: failed to destroy instance %s", row.id)
    db.commit()
    return torn_down
