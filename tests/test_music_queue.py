"""Shuffle and repeat in the player's queue (desktop/musiccore.Queue, Music M2). No GTK needed."""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "desktop"))
import musiccore as core  # noqa: E402

TRACKS = [{"id": i, "title": f"t{i}"} for i in range(1, 9)]


def ids(q):
    return [e["id"] for e in q.items]


def test_plain_queue_stops_at_the_end():
    q = core.Queue()
    q.load(TRACKS, 6)
    assert q.advance() and q.current["id"] == 8
    assert not q.advance() and q.current["id"] == 8


def test_repeat_all_wraps():
    q = core.Queue(repeat="all")
    q.load(TRACKS, 7)
    assert q.advance() and q.index == 0


def test_repeat_one_replays_only_when_the_track_ends():
    q = core.Queue(repeat="one")
    q.load(TRACKS, 2)
    assert q.advance(auto=True) and q.current["id"] == 3      # ended by itself: again
    assert q.advance() and q.current["id"] == 4               # "next" still moves


def test_cycle_repeat():
    q = core.Queue()
    assert [q.cycle_repeat() for _ in range(3)] == ["all", "one", "off"]


def test_shuffle_keeps_the_current_track_and_every_track():
    q = core.Queue()
    q.load(TRACKS, 3)
    q.set_shuffle(True, random.Random(1))
    assert q.index == 0 and q.current["id"] == 4
    assert sorted(ids(q)) == sorted(e["id"] for e in TRACKS)
    assert ids(q) != [e["id"] for e in TRACKS]


def test_shuffle_off_restores_the_order_on_the_same_track():
    q = core.Queue()
    q.load(TRACKS, 0)
    q.set_shuffle(True, random.Random(2))
    q.advance(); q.advance()
    playing = q.current["id"]
    q.set_shuffle(False)
    assert ids(q) == [e["id"] for e in TRACKS]
    assert q.current["id"] == playing


def test_a_new_queue_is_shuffled_when_shuffle_is_on():
    q = core.Queue(shuffle=True)
    q.load(TRACKS, 5, random.Random(3))
    assert q.current["id"] == 6 and q.index == 0 and len(q.items) == 8


def test_the_state_carries_the_modes():
    q = core.Queue(shuffle=True, repeat="one")
    q.load(TRACKS)
    st = core.state_message("playing", q, core.Volume(), 0, 0)
    assert st["shuffle"] is True and st["repeat"] == "one"


# --- the library browser (Music M3) ---

ALBUM = {"id": 140, "title": "Best of AcDc", "artwork_id": 273,
         "album": {"album_artist": {"id": 9, "kind": "artist", "title": "ACDC"}}}
KIDS = [
    {"id": 3, "kind": "track", "title": "C", "playable": True, "disc_number": 1, "track_number": 3, "duration_ms": 1000},
    {"id": 1, "kind": "track", "title": "A", "playable": True, "disc_number": 1, "track_number": 1},
    {"id": 9, "kind": "track", "title": "Z", "playable": True, "disc_number": 2, "track_number": 1},
    {"id": 2, "kind": "track", "title": "B", "playable": False, "disc_number": 1, "track_number": 2},
]


def test_album_queue_is_in_disc_and_track_order_and_playable_only():
    q = core.album_queue(ALBUM, KIDS)
    assert [e["id"] for e in q] == [1, 3, 9]
    assert q[0] == {"id": 1, "title": "A", "artist": "ACDC", "album": "Best of AcDc",
                    "artwork_id": None, "duration_ms": None}


def test_guest_credits_are_not_browsable_artists():
    items = [{"kind": "artist", "title": "ACDC", "child_count": 1},
             {"kind": "artist", "title": "X & Y", "child_count": 0}]
    assert [a["title"] for a in core.browsable_artists(items)] == ["ACDC"]


def test_album_line():
    assert core.album_line({"year": 1998, "child_count": 11}) == "1998 · 11 tracks"
    assert core.album_line({"child_count": 1}) == "1 track"
    assert core.album_line({}) == ""


