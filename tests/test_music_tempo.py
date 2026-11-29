"""#114: each music track's BPM, known ahead of time; never for spoken word."""
from __future__ import annotations

import asyncio
import io

import numpy as np
import pytest
import soundfile as sf

from services.skills import music_catalog, music_tempo as mt
from services.skills import orpheus_media as om

_REAL_REFRESH_SOON = mt.refresh_soon                 # conftest stubs it out for every test
_REAL_MEASURE_FIRST_SOON = mt.measure_first_soon      # this one too (#150)

SR = 22050


def _clicks(bpm: float, seconds: float = 40.0, sr: int = SR) -> bytes:
    """A drum-like click track at ``bpm`` as WAV bytes: a short decaying noise burst per beat,
    a quieter one on the off-beat, over faint noise."""
    rng = np.random.default_rng(7)
    x = rng.normal(0, 0.01, int(seconds * sr)).astype("float32")
    burst = (rng.normal(0, 1, int(0.03 * sr)) * np.exp(-np.linspace(0, 8, int(0.03 * sr)))).astype("float32")
    period = 60.0 / bpm
    t = 0.0
    n = len(burst)
    while t + period < seconds:
        i, j = int(t * sr), int((t + period / 2) * sr)
        x[i:i + n] += 0.8 * burst
        x[j:j + n] += 0.25 * burst
        t += period
    buf = io.BytesIO()
    sf.write(buf, x, sr, format="WAV")
    return buf.getvalue()


@pytest.mark.parametrize("bpm", [78, 90, 100, 120, 128])
def test_estimate_finds_the_tempo(bpm):
    got = mt.estimate(_clicks(bpm))
    assert got is not None and abs(got - bpm) <= 2.5, got


def test_a_fast_click_track_may_read_at_half_time():
    # A bare click track is as much 72.5 as 145; real songs say more (#124). Half time still
    # lands on the beats: every other one.
    got = mt.estimate(_clicks(145))
    assert min(abs(got - 145), abs(got - 72.5)) <= 2.5, got


def test_only_extreme_readings_are_halved_or_doubled():
    # The first version folded into 80-160: "Cry Freedom" (slow, ~76) became 156 (#124).
    assert mt.fold(70) == 70 and mt.fold(76) == 76 and mt.fold(200) == 200 and mt.fold(156) == 156
    assert mt.fold(40) == 80 and mt.fold(30) == 60 and mt.fold(280) == 140 and mt.fold(250) == 125
    assert mt.fold(0) is None and mt.fold(None) is None


def test_the_beats_land_on_the_clicks():
    got = mt.analyse(_clicks(100, seconds=30))
    beats = np.array(got["beats"])
    period = 60 / 100
    assert abs(got["bpm"] - 100) <= 1.5 and len(beats) >= 45
    off = (beats / period) % 1                                 # the clicks are at 0, period, ...
    assert np.all(np.minimum(off, 1 - off) * period < 0.04)    # within 40 ms of a click


def test_a_slow_song_keeps_its_slow_beat():
    got = mt.analyse(_clicks(76, seconds=40))
    assert abs(got["bpm"] - 76) <= 1.5


def test_too_short_or_silent_has_no_tempo():
    assert mt.estimate(_clicks(120, seconds=5)) is None
    buf = io.BytesIO()
    sf.write(buf, np.zeros(SR * 30, dtype="float32"), SR, format="WAV")
    assert mt.estimate(buf.getvalue()) is None
    assert mt.measure(b"not audio at all")["bpm"] is None


def test_a_bpm_tag_wins_over_measuring(tmp_path):
    from mutagen.flac import FLAC

    x, sr = sf.read(io.BytesIO(_clicks(120)), dtype="float32")
    path = tmp_path / "t.flac"
    sf.write(path, x, sr, format="FLAC")
    f = FLAC(path)
    f["BPM"] = "174"
    f.save()
    data = path.read_bytes()
    assert mt.tag_bpm(data) == 174.0                           # the tag, as it is (60-200)
    f["BPM"] = "120"
    f.save()
    got = mt.measure(path.read_bytes())
    assert got["from"] == "tag" and abs(got["bpm"] - 120) <= 1.5 and len(got["beats"]) > 30
    assert mt.tag_bpm(_clicks(120)) is None
    rec = mt.measure(_clicks(120))
    assert rec["from"] == "audio" and abs(rec["bpm"] - 120) <= 2.5


