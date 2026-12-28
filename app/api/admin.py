import csv
import inspect
import io

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import config, models, orchestrator_client, schemas, security
from ..services import challenges as challenges_service
from ..services import games as games_service
from ..services import instances as instances_service
from ..services import scoreboard as scoreboard_service

# Spreadsheet formula-injection guard: a cell the user controls (team
# name) that a spreadsheet program treats as a formula when it starts
# with =, +, -, @, or a leading tab/CR gets a leading apostrophe so it's
# stored as literal text instead. Everything else passes through.
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _csv_safe_cell(value) -> str:
    text = "" if value is None else str(value)
    if text.lstrip()[:1] in _FORMULA_PREFIXES or text[:1] in ("\t", "\r"):
        return "'" + text
    return text


# Cap uploads before they land in memory: banner images (settings.py
# re-checks the 5 MB cap and magic bytes, but only after a full read,
# so we bound the read itself here), and the box tarball (orchestrator
# does its own build-time validation, but we never forward an
# unbounded body).
_CHUNK = 1024 * 1024
_MAX_BOX_TARBALL_BYTES = 200 * 1024 * 1024


async def _read_upload_capped(upload: UploadFile, max_bytes: int) -> bytes:
    """Read at most max_bytes+1 from an upload (chunked, never
    accumulating more than max_bytes). The +1 lets callers detect
    overflow from length alone."""
    chunks = []
    total = 0
    while True:
        remaining = max_bytes - total
        if remaining <= 0:
            break
        chunk = await upload.read(min(_CHUNK, remaining + 1))
        if not chunk:
            break
        # Starlette may ignore the size arg and return more than asked.
        if len(chunk) > remaining + 1:
            chunk = chunk[: remaining + 1]
        chunks.append(chunk)
        total += len(chunk)
    data = b"".join(chunks)
    if total > max_bytes:
        raise HTTPException(status_code=413, detail="upload too large")
    return data
from ..services import settings as settings_service
from ..services import teams as teams_service

router = APIRouter(prefix="/api/admin", tags=["admin"])

_MAX_BOX_BYTES = 200 * 1024 * 1024
MAX_BOX_BYTES = _MAX_BOX_BYTES


def _csv_safe_cell(value):
    """Neutralize spreadsheet formula injection: prefix "'" when the
    (left-stripped) cell starts with =, +, -, or @, or the raw cell
    starts with a tab or CR."""
    if not isinstance(value, str):
        return value
    if value[:1] in ("\t", "\r") or value.lstrip()[:1] in ("=", "+", "-", "@"):
        return "'" + value
    return value


async def _read_upload_capped(upload, max_bytes: int) -> bytes:
    """Read at most max_bytes from an upload, in chunks, never
    accumulating more than max_bytes. Callers pass limit+1 so an
    over-limit upload is detectable by its returned length."""
    chunks: list[bytes] = []
    total = 0
    try:
        params = [p for p in inspect.signature(upload.read).parameters.values()
                  if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD, p.VAR_POSITIONAL)]
        accepts_size = True
    except (TypeError, ValueError):
        params, accepts_size = [], True
    if params is not None and not accepts_size:
        pass
    # A read() with no positional parameter (some fakes) gets no size.
    _accepts_size = accepts_size and bool(params) if params else accepts_size
    while total < max_bytes:
        remaining = max_bytes - total
        chunk_size = min(64 * 1024, remaining)
        result = upload.read(chunk_size) if _accepts_size else upload.read()
        if inspect.isawaitable(result):
            result = await result
        if not result:
            break
        result = bytes(result[:remaining])
        chunks.append(result)
        total += len(result)
    return b"".join(chunks)


def _game_response(game: models.Game) -> schemas.GameResponse:
    return schemas.GameResponse(
        id=game.id,
        name=game.name,
        status=game.status,
        start_at=game.start_at,
        end_at=game.end_at,
        created_at=game.created_at,
        description=game.description,
        banner_url=settings_service.banner_url(game.banner_path),
    )


@router.post("/games", response_model=schemas.GameResponse)
def create_game(
    req: schemas.GameCreateRequest,
    admin: models.Admin = Depends(security.current_admin),
    db: Session = Depends(security.get_db),
):
    return _game_response(games_service.create_game(db, req.name, req.start_at, req.end_at, req.description))


