"""Site-wide event settings (singleton row) and per-box display
overrides -- the "make this feel lively, not generic" layer on top of
Phase A-F's functional pieces. Admin never has to touch any of this:
every read here has a safe fallback to today's existing behavior (the
hardcoded event name, boxes_catalog.py's static display names, or the
raw box_id for a freshly-uploaded custom box)."""
import os
import uuid
from pathlib import Path

from sqlalchemy.orm import Session

from .. import boxes_catalog, config, models, schemas

_ALLOWED_IMAGE_TYPES = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/gif": ".gif",
    "image/webp": ".webp",
    "image/x-icon": ".ico",
}
_CONTENT_TYPE_ALIASES = {
    "image/jpg": "image/jpeg",
    "image/vnd.microsoft.icon": "image/x-icon",
    "image/ico": "image/x-icon",
    "image/x-ico": "image/x-icon",
}
MAX_IMAGE_BYTES = 5 * 1024 * 1024


class SettingsServiceError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


def banner_url(banner_path: str | None) -> str | None:
    return f"{config.UPLOADS_URL_PREFIX}/{banner_path}" if banner_path else None


def get_event_settings(db: Session) -> models.EventSettings:
    row = db.get(models.EventSettings, 1)
    if row is None:
        row = models.EventSettings(id=1)
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def update_event_settings(db: Session, req: schemas.EventSettingsUpdateRequest) -> models.EventSettings:
    row = get_event_settings(db)
    # fields_set (which keys the client's JSON actually included) rather
    # than `is not None` on the value -- the latter can't tell an explicit
    # `"description": null` apart from omitting the field entirely, so a
    # once-set description could never be cleared back out. Confirmed
    # live: PUT {"description": null} left the old value in place.
    fields_set = req.model_fields_set
    if "name" in fields_set and req.name is not None:
        row.name = req.name
    if "description" in fields_set:
        row.description = req.description
    db.commit()
    db.refresh(row)
    return row


def _normalize_content_type(content_type: str | None) -> str:
    normalized = (content_type or "").split(";")[0].strip().lower()
    return _CONTENT_TYPE_ALIASES.get(normalized, normalized)


def _matches_image_magic(content_type: str, data: bytes) -> bool:
    if content_type == "image/png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if content_type == "image/jpeg":
        return data.startswith(b"\xff\xd8\xff")
    if content_type == "image/gif":
        return data.startswith((b"GIF87a", b"GIF89a"))
    if content_type == "image/webp":
        return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    if content_type == "image/x-icon":
        return data.startswith(b"\x00\x00\x01\x00")
    return False


def _delete_previous_banner(previous_path: str | None) -> None:
    """Best-effort removal of a replaced banner, confined to the
    uploads dir: symlinks and paths resolving outside it are refused."""
    if not previous_path:
        return
    try:
        uploads_dir = Path(config.UPLOADS_DIR).resolve()
        candidate = uploads_dir / previous_path
        if candidate.is_symlink():
            return
        target = candidate.resolve()
        if not target.is_relative_to(uploads_dir):
            return
        target.unlink(missing_ok=True)
    except OSError:
        pass


def _save_uploaded_image(content_type: str, data: bytes) -> str:
    """Validates and saves an uploaded banner/icon image, returns the
    filename (relative to config.UPLOADS_DIR) to store in a
    banner_path column."""
    normalized = _normalize_content_type(content_type)
    if normalized not in _ALLOWED_IMAGE_TYPES:
        raise SettingsServiceError(
            400, f"unsupported image type {content_type!r} -- use PNG, JPEG, GIF, WebP, or ICO"
        )
    if len(data) > MAX_IMAGE_BYTES:
        raise SettingsServiceError(400, f"image too large ({len(data)} bytes, max {MAX_IMAGE_BYTES})")
    if not _matches_image_magic(normalized, data):
        raise SettingsServiceError(
            400, f"image content does not match declared type {normalized!r} -- magic bytes mismatch"
        )
    filename = f"{uuid.uuid4().hex}{_ALLOWED_IMAGE_TYPES[normalized]}"
    os.makedirs(config.UPLOADS_DIR, exist_ok=True)
    with open(os.path.join(config.UPLOADS_DIR, filename), "wb") as f:
        f.write(data)
    return filename


def set_event_banner(db: Session, content_type: str, data: bytes) -> models.EventSettings:
    filename = _save_uploaded_image(content_type, data)
    row = get_event_settings(db)
    previous_path = row.banner_path
    row.banner_path = filename
    db.commit()
    db.refresh(row)
    if previous_path and previous_path != filename:
        _delete_previous_banner(previous_path)
    return row


def get_box_display(db: Session, box_id: str) -> dict:
    row = db.get(models.BoxDisplay, box_id)
    fallback_name = boxes_catalog.get_box_display_name(box_id)
    return {
        "box_id": box_id,
        "display_name": (row.display_name if row and row.display_name else fallback_name),
        "description": row.description if row else None,
        "banner_path": row.banner_path if row else None,
        "hidden": row.hidden if row else False,
    }


def is_box_hidden(db: Session, box_id: str) -> bool:
    row = db.get(models.BoxDisplay, box_id)
    return row.hidden if row else False


def update_box_display(db: Session, box_id: str, req: schemas.BoxDisplayUpdateRequest) -> dict:
    row = db.get(models.BoxDisplay, box_id)
    if row is None:
        row = models.BoxDisplay(box_id=box_id)
        db.add(row)
    # See update_event_settings's comment: fields_set, not `is not None`,
    # so an explicit `"description": null` can actually clear it.
    fields_set = req.model_fields_set
    if "display_name" in fields_set and req.display_name is not None:
        row.display_name = req.display_name
    if "description" in fields_set:
        row.description = req.description
    if "hidden" in fields_set and req.hidden is not None:
        row.hidden = req.hidden
    db.commit()
    return get_box_display(db, box_id)


def set_game_banner(db: Session, game: models.Game, content_type: str, data: bytes) -> models.Game:
    filename = _save_uploaded_image(content_type, data)
    previous_path = game.banner_path
    game.banner_path = filename
    db.commit()
    db.refresh(game)
    if previous_path and previous_path != filename:
        _delete_previous_banner(previous_path)
    return game


def set_box_banner(db: Session, box_id: str, content_type: str, data: bytes) -> dict:
    filename = _save_uploaded_image(content_type, data)
    row = db.get(models.BoxDisplay, box_id)
    if row is None:
        row = models.BoxDisplay(box_id=box_id)
        db.add(row)
    previous_path = row.banner_path
    row.banner_path = filename
    db.commit()
    if previous_path and previous_path != filename:
        _delete_previous_banner(previous_path)
    return get_box_display(db, box_id)