def _library(tmp_path, monkeypatch, fetched):
    """Two albums: music (tracks 11, 12) and an audiobook (21), and the files behind them."""
    music_catalog._save(tmp_path, {"built_at": 1e12, "albums": [
        {"id": 1, "title": "Greatest Hits", "artist": "Pink", "spoken": False},
        {"id": 2, "title": "The Hobbit", "artist": "Tolkien", "spoken": True}]})
    tracks = {1: [11, 12], 2: [21]}

    async def expand(base, token, *, item_id=None, playlist_id=""):
        return [{"id": t, "identity_key": f"track:k{t}", "title": f"t{t}"} for t in tracks[item_id]]

    async def fetch(st, item_id):
        fetched.append(item_id)
        return {11: _clicks(128), 12: b"broken"}.get(item_id)
    monkeypatch.setattr(om, "expand", expand)
    monkeypatch.setattr(mt, "_fetch", fetch)
    return tracks


def test_build_measures_music_only_once_and_never_spoken_word(tmp_path, monkeypatch):
    fetched = []
    tracks = _library(tmp_path, monkeypatch, fetched)
    st = {"url": "http://o", "token": "t"}
    asyncio.run(mt.build(tmp_path, st))
    assert sorted(fetched) == [11, 12]                         # the audiobook's track never fetched
    known = mt.bpm_of(tmp_path, [11, 12, 21])
    assert list(known) == [11] and abs(known[11] - 128) <= 2.5
    asyncio.run(mt.build(tmp_path, st))
    assert sorted(fetched) == [11, 12]                         # measured once, failures included
    tracks[1] = [12]                                           # 11 left the library
    asyncio.run(mt.build(tmp_path, st))
    assert "track:k11" not in mt.load(tmp_path)["tracks"] and "11" not in mt.load(tmp_path)["ids"]


def test_an_album_marked_spoken_later_loses_its_tempos(tmp_path, monkeypatch):
    fetched = []
    _library(tmp_path, monkeypatch, fetched)
    st = {"url": "http://o", "token": "t"}
    asyncio.run(mt.build(tmp_path, st))
    cat = music_catalog.load(tmp_path)
    cat["albums"][0]["spoken"] = True
    music_catalog._save(tmp_path, cat)
    asyncio.run(mt.build(tmp_path, st))
    assert mt.bpm_of(tmp_path, [11]) == {}


def test_a_server_that_is_down_stops_the_build_without_marking_tracks(tmp_path, monkeypatch):
    fetched = []
    _library(tmp_path, monkeypatch, fetched)

    async def down(*a, **kw):
        raise om.OrpheusError("SERVER_UNREACHABLE", "down")
    monkeypatch.setattr(om, "expand", down)
    with pytest.raises(om.OrpheusError):
        asyncio.run(mt.build(tmp_path, {"url": "http://o", "token": "t"}))
    assert not (mt.load(tmp_path).get("tracks"))


def test_queue_entries_carry_the_bpm_where_known(tmp_path):
    mt._save(tmp_path, {"built_at": 1e12, "tracks": {"11": {"bpm": 128.0}, "12": {"bpm": None, "failed": "x"}}})
    q = mt.annotate(tmp_path, [{"id": 11}, {"id": 12}, {"id": 21}])
    assert q == [{"id": 11, "bpm": 128.0}, {"id": 12}, {"id": 21}]