@router.get("/games", response_model=list[schemas.GameResponse])
def list_games(admin: models.Admin = Depends(security.current_admin), db: Session = Depends(security.get_db)):
    return [_game_response(g) for g in db.execute(select(models.Game)).scalars()]


@router.put("/games/{game_id}", response_model=schemas.GameResponse)
def update_game(
    game_id: int,
    req: schemas.GameUpdateRequest,
    admin: models.Admin = Depends(security.current_admin),
    db: Session = Depends(security.get_db),
):
    game = db.get(models.Game, game_id)
    if game is None:
        raise HTTPException(status_code=404, detail="game not found")
    return _game_response(games_service.update_game(db, game, req.name, req.description))


@router.delete("/games/{game_id}", status_code=204)
def delete_game(
    game_id: int,
    req: schemas.GameDeleteRequest,
    admin: models.Admin = Depends(security.current_admin),
    db: Session = Depends(security.get_db),
):
    game = db.get(models.Game, game_id)
    if game is None:
        raise HTTPException(status_code=404, detail="game not found")
    if req.confirm_name != game.name:
        raise HTTPException(status_code=400, detail="typed name doesn't match this game's name -- nothing was deleted")
    games_service.delete_game(db, game)


@router.post("/games/{game_id}/banner", response_model=schemas.GameResponse)
async def upload_game_banner(
    game_id: int,
    image: UploadFile = File(...),
    admin: models.Admin = Depends(security.current_admin),
    db: Session = Depends(security.get_db),
):
    game = db.get(models.Game, game_id)
    if game is None:
        raise HTTPException(status_code=404, detail="game not found")
    data = await _read_upload_capped(image, settings_service.MAX_IMAGE_BYTES)
    try:
        game = settings_service.set_game_banner(db, game, image.content_type, data)
    except settings_service.SettingsServiceError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail) from e
    return _game_response(game)


@router.post("/games/{game_id}/start", response_model=schemas.GameResponse)
def start_game(
    game_id: int, admin: models.Admin = Depends(security.current_admin), db: Session = Depends(security.get_db)
):
    game = db.get(models.Game, game_id)
    if game is None:
        raise HTTPException(status_code=404, detail="game not found")
    try:
        return _game_response(games_service.start_game(db, game))
    except games_service.GameServiceError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.post("/games/{game_id}/end", response_model=schemas.GameResponse)
def end_game(
    game_id: int, admin: models.Admin = Depends(security.current_admin), db: Session = Depends(security.get_db)
):
    game = db.get(models.Game, game_id)
    if game is None:
        raise HTTPException(status_code=404, detail="game not found")
    return _game_response(games_service.end_game(db, game))


@router.post("/games/{game_id}/challenges", response_model=schemas.ChallengeResponse)
def create_challenge(
    game_id: int,
    req: schemas.ChallengeCreateRequest,
    admin: models.Admin = Depends(security.current_admin),
    db: Session = Depends(security.get_db),
):
    game = db.get(models.Game, game_id)
    if game is None:
        raise HTTPException(status_code=404, detail="game not found")
    try:
        return challenges_service.create_challenge(
            db, game, req.box_id, req.flag_number, req.title, req.points, req.description
        )
    except challenges_service.ChallengeServiceError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/games/{game_id}/challenges", response_model=list[schemas.ChallengeResponse])
def list_challenges(
    game_id: int, admin: models.Admin = Depends(security.current_admin), db: Session = Depends(security.get_db)
):
    return challenges_service.list_challenges(db, game_id)


@router.get("/games/{game_id}/scoreboard", response_model=list[schemas.ScoreboardEntryResponse])
def game_scoreboard(
    game_id: int, admin: models.Admin = Depends(security.current_admin), db: Session = Depends(security.get_db)
):
    game = db.get(models.Game, game_id)
    if game is None:
        raise HTTPException(status_code=404, detail="game not found")
    return scoreboard_service.compute_scoreboard(db, game.id)


