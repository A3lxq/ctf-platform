---
name: bug-hunt
description: Live-site bug-hunting methodology for ctf-platform/ctf-orchestrator -- disposable test stacks, a dedicated never-poked pytest server, Playwright dialog/timing gotchas specific to this Alpine.js/htmx no-build-step frontend, and the reproduce-before-fix discipline this project has used repeatedly. Use this whenever asked to "hunt for bugs," "find bugs," "test the live site," or "keep bug hunting" on ctf-platform or ctf-orchestrator -- including a bare "keep going"/"another round" that continues that same standing task. Also consult it before fixing a bug found by other means (code review, a user report) in either repo, since the verification/fix/push discipline below still applies.
---

# Bug-hunt methodology

This project (`ctf-platform` + its sibling `ctf-orchestrator`) is tested by actually
reproducing failures against a running stack, not by reading code and guessing. Every
bug this methodology has ever found was confirmed live first -- via Playwright against
a real browser, or a direct HTTP call -- then root-caused by reading the actual code,
then fixed, then re-verified against the same reproduction. **Never report or fix
something you haven't reproduced.** A plausible-looking bug that doesn't actually
reproduce is a false lead, and this codebase already has a documented case (the admin
team-disable toggle) where what looked like a broken feature was actually a gap in the
test script itself (a missing dialog handler), not a real bug.

## Why a dedicated test stack, and why it has to be disposable

Never run anything exploratory against the real production stack (the systemd-managed
`ctf-orchestrator`/`ctf-platform` bound to the real Tailscale IP) unless the task is
specifically to verify a fix *against* production. Everything else -- reproducing a
bug, trying a fix, poking around a new feature -- happens on a disposable stack you
spin up yourself:

- Use `$CLAUDE_JOB_DIR/tmp` for every scratch SQLite DB. `/tmp` itself is read-only for
  SQLite writes in this sandbox (`sqlite3.OperationalError: attempt to write a readonly
  database`, despite correct file permissions) -- this has wasted real time before, so
  don't rediscover it.
- Pick fresh, unused ports for each disposable orchestrator+platform pair.
- Kill background processes by **exact PID**, not `pkill -f <pattern>` -- pattern
  matching has repeatedly failed to kill target uvicorn processes here, leaving a
  stale process silently absorbing connections while a "fresh" one fails to bind.
  `ps aux | grep <port>` to find the PID, then `kill -9 <pid>`.

Separately, keep **one dedicated pytest-only server** up at a fixed port (this project
settled on `127.0.0.1:9204` for `ctf-platform`, paired with an orchestrator at
`127.0.0.1:9103`) that manual Playwright exploration *never* touches. Running the full
suite against a server you're also manually poking causes real cross-contamination --
shared global state (an event name, a game's running/ended status) gets mutated by
whichever side runs second, breaking the other. If that dedicated server isn't already
running, start one; if it's running stale code (you changed a `.py` file), restart it
-- this project's uvicorn processes do **not** run with `--reload`, so a code change
needs an explicit restart to take effect, even on a server you already had running.

## Playwright gotchas specific to this frontend

This app has no build step -- server-rendered Jinja2 + htmx + Alpine.js, straight from
`app/templates/` and `app/static/`. Two things that cost real debugging time before:

- **Register a dialog handler before you click anything that might `confirm()`.**
  Playwright's sync API silently auto-dismisses an unhandled JS dialog by default --
  the click appears to do nothing, which looks exactly like "the feature is broken"
  until you notice there's no `page.on("dialog", lambda d: d.accept())` registered.
  Always add it before the click, not after you're confused why nothing happened.
- **Wait on a real signal, not just `networkidle`, before touching Alpine-rendered
  content.** Several views fetch their own data after the initial page load (Alpine's
  `init()` firing a `fetch()`), so `wait_for_load_state("networkidle")` alone can race
  ahead of the DOM actually reflecting that data. Use `page.wait_for_selector(...)` or
  `page.wait_for_url(...)` for the specific thing you're about to interact with.

## The fix-and-ship loop, once a bug is confirmed

1. Reproduce it live first. Take a screenshot or capture the console/network error --
   this is your evidence, and what you'll re-check against once the fix lands.
2. Root-cause it by reading the actual code path, not just the symptom. This codebase's
   own comments model the right depth: explain the non-obvious *why* a bug happens
   (a race, a silent fallback, a mismatched assumption between two files), not what the
   code visibly does.
3. Apply a minimal, targeted fix in that same voice -- a short comment on the *why*
   only where it'd otherwise be non-obvious to the next reader, not a narration of the
   diff.
4. Re-run the exact reproduction from step 1 and confirm the symptom is actually gone.
5. Run the full existing pytest suite against the dedicated server (see above) before
   considering the fix done -- a fix that passes its own new check but breaks an
   existing one isn't a fix.
6. Commit with a message that states the root cause, not just the symptom, ending in:
   `Co-Authored-By: Claude Sonnet 5 <noreply@anthropic.com>`
   Then push.

## One more thing before calling a fix "live"

A change to a `.html` template or a `.css`/`.js` static file in `ctf-platform` is live
on the real site the instant it's pushed -- this checkout is the actual systemd
service's working directory, and Jinja2 templates are read fresh per request with no
restart needed. **A change to any `.py` file in either repo is not** -- routes,
services, schemas, models, all need the relevant systemd service restarted to take
effect, in `ctf-platform` just as much as in `ctf-orchestrator`. This project's
maintainer does not have passwordless sudo here, so request the restart from them
(the `!` prefix convention runs a shell command in their own session) rather than
trying it yourself -- and then verify it actually happened
(`systemctl show -p ActiveEnterTimestamp,MainPID <service>`) instead of trusting "done"
at face value; a partially-run restart command has happened before.

## Covering new ground each round

This is a standing, open-ended task across many rounds, not a one-shot pass. Before
diving in, check the conversation/task state for what's already been swept clean this
session -- re-testing the same confirmed-fine area wastes a round. If nothing's tracked
yet, treat every surface as fair game: player-facing pages (challenges, scoreboard,
registration, login), admin pages (games/challenges/teams/boxes/instances/settings),
the instance lifecycle (start/renew/stop, including the orchestrator side), and
anything recently changed or recently shipped -- a brand-new feature with only
API-level test coverage and no real browser click-through is a good place to look.