def test_the_lookup_route_answers_known_tempos(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from pantheon_web import media as pmedia
    import service

    class Cur:
        class cards:
            parent = tmp_path
    monkeypatch.setattr(pmedia, "_ctx", lambda request, resident=False: Cur)
    mt._save(tmp_path, {"built_at": 1e12, "tracks": {"11": {"bpm": 128.0}}})
    c = TestClient(service.app, base_url="http://127.0.0.1:7867")
    r = c.get("/pmedia/music/tempo?ids=11,21,x")
    assert r.status_code == 200 and r.json() == {"tempo": {"11": 128.0}}


def test_what_libsndfile_cant_open_is_decoded_by_pyav(monkeypatch):
    import soundfile

    real, data = soundfile.SoundFile, _clicks(120)

    def refuse(*a, **kw):
        raise soundfile.LibsndfileError(0, "Format not recognised.")
    monkeypatch.setattr(soundfile, "SoundFile", refuse)
    got = mt.estimate(data)                                    # PyAV reads the WAV instead
    monkeypatch.setattr(soundfile, "SoundFile", real)
    assert got is not None and abs(got - 120) <= 2.5


def test_the_beats_are_served_only_when_asked(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from pantheon_web import media as pmedia
    import service

    class Cur:
        class cards:
            parent = tmp_path
    monkeypatch.setattr(pmedia, "_ctx", lambda request, resident=False: Cur)
    mt._save(tmp_path, {"built_at": 1e12, "tracks": {"11": {"bpm": 77.1, "beats": [0.1, 0.88], "v": mt.VERSION}}})
    c = TestClient(service.app, base_url="http://127.0.0.1:7867")
    assert c.get("/pmedia/music/tempo?ids=11").json() == {"tempo": {"11": 77.1}}
    assert c.get("/pmedia/music/tempo?ids=11,12&beats=1").json() == {"tempo": {"11": 77.1}, "beats": {"11": [0.1, 0.88]}}


def test_entries_from_before_are_measured_again(tmp_path, monkeypatch):
    fetched = []
    _library(tmp_path, monkeypatch, fetched)
    mt._save(tmp_path, {"built_at": 1e12, "tracks": {"11": {"bpm": 156.1, "album": 1}, "12": {"bpm": None, "failed": "x", "album": 1}}})
    asyncio.run(mt.build(tmp_path, {"url": "http://o", "token": "t"}))
    assert sorted(fetched) == [11, 12]                                # v1 entries: measured again
    rec = mt.load(tmp_path)["tracks"]["track:k11"]
    assert rec["v"] == mt.VERSION and abs(rec["bpm"] - 128) <= 2 and rec["beats"]


def test_a_whole_song_is_measured_quickly():
    # np.correlate on a whole song's onset curve (~23,000 points) never finished in the server
    # (#130); the FFT autocorrelation does it in milliseconds.
    import time

    x = np.random.default_rng(1).random(23_000)
    t = time.perf_counter()
    ac = mt.autocorr(x)
    assert time.perf_counter() - t < 1.0
    ref = np.correlate(x[:2000], x[:2000], mode="full")[1999:]
    assert np.allclose(mt.autocorr(x[:2000]), ref)


# --- keyed by identity_key (#148) ------------------------------------------------------------

def test_a_cache_from_before_is_rekeyed_without_measuring_again(tmp_path, monkeypatch):
    fetched = []
    _library(tmp_path, monkeypatch, fetched)
    mt._save(tmp_path, {"built_at": 1e12, "tracks": {
        "11": {"bpm": 77.1, "beats": [0.1, 0.88], "from": "audio", "v": mt.VERSION, "album": 1},
        "12": {"bpm": None, "failed": "no beat", "v": mt.VERSION, "album": 1}}})
    assert mt.bpm_of(tmp_path, [11]) == {11: 77.1}                     # still read before the build
    asyncio.run(mt.build(tmp_path, {"url": "http://o", "token": "t"}))
    assert fetched == []                                               # nothing measured again
    cache = mt.load(tmp_path)
    assert cache["format"] == mt.FORMAT and cache["ids"] == {"11": "track:k11", "12": "track:k12"}
    assert cache["tracks"]["track:k11"]["beats"] == [0.1, 0.88] and cache["tracks"]["track:k11"]["id"] == 11
    assert mt.bpm_of(tmp_path, [11, 12]) == {11: 77.1} and mt.beats_of(tmp_path, [11]) == {11: [0.1, 0.88]}


def test_a_cache_from_before_counts_as_stale(tmp_path, monkeypatch):
    started = []
    monkeypatch.setattr(mt.asyncio, "ensure_future", lambda coro: (started.append(1), coro.close()))
    mt._save(tmp_path, {"built_at": 1e15, "tracks": {"11": {"bpm": 77.1, "v": mt.VERSION}}})
    _REAL_REFRESH_SOON(tmp_path, {"url": "http://o", "token": "t"})
    assert started == [1]


def test_a_rebuilt_orpheus_library_keeps_each_song_its_own_tempo(tmp_path, monkeypatch):
    """Orpheus rebuilt library.db: the same songs, other ids, and 11 is now another song's id."""
    fetched = []
    tracks = _library(tmp_path, monkeypatch, fetched)
    st = {"url": "http://o", "token": "t"}
    asyncio.run(mt.build(tmp_path, st))
    before = mt.bpm_of(tmp_path, [11])[11]
    renumbered = {11: 512, 12: 11}                                     # k11 is 512 now; k12 is 11

    async def expand(base, token, *, item_id=None, playlist_id=""):
        return [{"id": renumbered[t], "identity_key": f"track:k{t}"} for t in tracks[item_id]]
    monkeypatch.setattr(om, "expand", expand)
    # A queue built after the rebuild, before the next build, is matched by key, not by id.
    q = mt.annotate(tmp_path, [{"id": 11, "identity_key": "track:k12"}, {"id": 512, "identity_key": "track:k11"}])
    assert q == [{"id": 11, "identity_key": "track:k12"}, {"id": 512, "identity_key": "track:k11", "bpm": before}]
    asyncio.run(mt.build(tmp_path, st))
    assert sorted(fetched) == [11, 12]                                 # measured once, at the start
    assert mt.bpm_of(tmp_path, [512, 11]) == {512: before}             # 11 is the song with no beat


# --- the track being played is measured first (#150) ------------------------------------------

def test_a_new_song_played_at_once_is_measured_first(tmp_path, monkeypatch):
    fetched = []
    _library(tmp_path, monkeypatch, fetched)
    st = {"url": "http://o", "token": "t"}
    rec = asyncio.run(mt.measure_one(tmp_path, st, {"id": 11, "identity_key": "track:k11", "album_id": 1}))
    assert fetched == [11] and abs(rec["bpm"] - 128) <= 2.5
    assert mt.beats_of(tmp_path, [11])[11] and 11 in mt.bpm_of(tmp_path, [11])   # what the player asks
    assert asyncio.run(mt.measure_one(tmp_path, st, {"id": 11, "identity_key": "track:k11", "album_id": 1})) is None
    asyncio.run(mt.build(tmp_path, st))
    assert sorted(fetched) == [11, 12]                                      # the build didn't measure it again


def test_spoken_word_or_an_album_not_checked_yet_is_not_measured_first(tmp_path, monkeypatch):
    fetched = []
    _library(tmp_path, monkeypatch, fetched)
    st = {"url": "http://o", "token": "t"}
    for entry in ({"id": 21, "identity_key": "track:k21", "album_id": 2},     # the audiobook
                  {"id": 31, "identity_key": "track:k31", "album_id": 3},     # not in the catalog yet
                  {"id": 11, "identity_key": "track:k11"}):                   # no album said
        assert asyncio.run(mt.measure_one(tmp_path, st, entry)) is None
    assert fetched == []


def test_a_build_running_meanwhile_keeps_the_track_measured_first(tmp_path, monkeypatch):
    fetched = []
    _library(tmp_path, monkeypatch, fetched)
    st = {"url": "http://o", "token": "t"}
    real_expand = om.expand

    async def expand(base, token, *, item_id=None, playlist_id=""):
        # The play comes in while the build is reading the albums.
        if not mt._first.get(str(tmp_path)):
            await mt.measure_one(tmp_path, st, {"id": 12, "identity_key": "track:k12", "album_id": 1, "title": "t12"})
        return await real_expand(base, token, item_id=item_id)
    monkeypatch.setattr(om, "expand", expand)
    asyncio.run(mt.build(tmp_path, st))
    assert sorted(fetched) == [11, 12]                                 # 12 once, by measure_one
    assert "track:k12" in mt.load(tmp_path)["tracks"] and mt._first[str(tmp_path)] == {}


def test_a_queue_sent_measures_its_first_track_in_the_background(tmp_path, monkeypatch):
    from services.skills import media

    seen = []
    monkeypatch.setattr(mt, "measure_first_soon", lambda root, st, queue: seen.append([e["id"] for e in queue]))

    class Ctx:
        root = tmp_path
    q = media._with_tempo(Ctx, {"url": "http://o", "token": "t"}, [{"id": 11}, {"id": 12}])
    assert seen == [[11, 12]] and q == [{"id": 11}, {"id": 12}]


def test_the_first_track_is_measured_once_while_asked_twice(tmp_path, monkeypatch):
    calls = []

    async def one(root, st, entry):
        calls.append(entry["id"])
        await asyncio.sleep(0.01)

    async def go():
        monkeypatch.setattr(mt, "measure_one", one)
        q = [{"id": 11, "identity_key": "track:k11", "album_id": 1}]
        _REAL_MEASURE_FIRST_SOON(tmp_path, {}, q)
        _REAL_MEASURE_FIRST_SOON(tmp_path, {}, q)
        await asyncio.sleep(0.05)
        _REAL_MEASURE_FIRST_SOON(tmp_path, {}, [])
    asyncio.run(go())
    assert calls == [11]