# --- playlists ---

PLAYLIST = {"id": "p1", "name": "Road", "count": 4, "duration_ms": 3723000, "mine": True, "owner": {"name": "eli"},
            "entries": [
                {"track": {"id": 5, "title": "Live", "playable": True, "artwork_id": 7, "duration_ms": 61000,
                           "artist": "x", "album": "y"}, "missing": False, "title": "Old", "artist": "A", "album": "B"},
                {"track": None, "missing": True, "title": "Gone", "artist": "C", "album": "D", "duration_ms": 1000},
                {"track": {"id": 6, "title": "Broken", "playable": False}, "missing": False, "title": "Broken", "artist": ""},
                {"track": {"id": 5, "title": "Live", "playable": True, "artist": "x", "album": "y"}, "missing": False},
            ]}


def test_playlist_queue_keeps_order_and_repeats_and_leaves_out_what_cannot_play():
    q = core.playlist_queue(PLAYLIST)
    assert [e["id"] for e in q] == [5, 5]
    assert q[0] == {"id": 5, "title": "Live", "artist": "A", "album": "B", "artwork_id": 7, "duration_ms": 61000}
    assert (q[1]["artist"], q[1]["album"]) == ("x", "y")


def test_playlist_rows_show_every_entry_and_point_into_the_queue():
    rows = core.playlist_rows(PLAYLIST)
    assert [(r["title"], r["index"]) for r in rows] == [("Live", 0), ("Gone", None), ("Broken", None), ("Live", 1)]
    assert rows[1]["duration_ms"] == 1000
    assert [r["artist"] for r in rows] == ["A", "C", "", "x"]
    assert [r["why"] for r in rows] == ["", "Not in the library", "Can't be played", ""]


def test_an_empty_playlist():
    assert core.playlist_queue({"entries": None}) == [] and core.playlist_rows({}) == []


def test_playlist_line():
    assert core.playlist_line(PLAYLIST) == "4 tracks · 1:02:03"
    shared = {"count": 1, "mine": False, "owner": {"name": "Sam"}}
    assert core.playlist_line(shared) == "1 track · Shared by Sam"
    assert core.playlist_line(shared, owner=False) == "1 track"


def test_a_shared_device_is_told_what_to_do():
    assert "profile" in core.playlist_problem(409)
    assert core.playlist_problem(0) == core.playlist_problem(500) == "Can't reach the music library."


def test_a_long_playlist_queues_500_around_the_chosen_track():
    many = [{"id": i} for i in range(1200)]
    for start, first, at in ((0, 0, 0), (600, 600, 0), (1190, 700, 490)):
        window, index = core.queue_window(many, start)
        assert len(window) == 500 and window[0]["id"] == first and index == at and window[index]["id"] == start
    assert core.queue_window(many[:3], 2) == (many[:3], 2)
    assert core.queue_window([], 0) == core.queue_window([], 0, True) == ([], 0)


def test_shuffling_a_long_playlist_picks_from_all_of_it():
    many = [{"id": i} for i in range(1200)]
    ids_ = [e["id"] for e in core.queue_window(many, 0, True, random.Random(1))[0]]
    assert len(set(ids_)) == 500 and min(ids_) < 100 and max(ids_) > 1100


def test_marking_what_is_queued_leaves_the_playlist_alone():
    for shuffle in (False, True):
        tracks = core.playlist_queue(PLAYLIST)
        window, _ = core.queue_window(tracks, 0, shuffle)
        for e in window:
            e["_tempo_asked"] = True
        assert tracks == core.playlist_queue(PLAYLIST)


def test_what_is_said_about_each_failure():
    assert core.playlist_problem(404, one=True) == "That playlist is gone."
    assert "gone" not in core.playlist_problem(404)
    assert "Pair" in core.playlist_problem(401) and "Pair" in core.playlist_problem(403)
    assert core.passing_failure(0) and core.passing_failure(503)
    assert not any(core.passing_failure(s) for s in (401, 403, 404, 409))
