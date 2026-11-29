from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import VerticalScroll
from textual.reactive import reactive
from textual.widgets import Static

from music_tui.widgets.pane import Pane

class PlaylistsPane(Pane):
    selected = reactive(0)

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._names: list[str] = []

    def compose(self) -> ComposeResult:
        yield Static("选择歌单", id="playlist-title")
        with VerticalScroll(id="playlist-scroll"):
            yield Static(id="playlist-body")

    def set_playlists(self, names: list[str]) -> None:
        self._names = names
        self.selected = 0
        self._redraw()

    def move(self, delta: int) -> None:
        temp = len(self._names)
        if temp == 0: return 
        self.selected = (self.selected + delta) % len(self._names)

    def current_name(self) -> str | None:
        if self.selected == 0: return None
        return self._names[self.selected]

    def watch_selected(self) -> None:
        self._redraw()

    def _redraw(self) -> None:
        body = self.query_one("#playlist-body", Static)
        