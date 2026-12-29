"""Independent reimplementation of every box's own flag-derivation
scheme -- HMAC-SHA256(team_secret, f"{box_id}:{flag_number}")[:10],
wrapped in <prefix>{...}. The orchestrator never computes or stores
flags; this platform is what verifies a player's submission, so it must
derive the same value independently from the team's own team_secret
rather than asking the orchestrator (which has no verification endpoint
at all). The prefix is per-game (Game.flag_prefix), not per-box -- the
HMAC input itself never includes it, so changing a game's prefix never
invalidates an already-recorded Solve, only what a player must type."""
import hashlib
import hmac


def expected_flag(prefix: str, box_id: str, team_secret: str, flag_number: int) -> str:
    digest = hmac.new(team_secret.encode(), f"{box_id}:{flag_number}".encode(), hashlib.sha256).hexdigest()
    return f"{prefix}{{{digest[:10]}}}"
