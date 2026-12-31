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
    # Every Coreburn box's flag 2 is binary-patched into its compiled
    # challenge binary at a fixed-size placeholder ("HLC{XXXXXXXXXX}",
    # exactly 15 bytes) -- a raw byte-for-byte replace in the deployed
    # ELF, which corrupts the binary if the replacement isn't the same
    # length. Each box's own entrypoint.sh hardcodes "HLC" for that one
    # flag regardless of the game's configurable flag_prefix; mirror
    # that override here so a real submission for it still validates
    # under a non-default prefix instead of being rejected as wrong.
    if box_id.startswith("coreburn-") and flag_number == 2:
        prefix = "HLC"
    digest = hmac.new(team_secret.encode(), f"{box_id}:{flag_number}".encode(), hashlib.sha256).hexdigest()
    return f"{prefix}{{{digest[:10]}}}"
