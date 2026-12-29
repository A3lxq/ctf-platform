"""Thin HTTP client for ctf-orchestrator's REST API -- the only way this
platform ever provisions, renews, or destroys a team's box instances.
Sync (httpx.Client, not AsyncClient) to match the rest of this app: every
route handler here is a plain `def`, run in FastAPI's threadpool, not a
coroutine, so there's nothing async to gain from an async client."""
import logging

import httpx

from . import config

logger = logging.getLogger(__name__)


class OrchestratorError(Exception):
    """Raised for any non-2xx response the orchestrator returns (a 404
    on a truly unknown instance_id is handled separately below, not
    raised as an error -- see get_instance)."""

    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(f"orchestrator returned {status_code}: {detail}")


def _headers() -> dict:
    if config.ORCHESTRATOR_AUTH_TOKEN:
        return {"Authorization": f"Bearer {config.ORCHESTRATOR_AUTH_TOKEN}"}
    return {}


def _client(timeout: float = 60.0) -> httpx.Client:
    return httpx.Client(base_url=config.ORCHESTRATOR_URL, headers=_headers(), timeout=timeout)


def _raise_for_error(resp: httpx.Response) -> None:
    if resp.status_code >= 400:
        # This detail reaches players verbatim (instances_service wraps it
        # as "orchestrator error: ..." and the player-facing toast shows it
        # as-is -- confirmed by reading the full call chain). The
        # orchestrator's *own* HTTPException detail is written for players
        # to see and safe to forward, but an unhandled crash on its side
        # returns raw text/HTML (a traceback, a proxy error page) that can
        # leak internal hostnames, ports, or stack frames to a CTF player.
        # Only forward a detail that came back as clean structured JSON;
        # log the raw body server-side and fall back to a generic message.
        try:
            detail = resp.json().get("detail")
        except ValueError:
            detail = None
        if not isinstance(detail, str):
            logger.error("orchestrator returned %s with non-JSON body: %s", resp.status_code, resp.text)
            detail = "orchestrator request failed"
        raise OrchestratorError(resp.status_code, detail)


def _request(client: httpx.Client, method: str, url: str, **kwargs) -> httpx.Response:
    """Every call in this module went through client.get/post/delete
    directly before this, which only ever raises OrchestratorError for
    a response the orchestrator actually sent back (_raise_for_error,
    above). A connection failure or a client-side timeout raises a
    plain httpx.HTTPError instead -- a completely different exception
    class neither this module's own OrchestratorError nor any of its
    callers (services/instances.py, api/player.py) ever caught, so it
    propagated all the way up as an unhandled 500 with no usable
    detail message. Confirmed as the real cause of "every box fails to
    start" showing identically and instantly: the orchestrator being
    unreachable (wrong URL, not running, network/firewall) hits this
    exact gap on literally every instance call, not something specific
    to any one box. Wrapping it into the same OrchestratorError every
    caller already knows how to handle is the fix -- one place, not
    one try/except added to every call site."""
    try:
        return client.request(method, url, **kwargs)
    except httpx.HTTPError as e:
        raise OrchestratorError(502, f"could not reach the orchestrator: {e}") from e


def create_instance(
    team_id: int,
    box_id: str,
    team_secret: str,
    ttl_minutes: int | None = None,
    backend: str | None = None,
    flag_prefix: str | None = None,
) -> dict:
    # The orchestrator's own POST /instances blocks synchronously on the
    # full provision-then-wait-for-readiness pipeline for that one box --
    # it does not return early and let readiness happen in the
    # background. Several box specs (every domainzero AD DC box) declare
    # their own readiness_timeout_seconds as high as 90.0, and the
    # registry's own default for every other box is 30.0 -- both are
    # the orchestrator's OWN internal budget, not a hint about how long
    # the whole request can safely take on top of real container-start
    # and (on a fresh/uncached deployment) image-pull time. The
    # previous flat 60.0s timeout here could -- and on a slower host,
    # reliably did -- fire a client-side timeout for a box that was
    # still provisioning successfully server-side, surfacing as a
    # start-instance failure for boxes that were never actually broken.
    with _client(timeout=150.0) as client:
        resp = _request(
            client, "POST", "/instances",
            json={
                "team_id": team_id,
                "box_id": box_id,
                "team_secret": team_secret,
                "ttl_minutes": ttl_minutes,
                "backend": backend,
                "flag_prefix": flag_prefix,
            },
        )
        _raise_for_error(resp)
        return resp.json()


def get_instance(instance_id: str) -> dict | None:
    """None means the orchestrator genuinely has no record of this
    instance_id (404) -- the normal outcome once its own reaper destroys
    an expired instance out from under this platform's local cache, not
    an error."""
    with _client() as client:
        resp = _request(client, "GET", f"/instances/{instance_id}")
        if resp.status_code == 404:
            return None
        _raise_for_error(resp)
        return resp.json()


def renew_instance(instance_id: str, extra_minutes: int) -> dict:
    with _client() as client:
        resp = _request(client, "POST", f"/instances/{instance_id}/renew", json={"extra_minutes": extra_minutes})
        _raise_for_error(resp)
        return resp.json()


def destroy_instance(instance_id: str) -> None:
    """Idempotent: the orchestrator's own DELETE already no-ops (200,
    not 404) for an already-destroyed instance -- a 404 here only means
    this exact instance_id was never known to it at all, which is still
    fine to treat as "already gone"."""
    with _client() as client:
        resp = _request(client, "DELETE", f"/instances/{instance_id}")
        if resp.status_code == 404:
            return
        _raise_for_error(resp)


def list_boxes() -> list[dict]:
    with _client() as client:
        resp = _request(client, "GET", "/boxes")
        _raise_for_error(resp)
        return resp.json()


def upload_box(spec_json: str, tarball: bytes) -> dict:
    """Admin-only custom box upload -- a real `docker build` on the
    orchestrator host, can take a while, hence the longer timeout than
    every other call in this module. `spec_json` is forwarded as-is
    (already a JSON string from the admin's own form submission) -- the
    orchestrator's own UploadBoxSpec does all the real validation, no
    need to parse/re-serialize it here too."""
    with httpx.Client(base_url=config.ORCHESTRATOR_URL, headers=_headers(), timeout=300.0) as client:
        resp = _request(
            client, "POST", "/boxes",
            data={"spec": spec_json},
            files={"context": ("context.tar", tarball, "application/x-tar")},
        )
        _raise_for_error(resp)
        return resp.json()