@router.get("/games/{game_id}/scoreboard/timeline", response_model=list[schemas.ScoreboardTimelineSeries])
def game_scoreboard_timeline(
    game_id: int, admin: models.Admin = Depends(security.current_admin), db: Session = Depends(security.get_db)
):
    """Mirrors /api/public/scoreboards' own timeline data, but admin-
    scoped so the graph works for a DRAFT or ENDED game too -- the
    public endpoint only ever covers RUNNING games."""
    game = db.get(models.Game, game_id)
    if game is None:
        raise HTTPException(status_code=404, detail="game not found")
    return scoreboard_service.compute_timeline(db, game.id)


@router.get("/games/{game_id}/export/results.csv")
def export_results_csv(
    game_id: int, admin: models.Admin = Depends(security.current_admin), db: Session = Depends(security.get_db)
):
    game = db.get(models.Game, game_id)
    if game is None:
        raise HTTPException(status_code=404, detail="game not found")
    entries = scoreboard_service.compute_scoreboard(db, game.id)

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["rank", "team_id", "team_name", "score", "last_solve_at"])
    for e in entries:
        writer.writerow(
            [
                _csv_safe_cell(e["rank"]),
                _csv_safe_cell(e["team_id"]),
                _csv_safe_cell(e["team_name"]),
                _csv_safe_cell(e["score"]),
                _csv_safe_cell(e["last_solve_at"] or ""),
            ]
        )
    buf.seek(0)
    filename = f"results-game-{game_id}.csv"
    return StreamingResponse(
        buf, media_type="text/csv", headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@router.get("/teams", response_model=list[schemas.TeamResponse])
def list_teams(admin: models.Admin = Depends(security.current_admin), db: Session = Depends(security.get_db)):
    return teams_service.list_teams(db)


class _DisabledBody(BaseModel):
    disabled: bool


@router.patch("/teams/{team_id}/disabled", response_model=schemas.TeamResponse)
def set_team_disabled(
    team_id: int,
    body: _DisabledBody,
    admin: models.Admin = Depends(security.current_admin),
    db: Session = Depends(security.get_db),
):
    team = db.get(models.Team, team_id)
    if team is None:
        raise HTTPException(status_code=404, detail="team not found")
    return teams_service.set_disabled(db, team, body.disabled)


class _ResetPasswordBody(BaseModel):
    new_password: str


@router.post("/teams/{team_id}/reset-password", response_model=schemas.TeamResponse)
def reset_team_password(
    team_id: int,
    body: _ResetPasswordBody,
    admin: models.Admin = Depends(security.current_admin),
    db: Session = Depends(security.get_db),
):
    team = db.get(models.Team, team_id)
    if team is None:
        raise HTTPException(status_code=404, detail="team not found")
    if len(body.new_password) < 8:
        raise HTTPException(status_code=400, detail="password must be at least 8 characters")
    return teams_service.reset_password(db, team, body.new_password)


@router.get("/instances", response_model=list[schemas.AdminInstanceResponse])
def list_instances(admin: models.Admin = Depends(security.current_admin), db: Session = Depends(security.get_db)):
    rows = instances_service.list_all_instances(db, config.INSTANCE_STALENESS_SECONDS)
    team_names = {t.id: t.name for t in db.execute(select(models.Team)).scalars()}
    return [
        schemas.AdminInstanceResponse(
            id=row.id,
            team_id=row.team_id,
            team_name=team_names.get(row.team_id, "?"),
            box_id=row.box_id,
            status=row.status,
            entry_host=row.entry_host,
            entry_port=row.entry_port,
            ports=row.ports,
            created_at=row.created_at,
            expires_at=row.expires_at,
            last_synced_at=row.last_synced_at,
        )
        for row in rows
    ]


@router.post("/instances/{instance_id}/force-stop", response_model=schemas.AdminInstanceResponse)
def force_stop_instance(
    instance_id: str, admin: models.Admin = Depends(security.current_admin), db: Session = Depends(security.get_db)
):
    try:
        row = instances_service.force_stop_instance(db, instance_id)
    except instances_service.InstanceServiceError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail) from e
    team = db.get(models.Team, row.team_id)
    return schemas.AdminInstanceResponse(
        id=row.id,
        team_id=row.team_id,
        team_name=team.name if team else "?",
        box_id=row.box_id,
        status=row.status,
        entry_host=row.entry_host,
        entry_port=row.entry_port,
        ports=row.ports,
        created_at=row.created_at,
        expires_at=row.expires_at,
        last_synced_at=row.last_synced_at,
    )


