from __future__ import annotations

from rich.markup import escape
from textual import events
from textual.app import ComposeResult
from textual.containers import VerticalScroll
from textual.message import Message
from textual.reactive import reactive
from textual.widgets import Static

from music_tui.config import PLAYLIST_ICON
from music_tui.widgets.pane import Pane


class PlaylistsPane(Pane):
    selected = reactive(0)

    # 鼠标点击事件
    class PlaylistActivated(Message):
        def __init__(self, index: int) -> None:
            super().__init__()
            self.selected = index

    def on_click(self, event: events.Click) -> None:
        widget = event.widget
        if widget is None or widget.id != "playlist-body": return 

        if 0 <= event.y < len(self._names):
            self.selected = event.y
        else: return

        self.post_message(self.PlaylistActivated(self.selected))
        event.stop()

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
        if not self._names: return None
        return self._names[self.selected]

    def watch_selected(self) -> None:
        self._redraw()

    def _redraw(self) -> None:
        body = self.query_one("#playlist-body", Static)
        if not self._names: 
            body.update("没有找到歌单")
            return

        lines: list[str] = []
        for i, name in enumerate(self._names):
            if i == self.selected:
                lines.append(f"[reverse] {PLAYLIST_ICON} {escape(name)} [/]")
            else:
                lines.append(f"{PLAYLIST_ICON} {escape(name)}")
        body.update("\n".join(lines))

        