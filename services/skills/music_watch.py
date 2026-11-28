"""New music gets a tempo as soon as Orpheus has it (#149; plan: docs/tempo.md).

Every ``WATCH_S`` the server asks each paired library's Orpheus for its libraries
(``GET /api/v1/libraries``). A music library's ``changed_at`` (El-Iguana/orpheus#38: the last
time an item in it was added or changed) and its track count are its signature. When the
signatures differ from the last ones seen, the album catalog is rebuilt (Fortuna's spoken-word
check runs only for new albums) and the tempo build measures the tracks it has no entry for.
The signatures are saved only after that worked, so a failed build is tried again next time.

An Orpheus from before ``changed_at`` falls back to the 6 h timer (``music_tempo.refresh_soon``).
The first look after a start always builds once: that is what catches music added while the
server was down (25 tracks on amd-halo, 2026-11-28).

Never an error: Orpheus down, unpaired, or a build that fails is logged and left for the next
look. A play never waits for any of it.
"""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path

from services.skills import music_catalog, music_tempo
from services.skills import orpheus_media as om

FILE = "music_watch.json"
WATCH_S = 300.0
FIRST_LOOK_S = 20.0              # after start-up, once the server is up
_task: asyncio.Task | None = None


def signature(libraries: list[dict]) -> list[list] | None:
    """The music libraries' (id, changed_at, tracks), or None when this Orpheus doesn't say
    when a library changed (older than orpheus#38)."""
    music = [lib for lib in libraries if lib.get("kind") == "music"]
    if any("changed_at" not in lib for lib in music):
        return None
    return sorted([int(lib["id"]), lib.get("changed_at"), int((lib.get("items") or {}).get("track") or 0)]
                  for lib in music)


def _seen(root: Path) -> list | None:
    try:
        return json.loads((Path(root) / FILE).read_text(encoding="utf-8")).get("seen")
    except (OSError, ValueError, AttributeError):
        return None


def _save_seen(root: Path, seen: list) -> None:
    p = Path(root) / FILE
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps({"seen": seen}), encoding="utf-8")
    tmp.replace(p)


async def check(root: Path, first: bool = False) -> str:
    """One look at one library's Orpheus. Says what it did (for the log and the tests):
    ``unpaired``, ``unreachable``, ``fallback``, ``unchanged``, ``busy`` or ``built``."""
    st = om.load(root)
    if not om.paired(st):
        return "unpaired"
    try:
        libs = (await om._request("GET", f"{st['url']}/api/v1/libraries", token=st["token"])).get("libraries") or []
    except om.OrpheusError:
        return "unreachable"
    sig = signature(libs)
    if sig is None:
        music_tempo.refresh_soon(root, st)
        return "fallback"
    if sig == _seen(root) and not first:
        return "unchanged"
    out = await music_tempo.build_now(root, st, fresh_catalog=True)
    if out is None:
        return "busy"                                     # a build is already running; look again later
    _save_seen(root, sig)
    return "built"


def _roots() -> list[Path]:
    import main

    out = []
    for user in main._all_users():
        root = main._user_root(user.id)
        if om.paired(om.load(root)):
            out.append(root)
    return out


async def _loop() -> None:
    await asyncio.sleep(FIRST_LOOK_S)
    first = True
    while True:
        for root in _roots():
            try:
                did = await check(root, first=first)
            except Exception as e:                        # noqa: BLE001 — never an error
                did = f"failed: {e!r}"
            if did not in ("unchanged", "unpaired"):
                print(f"[music] watch {root.name}: {did}", flush=True)
        first = False
        await asyncio.sleep(WATCH_S)


def start() -> None:
    """Called from service.py's lifespan. ``MUSIC_WATCH=off`` turns it off."""
    global _task
    if os.environ.get("MUSIC_WATCH", "").lower() in ("off", "0", "false") or (_task and not _task.done()):
        return
    _task = asyncio.get_running_loop().create_task(_loop())


def stop() -> None:
    if _task and not _task.done():
        _task.cancel()
