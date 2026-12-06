"""Where the files the user brings live: ``<root>/companion-assistant/{models,dance}/``.

The JotunheimPress user data root (jp-parent ``docs/design-user-data-root.md``): every app
keeps what the user makes or brings under one folder, ``~/jotunheimPress/<repo>/``. For
Cantinero that is the 3D models they import and the dance clips they add
(USER_DATA_ROOT_PLAN.md). Accounts, characters, sessions, memory and settings stay in
``data/``: they are per-account records behind a login. The bundled models and clips stay
seeded in ``data/`` too, so nothing here is created at start.

Order: ``JOTUNHEIM_USER_ROOT`` (the stack and ``run-podman.sh`` set it), else
``~/jotunheimPress`` on a host. In a container with neither (compose, an older start script)
the default would sit inside the container and vanish on the next rebuild, so there is no
user folder and everything stays in ``data/`` as before. Resolved on every call; nothing in
this module creates or deletes anything.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path

APP = "companion-assistant"

log = logging.getLogger(__name__)
_warned = False


def _in_container() -> bool:
    return Path("/run/.containerenv").exists() or Path("/.dockerenv").exists()


def root() -> Path | None:
    """The user data root, or None when there is none to use (a container without one)."""
    v = os.environ.get("JOTUNHEIM_USER_ROOT", "").strip()
    if v:
        return Path(v).expanduser()
    if _in_container():
        global _warned
        if not _warned:
            _warned = True
            log.warning("JOTUNHEIM_USER_ROOT is not set in this container: "
                        "imported models and dance clips stay in data/")
        return None
    return Path.home() / "jotunheimPress"


def _sub(name: str) -> Path | None:
    r = root()
    return r / APP / name if r is not None else None


def models_dir() -> Path | None:
    """Imported 3D models. Not created; None means data/vrm/ holds them."""
    return _sub("models")


def dance_dir() -> Path | None:
    """Dance clips the user added. Not created; None means data/dance/ holds them."""
    return _sub("dance")
