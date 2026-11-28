"""The library watcher (#149): new music in Orpheus gets a tempo without anyone playing it."""
from __future__ import annotations

import asyncio
import time

import pytest

from services.skills import music_catalog, music_tempo as mt, music_watch as mw
from services.skills import orpheus_media as om


def _libraries(changed_at="2026-11-28T15:00:00Z", tracks=942, kind="music"):
    lib = {"id": 3, "name": "Music", "kind": kind, "items": {"album": 60, "track": tracks}}
    if changed_at is not ...:
        lib["changed_at"] = changed_at
    return {"libraries": [lib, {"id": 1, "name": "Movies", "kind": "movie", "items": {"movie": 9},
                                "changed_at": "2026-11-01T00:00:00Z"}]}


@pytest.fixture
def orpheus(tmp_path, monkeypatch):
    """A paired library whose Orpheus answers /api/v1/libraries with ``state['libs']``, and
    whose builds are counted instead of run."""
    om.save(tmp_path, {"url": "http://o", "token": "t", "device_id": "d"})
    state = {"libs": _libraries(), "builds": [], "refreshes": 0, "down": False}

    async def request(method, url, token="", **kw):
        if state["down"]:
            raise om.OrpheusError("SERVER_UNREACHABLE", "down")
        assert url == "http://o/api/v1/libraries"
        return state["libs"]

    async def build(root, st, fresh_catalog=False):
        state["builds"].append(fresh_catalog)
        return {"tracks": {}}
    monkeypatch.setattr(om, "_request", request)
    monkeypatch.setattr(mt, "build", build)
    monkeypatch.setattr(mt, "refresh_soon", lambda root, st: state.__setitem__("refreshes", state["refreshes"] + 1))
    return state


def test_a_change_in_orpheus_rebuilds_the_catalog_and_measures_once(tmp_path, orpheus):
    assert asyncio.run(mw.check(tmp_path)) == "built"                  # never seen: build
    assert orpheus["builds"] == [True]                                 # the catalog rebuilt first
    assert asyncio.run(mw.check(tmp_path)) == "unchanged"
    orpheus["libs"] = _libraries(changed_at="2026-11-28T16:00:00Z")    # an album was added
    assert asyncio.run(mw.check(tmp_path)) == "built"
    orpheus["libs"] = _libraries(changed_at="2026-11-28T16:00:00Z", tracks=930)   # one removed
    assert asyncio.run(mw.check(tmp_path)) == "built"
    assert asyncio.run(mw.check(tmp_path)) == "unchanged"
    assert len(orpheus["builds"]) == 3


def test_the_first_look_after_a_start_always_builds(tmp_path, orpheus):
    asyncio.run(mw.check(tmp_path))
    assert asyncio.run(mw.check(tmp_path, first=True)) == "built"      # music added while it was down
    assert len(orpheus["builds"]) == 2


def test_only_music_libraries_count(tmp_path, orpheus):
    asyncio.run(mw.check(tmp_path))
    orpheus["libs"]["libraries"][1]["changed_at"] = "2026-11-28T17:00:00Z"   # a new film
    assert asyncio.run(mw.check(tmp_path)) == "unchanged"


def test_an_older_orpheus_falls_back_to_the_timer(tmp_path, orpheus):
    orpheus["libs"] = _libraries(changed_at=...)
    assert asyncio.run(mw.check(tmp_path)) == "fallback"
    assert orpheus["builds"] == [] and orpheus["refreshes"] == 1


def test_a_failed_look_or_build_is_tried_again(tmp_path, orpheus, monkeypatch):
    orpheus["down"] = True
    assert asyncio.run(mw.check(tmp_path)) == "unreachable"
    orpheus["down"] = False

    async def broken(root, st, fresh_catalog=False):
        raise om.OrpheusError("SERVER_UNREACHABLE", "went away")
    monkeypatch.setattr(mt, "build", broken)
    with pytest.raises(om.OrpheusError):
        asyncio.run(mw.check(tmp_path))
    assert mw._seen(tmp_path) is None                                  # not marked seen
    monkeypatch.setattr(mt, "build", lambda root, st, fresh_catalog=False: asyncio.sleep(0, {"tracks": {}}))
    assert asyncio.run(mw.check(tmp_path)) == "built"


def test_a_build_already_running_is_left_alone(tmp_path, orpheus):
    mt._building.add(str(tmp_path))
    try:
        assert asyncio.run(mw.check(tmp_path)) == "busy"
        assert orpheus["builds"] == [] and mw._seen(tmp_path) is None
    finally:
        mt._building.discard(str(tmp_path))


def test_an_unpaired_library_is_skipped(tmp_path):
    assert asyncio.run(mw.check(tmp_path)) == "unpaired"


# --- the tempo build reads a fresh catalog (#149) --------------------------------------------

def _albums(tmp_path, monkeypatch, built_at):
    """A catalog saved at ``built_at`` holding album 1; Orpheus has albums 1 and 2 now."""
    music_catalog._save(tmp_path, {"built_at": built_at, "albums": [{"id": 1, "title": "Old", "spoken": False}]})
    rebuilt = []

    async def catalog_build(root, st):
        rebuilt.append(1)
        cat = {"built_at": time.time(), "albums": [{"id": 1, "title": "Old", "spoken": False},
                                                   {"id": 2, "title": "New", "spoken": False}]}
        music_catalog._save(root, cat)
        return cat

    async def expand(base, token, *, item_id=None, playlist_id=""):
        return [{"id": item_id * 10, "identity_key": f"track:k{item_id}"}]

    async def fetch(st, item_id):
        return None
    monkeypatch.setattr(music_catalog, "build", catalog_build)
    monkeypatch.setattr(om, "expand", expand)
    monkeypatch.setattr(mt, "_fetch", fetch)
    return rebuilt


def test_a_stale_catalog_is_rebuilt_before_measuring(tmp_path, monkeypatch):
    rebuilt = _albums(tmp_path, monkeypatch, built_at=time.time() - music_catalog.MAX_AGE_S - 1)
    out = asyncio.run(mt.build(tmp_path, {"url": "http://o", "token": "t"}))
    assert rebuilt == [1] and set(out["ids"]) == {"10", "20"}          # the new album's track is in


def test_a_fresh_catalog_is_used_unless_asked(tmp_path, monkeypatch):
    rebuilt = _albums(tmp_path, monkeypatch, built_at=time.time())
    out = asyncio.run(mt.build(tmp_path, {"url": "http://o", "token": "t"}))
    assert rebuilt == [] and set(out["ids"]) == {"10"}
    out = asyncio.run(mt.build(tmp_path, {"url": "http://o", "token": "t"}, fresh_catalog=True))
    assert rebuilt == [1] and set(out["ids"]) == {"10", "20"}


def test_the_old_catalog_serves_when_orpheus_cant_list_albums(tmp_path, monkeypatch):
    _albums(tmp_path, monkeypatch, built_at=time.time() - music_catalog.MAX_AGE_S - 1)

    async def down(root, st):
        raise om.OrpheusError("SERVER_UNREACHABLE", "down")
    monkeypatch.setattr(music_catalog, "build", down)
    out = asyncio.run(mt.build(tmp_path, {"url": "http://o", "token": "t"}))
    assert set(out["ids"]) == {"10"}
