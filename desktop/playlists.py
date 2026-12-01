"""The full player's Playlists tab: the user's Orpheus playlists, and the ones shared with them.

  root      every playlist: cover, name, track count and length (and whose, when shared)
  playlist  cover, name, Play, Shuffle; its tracks (a click plays from that one)

Read and play only: playlists are made and changed in Orpheus. The list is asked for each time
the tab is shown. Which ones there are follows the profile the resident's Orpheus device is
bound to.
"""
from __future__ import annotations

from urllib.parse import quote

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk  # noqa: E402

import musiccore as core  # noqa: E402
from library import Browser  # noqa: E402


class PlaylistBrowser(Browser):
    def __init__(self, player):
        super().__init__(player)
        self._list_seq = 0
        self.root_list, scroll = self._listbox()
        self.stack.add_named(scroll, "root")

    def shown(self):
        """The tab became visible: the list as it is now."""
        self._list_seq += 1
        seq = self._list_seq
        if self.root_list.get_first_child() is None:
            self._note(self.root_list, "Loading…")

        def done(body):
            if seq != self._list_seq:
                return
            self._clear(self.root_list)
            playlists = (body or {}).get("playlists") or []
            for pl in playlists:
                self.root_list.append(self._row(pl.get("name", ""), core.playlist_line(pl), pl.get("artwork_id"),
                                                on_activate=lambda pl=pl: self._open(pl)))
            if not playlists:
                self._note(self.root_list, "No playlists yet. Make one in Orpheus.")

        def failed(status):
            if seq == self._list_seq:
                self._clear(self.root_list)
                self._note(self.root_list, core.playlist_problem(status))
        self._get("/api/v1/playlists", done, failed)

    def _open(self, pl: dict):
        box, head, lb = self._page_box()
        self._note(lb, "Loading…")
        self._push(f"playlist-{pl['id']}-{len(self.views)}", box)

        def done(body):
            tracks = core.playlist_queue(body)
            self._fill_head(head, body.get("artwork_id"), body.get("name", ""), core.playlist_owner(body),
                            core.playlist_line(body, owner=False), tracks)
            self._clear(lb)
            rows = core.playlist_rows(body)
            if not rows:
                self._note(lb, "This playlist is empty.")
            for i, r in enumerate(rows):
                at = r["index"]
                row = self._row(r["title"], r["artist"] if at is not None else "Not in the library", thumb=False,
                                lead=str(i + 1),
                                trail=core.fmt_time(r["duration_ms"] / 1000) if r["duration_ms"] else "",
                                on_activate=None if at is None else lambda at=at: self._play(tracks, at))
                if at is None:
                    row.add_css_class("cm-off")
                lb.append(row)

        def failed(status):
            self._clear(lb)
            self._note(lb, core.playlist_problem(status))
        self._get(f"/api/v1/playlists/{quote(pl['id'], safe='')}", done, failed)
