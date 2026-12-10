"""sign_in_failover.py on a stand-in for pytincture: a failed sign-in comes back to the form, never to JSON.

    .venv/bin/python -m pytest -q tests/test_sign_in_failover.py
"""
from __future__ import annotations

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient

from pantheon_web.sign_in_failover import MESSAGES, SignInFailover

FORM = '<html><body><h2>Welcome</h2><form method="post" action="auth/user"><input name="email"></form></body></html>'


def _client(outcome, notices=None):
    app = FastAPI()

    @app.get("/shop/login", response_class=HTMLResponse)
    def login():
        return FORM

    @app.post("/shop/auth/user")
    def sign_in():
        if isinstance(outcome, Exception):
            raise outcome
        if outcome >= 400:
            raise HTTPException(outcome, detail={401: "Invalid email or password",
                                                 403: "Login CSRF validation failed"}.get(outcome, "x"))
        return {"ok": True}

    app.add_middleware(SignInFailover, notices=notices)
    return TestClient(app, follow_redirects=False, raise_server_exceptions=False)


@pytest.mark.parametrize("status, key", [(401, "bad"), (403, "expired"), (415, "error"), (429, "wait"),
                                         (503, "down"), (500, "error")])
def test_a_failure_goes_back_to_the_form_with_the_reason(status, key):
    c = _client(status)
    r = c.post("/shop/auth/user", data={"email": "a", "password": "b"})
    assert r.status_code == 303 and r.headers["location"] == f"/shop/login?e={key}"
    assert r.content == b"" and "application/json" not in r.headers.get("content-type", "")
    page = c.get(r.headers["location"])
    assert page.status_code == 200 and MESSAGES[key] in page.text
    assert page.text.index(MESSAGES[key]) < page.text.index('action="auth/user"')
    assert int(page.headers["content-length"]) == len(page.content)


def test_a_disabled_account_says_so():
    app = FastAPI()

    @app.post("/shop/auth/user")
    def sign_in():
        raise HTTPException(403, "This account is disabled")

    app.add_middleware(SignInFailover)
    r = TestClient(app, follow_redirects=False).post("/shop/auth/user", data={})
    assert r.headers["location"] == "/shop/login?e=off"


def test_an_error_raised_while_signing_in_still_lands_on_the_form():
    r = _client(RuntimeError("database down")).post("/shop/auth/user", data={})
    assert r.status_code == 303 and r.headers["location"] == "/shop/login?e=error"


def test_a_successful_sign_in_passes_through():
    r = _client(200).post("/shop/auth/user", data={})
    assert r.status_code == 200 and r.json() == {"ok": True}


def test_the_page_shows_only_known_messages():
    c = _client(401, notices={"made": "Your account is ready."})
    assert c.get("/shop/login").text == FORM
    assert c.get("/shop/login?e=<script>alert(1)</script>").text == FORM
    made = c.get("/shop/login?e=made").text
    assert "Your account is ready." in made and "login-notice" in made
