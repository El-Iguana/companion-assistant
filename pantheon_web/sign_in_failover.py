"""A failed password sign-in goes back to the sign-in page, not to a page of JSON.

pytincture's login form posts to ``/{application}/auth/user``. When that fails it answers with
JSON (``{"detail": "Invalid email or password"}``), and since the form is a plain HTML POST the
browser just shows that JSON. This middleware sits in front of pytincture and turns any failure
there into a 303 back to ``/{application}/login?e=<reason>``, and puts that reason on the form as a
message. pytincture itself is untouched.

The failures it covers, from pytincture 1.1:

- 401: wrong name or password (``bad``)
- 403: the form's one-time token expired or failed the origin check (``expired``), the
  app's authenticator refused a disabled account (``off``), or anything else (``error``)
- 429: too many attempts (``wait``)
- 503: sign-in busy, timed out or out of reach (``down``)
- anything else, an unhandled error included (``error``)

Only a browser's form post is redirected (its ``Accept`` names ``text/html``); a script or API
client still gets pytincture's status and JSON. A successful sign-in passes through untouched, and
any cookie the failed response set (the session, with its one-time token used up) is kept. The message on the page is picked from a fixed list
by key, so nothing from the URL is ever echoed into the page.

The same file is copied into each pytincture app that has password sign-in (Jotunheim Press and
El Iguana); keep the copies identical. Add it with ``application.add_middleware(SignInFailover)``.
"""
from __future__ import annotations

import html
import json
import logging
from urllib.parse import parse_qs

logger = logging.getLogger("sign_in_failover")

SIGN_IN_PATH = "/auth/user"
LOGIN_PATH = "/login"

MESSAGES = {
    "bad": "That name and password don't match an account.",
    "off": "This account is disabled. Ask an admin.",
    "expired": "The sign-in form had expired. Please try again.",
    "wait": "Too many attempts. Wait a minute and try again.",
    "down": "Sign-in can't be reached right now. Try again in a moment.",
    "error": "Sign-in didn't work. Please try again.",
}

# Where the message goes: just before pytincture's password form.
ANCHOR = b'<form method="post" action="auth/user">'

_ERROR_STYLE = "color:#b3261e;margin:0 0 12px;font-size:14px;"
_NOTICE_STYLE = "color:#1e6b34;margin:0 0 12px;font-size:14px;"


def reason_for(status: int, body: bytes) -> str:
    """The ``?e=`` key for a failed sign-in response."""
    if status == 401:
        return "bad"
    if status == 403:
        try:
            detail = str(json.loads(body or b"{}").get("detail") or "")
        except (ValueError, AttributeError):
            detail = ""
        detail = detail.lower()
        if "disabled" in detail:
            return "off"
        if any(word in detail for word in ("csrf", "origin validation", "fetch metadata")):
            return "expired"
        return "error"
    if status == 429:
        return "wait"
    if status in (502, 503, 504):
        return "down"
    return "error"


def add_message(page: bytes, key: str, messages: dict, notices: dict) -> bytes:
    """The login page with the message for ``key`` on it, or unchanged for an unknown key."""
    if key in messages:
        text, cls, style = messages[key], "login-error", _ERROR_STYLE
    elif key in notices:
        text, cls, style = notices[key], "login-notice", _NOTICE_STYLE
    else:
        return page
    tag = f'<p class="{cls}" role="alert" style="{style}">{html.escape(text, quote=False)}</p>'.encode()
    if ANCHOR in page:
        return page.replace(ANCHOR, tag + ANCHOR, 1)
    logger.warning("login page has no password form to put the message by; is user login on?")
    return page


class SignInFailover:
    """ASGI middleware: failed ``POST …/auth/user`` → 303 to ``…/login?e=…``; the login page shows why.

    ``notices`` adds non-error messages an app sends to the login page itself (npc_maker's
    ``?e=made`` after signing up, for one).
    """

    def __init__(self, app, notices: dict | None = None) -> None:
        self.app = app
        self.messages = dict(MESSAGES)
        self.notices = dict(notices or {})

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = scope.get("path", "")
        if scope.get("method") == "POST" and path.endswith(SIGN_IN_PATH) and self._from_browser(scope):
            await self._sign_in(scope, receive, send, path)
        elif scope.get("method") == "GET" and path.endswith(LOGIN_PATH) and self._key(scope):
            await self._login_page(scope, receive, send)
        else:
            await self.app(scope, receive, send)

    @staticmethod
    def _from_browser(scope) -> bool:
        return any(k.lower() == b"accept" and b"text/html" in v.lower() for k, v in scope.get("headers", []))

    @staticmethod
    def _key(scope) -> str:
        query = (scope.get("query_string") or b"").decode("latin-1")
        return (parse_qs(query).get("e") or [""])[0]

    async def _sign_in(self, scope, receive, send, path: str) -> None:
        failed: dict | None = None
        body: list[bytes] = []
        started = False

        async def capture(message) -> None:
            nonlocal failed, started
            if message["type"] == "http.response.start":
                if message["status"] >= 400:
                    failed = message
                    return
                started = True
                await send(message)
            elif failed is not None:
                body.append(message.get("body", b""))
            else:
                await send(message)

        try:
            await self.app(scope, receive, capture)
        except Exception:
            if started:
                raise
            logger.exception("sign-in raised; sending the browser back to the form")
            failed, body = {"status": 500}, []
        if failed is None:
            return
        reason = reason_for(failed["status"], b"".join(body))
        cookies = [(k, v) for k, v in failed.get("headers", []) if k.lower() == b"set-cookie"]
        location = path[: -len(SIGN_IN_PATH)] + LOGIN_PATH + "?e=" + reason
        await send({
            "type": "http.response.start",
            "status": 303,
            "headers": [
                (b"location", location.encode("latin-1")),
                (b"content-length", b"0"),
                (b"cache-control", b"no-store"),
                *cookies,
            ],
        })
        await send({"type": "http.response.body", "body": b"", "more_body": False})

    async def _login_page(self, scope, receive, send) -> None:
        start: dict | None = None
        chunks: list[bytes] = []

        async def capture(message) -> None:
            nonlocal start
            if message["type"] == "http.response.start":
                start = message
            elif message["type"] == "http.response.body":
                chunks.append(message.get("body", b""))

        await self.app(scope, receive, capture)
        if start is None:
            return
        headers = list(start.get("headers", []))
        page = b"".join(chunks)
        is_html = any(k.lower() == b"content-type" and b"text/html" in v for k, v in headers)
        if start["status"] == 200 and is_html:
            page = add_message(page, self._key(scope), self.messages, self.notices)
            # The message changes the length; a stale Content-Length cuts the page short.
            headers = [(k, v) for k, v in headers if k.lower() != b"content-length"]
            headers.append((b"content-length", str(len(page)).encode()))
        await send({**start, "headers": headers})
        await send({"type": "http.response.body", "body": page, "more_body": False})
