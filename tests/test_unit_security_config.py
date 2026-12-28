"""Fail-closed unit tests for app.config (no live server needed).

Each case imports app.config in a fresh subprocess with a controlled
environment (PLATFORM_SESSION_SECRET/APP_ENV stripped from the inherited
env), mirroring how the server would actually fail to start.
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_STRIPPED = ("PLATFORM_SESSION_SECRET", "APP_ENV")


def _run(env_updates, code="import app.config"):
    env = {k: v for k, v in os.environ.items() if k not in _STRIPPED}
    env.update(env_updates)
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def _assert_fails_closed(result):
    assert result.returncode != 0, result.stdout
    assert "RuntimeError" in result.stderr


def _assert_ok(result):
    assert result.returncode == 0, result.stderr


def test_production_without_secret_fails_closed():
    _assert_fails_closed(_run({"APP_ENV": "production"}))


def test_production_with_secret_ok():
    _assert_ok(_run({
        "APP_ENV": "production",
        "PLATFORM_SESSION_SECRET": "test-session-secret",
    }))


def test_development_without_secret_ok():
    _assert_ok(_run({"APP_ENV": "development"}))


def test_production_capitalized_without_secret_fails_closed():
    _assert_fails_closed(_run({"APP_ENV": "Production"}))


def test_prod_alias_with_secret_normalizes_to_production():
    result = _run(
        {"APP_ENV": "prod", "PLATFORM_SESSION_SECRET": "test-session-secret"},
        code="import app.config; print(app.config.APP_ENV)",
    )
    _assert_ok(result)
    assert result.stdout.strip() == "production"


def test_dev_alias_without_secret_normalizes_to_development():
    result = _run(
        {"APP_ENV": "dev"},
        code="import app.config; print(app.config.APP_ENV)",
    )
    _assert_ok(result)
    assert result.stdout.strip() == "development"