@router.get("/boxes")
def list_boxes(admin: models.Admin = Depends(security.current_admin)):
    """Pure passthrough to the orchestrator's own GET /boxes -- the full
    catalog, built-in + any custom uploads, in one list."""
    try:
        return orchestrator_client.list_boxes()
    except orchestrator_client.OrchestratorError as e:
        raise HTTPException(status_code=502, detail=f"orchestrator error: {e.detail}") from e


@router.post("/boxes")
async def upload_box(
    spec: str = Form(...),
    context: UploadFile = File(...),
    admin: models.Admin = Depends(security.current_admin),
):
    """Forwards the admin's upload straight to the orchestrator's own
    POST /boxes (see that repo's orchestrator/boxes/upload.py for the
    actual validate/extract/build/register pipeline and its security
    framing) -- this platform does no box-building itself, it has no
    Docker access at all by design."""
    tarball = await _read_upload_capped(context, _MAX_BOX_TARBALL_BYTES)
    try:
        return orchestrator_client.upload_box(spec, tarball)
    except orchestrator_client.OrchestratorError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail) from e


def _event_settings_response(row: models.EventSettings) -> schemas.EventSettingsResponse:
    return schemas.EventSettingsResponse(
        name=row.name, description=row.description, banner_url=settings_service.banner_url(row.banner_path)
    )


@router.get("/settings", response_model=schemas.EventSettingsResponse)
def get_settings(admin: models.Admin = Depends(security.current_admin), db: Session = Depends(security.get_db)):
    return _event_settings_response(settings_service.get_event_settings(db))


@router.put("/settings", response_model=schemas.EventSettingsResponse)
def update_settings(
    req: schemas.EventSettingsUpdateRequest,
    admin: models.Admin = Depends(security.current_admin),
    db: Session = Depends(security.get_db),
):
    return _event_settings_response(settings_service.update_event_settings(db, req.name, req.description))


@router.post("/settings/banner", response_model=schemas.EventSettingsResponse)
async def upload_event_banner(
    image: UploadFile = File(...),
    admin: models.Admin = Depends(security.current_admin),
    db: Session = Depends(security.get_db),
):
    data = await _read_upload_capped(image, settings_service.MAX_IMAGE_BYTES)
    try:
        row = settings_service.set_event_banner(db, image.content_type, data)
    except settings_service.SettingsServiceError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail) from e
    return _event_settings_response(row)


def _box_display_response(data: dict) -> schemas.BoxDisplayResponse:
    return schemas.BoxDisplayResponse(
        box_id=data["box_id"],
        display_name=data["display_name"],
        description=data["description"],
        banner_url=settings_service.banner_url(data["banner_path"]),
    )


@router.get("/boxes/{box_id}/display", response_model=schemas.BoxDisplayResponse)
def get_box_display(
    box_id: str, admin: models.Admin = Depends(security.current_admin), db: Session = Depends(security.get_db)
):
    return _box_display_response(settings_service.get_box_display(db, box_id))


@router.put("/boxes/{box_id}/display", response_model=schemas.BoxDisplayResponse)
def update_box_display(
    box_id: str,
    req: schemas.BoxDisplayUpdateRequest,
    admin: models.Admin = Depends(security.current_admin),
    db: Session = Depends(security.get_db),
):
    return _box_display_response(settings_service.update_box_display(db, box_id, req.display_name, req.description))


@router.post("/boxes/{box_id}/banner", response_model=schemas.BoxDisplayResponse)
async def upload_box_banner(
    box_id: str,
    image: UploadFile = File(...),
    admin: models.Admin = Depends(security.current_admin),
    db: Session = Depends(security.get_db),
):
    data = await _read_upload_capped(image, settings_service.MAX_IMAGE_BYTES)
    try:
        result = settings_service.set_box_banner(db, box_id, image.content_type, data)
    except settings_service.SettingsServiceError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail) from e
    return _box_display_response(result)
