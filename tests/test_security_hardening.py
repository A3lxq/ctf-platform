"""Burp Suite remediation verification (SECURITY_FIXES.md). Real HTTP
against a running ctf-platform -- same philosophy as every other test
file in this project. Requires PLATFORM_TEST_URL (default
http://127.0.0.1:9200) to already be running.

APP_ENV is baked into the running server at import time, so this file
can't flip modes itself -- it probes /openapi.json once to detect which
mode the live server is actually in and asserts the behavior that mode
promises. Run the suite once against a server started with
APP_ENV=development and once against APP_ENV=production to cover both
branches (see SECURITY_FIXES.md Section 7).
"""
import os

import pytest
import requests

BASE_URL = os.environ.get("PLATFORM_TEST_URL", "http://127.0.0.1:9200")
ADMIN_USERNAME = os.environ.get("PLATFORM_ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.environ.get("PLATFORM_ADMIN_PASSWORD", "testpass123")


@pytest.fixture(scope="module")
def is_production():
    return requests.get(f"{BASE_URL}/openapi.json").status_code == 404


def test_docs_and_openapi_gated_by_app_env(is_production):
    docs = requests.get(f"{BASE_URL}/docs")
    redoc = requests.get(f"{BASE_URL}/redoc")
    openapi = requests.get(f"{BASE_URL}/openapi.json")
    expected = 404 if is_production else 200
    assert docs.status_code == expected, docs.text
    assert redoc.status_code == expected, redoc.text
    assert openapi.status_code == expected, openapi.text


def test_login_cookie_secure_flag_matches_app_env(is_production):
    r = requests.post(f"{BASE_URL}/api/auth/admin/login", json={"username": ADMIN_USERNAME, "password": ADMIN_PASSWORD})
    assert r.status_code == 200, r.text
    set_cookie = r.headers.get("set-cookie", "")
    has_secure = "secure" in set_cookie.lower()
    assert has_secure == is_production, f"Set-Cookie was {set_cookie!r}"
    # HttpOnly is unconditional (Starlette hardcodes it) regardless of mode.
    assert "httponly" in set_cookie.lower()


def test_hsts_header_matches_app_env(is_production):
    r = requests.get(f"{BASE_URL}/")
    hsts = r.headers.get("strict-transport-security")
    if is_production:
        assert hsts == "max-age=31536000; includeSubDomains"
    else:
        assert hsts is None


def test_security_headers_present_on_pages_errors_and_static():
    paths = ["/", "/login", "/register", "/this-path-does-not-exist-404"]
    for path in paths:
        r = requests.get(f"{BASE_URL}{path}")
        assert r.headers.get("content-security-policy") == "frame-ancestors 'none'", path
        assert r.headers.get("x-frame-options") == "DENY", path
        assert r.headers.get("x-content-type-options") == "nosniff", path
        assert r.headers.get("referrer-policy") == "strict-origin-when-cross-origin", path
        assert r.headers.get("permissions-policy") == "geolocation=(), microphone=(), camera=()", path

    static = requests.get(f"{BASE_URL}/static/style.css")
    assert static.status_code == 200, static.text
    assert static.headers.get("x-frame-options") == "DENY"
    assert static.headers.get("x-content-type-options") == "nosniff"
