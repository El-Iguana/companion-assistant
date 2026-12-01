"""The full player's Playlists tab: the user's Orpheus playlists, and the ones shared with them.

  root      every playlist: cover, name, track count and length (and whose, when shared)
  playlist  cover, name, Play, Shuffle; its tracks (a click plays from that one)

Read and play only: playlists are made and changed in Orpheus. The list, and the playlist that
is open, are asked for again each time the tab is shown; the rows are rebuilt only when they
changed, and a passing failure leaves them as they are. Which ones there are follows the profile the resident's Orpheus device is
bound to.
"""
from __future__ import annotations

import random
from urllib.parse import quote

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

import musiccore as core  # noqa: E402
from library import Browser  # noqa: E402


ROWS = 200                                         # a page at a time, so a long one doesn't stall


class PlaylistBrowser(Browser):
    def __init__(self, player):
        super().__init__(player)
        self._list_seq = 0
        self._list_shown = None                    # what the list's rows were built from; None: none, or an error
        self._page = None                          # the open playlist: {id, head, list, shown, seq}
        self.root_list, scroll = self._listbox()
        self.stack.add_named(scroll, "root")

    def shown(self):
        """The tab became visible: the list, and the open playlist, as they are now."""
        self._load_list()
        if self._page is not None:
            self._load_page(self._page)

    def _pop(self):
        super()._pop()
        self._page = None

    def _load_list(self):
        self._list_seq += 1
        seq = self._list_seq
        if self.root_list.get_first_child() is None:
            self._note(self.root_list, "Loading…")

        def done(body):
            if seq != self._list_seq:
                return
            playlists = body.get("playlists") or []
            if playlists == self._list_shown:
                return
            self._list_shown = playlists
            self._clear(self.root_list)
            for pl in playlists:
                self.root_list.append(self._row(pl.get("name", ""), core.playlist_line(pl), pl.get("artwork_id"),
                                                on_activate=lambda pl=pl: self._open(pl)))
            if not playlists:
                self._note(self.root_list, "No playlists yet. Make one in Orpheus.")

        def failed(status):
            if seq != self._list_seq or (self._list_shown is not None and core.passing_failure(status)):
                return
            self._list_shown = None
            self._clear(self.root_list)
            self._note(self.root_list, core.playlist_problem(status))
        self._get("/api/v1/playlists", done, failed)

    def _open(self, pl: dict):
        box, head, lb = self._page_box()
        self._note(lb, "Loading…")
        self._push(f"playlist-{pl['id']}", box)
        self._page = {"id": pl["id"], "head": head, "list": lb, "shown": None, "seq": 0}
        self._load_page(self._page)

    def _load_page(self, page: dict):
        page["seq"] += 1
        seq, head, lb = page["seq"], page["head"], page["list"]

        def done(body):
            if seq != page["seq"]:
                return
            tracks, rows = core.playlist_queue(body), core.playlist_rows(body)
            top = (body.get("artwork_id"), body.get("name", ""), core.playlist_owner(body),
                   core.playlist_line(body, owner=False))
            if page["shown"] == (top, rows, tracks):
                return
            page["shown"] = (top, rows, tracks)
            self._clear(head)
            self._fill_head(head, *top, tracks)
            self._clear(lb)
            if not rows:
                self._note(lb, "This playlist is empty.")
            self._add_rows(lb, rows, tracks, 0)

        def failed(status):
            if seq != page["seq"] or (page["shown"] is not None and core.passing_failure(status)):
                return
            page["shown"] = None
            self._clear(head)
            self._clear(lb)
            self._note(lb, core.playlist_problem(status, one=True))
        self._get(f"/api/v1/playlists/{quote(page['id'], safe='')}", done, failed)

    def _add_rows(self, lb, rows: list, tracks: list, start: int):
        for i, r in enumerate(rows[start:start + ROWS], start):
            at = r["index"]
            row = self._row(r["title"], " · ".join(x for x in (r["artist"], r["why"]) if x), thumb=False,
                            lead=str(i + 1),
                            trail=core.fmt_time(r["duration_ms"] / 1000) if r["duration_ms"] else "",
                            on_activate=None if at is None else lambda at=at: self._play(tracks, at))
            if at is None:
                row.add_css_class("cm-off")
            lb.append(row)
        if start + ROWS < len(rows):
            more = self._row("More…", thumb=False)
            more.set_activatable(True)
            more.on_activate = lambda: (lb.remove(more), self._add_rows(lb, rows, tracks, start + ROWS))
            lb.append(more)

    def _play(self, tracks: list, start: int, shuffle: bool = False):
        if shuffle and tracks:
            start = random.randrange(len(tracks))
        super()._play(*core.queue_window(tracks, start), shuffle=shuffle)
