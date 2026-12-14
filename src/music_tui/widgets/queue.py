from __future__ import annotations

from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.containers import VerticalScroll
from textual.message import Message
from textual.reactive import reactive
from textual.widgets import Static

from music_tui.core.models import Song
from music_tui.widgets.pane import Pane
from music_tui.widgets.statusbar import fmt_time


class QueuePane(Pane):
    selected = reactive(0)               # 假焦点行

    # 添加鼠标事件
    class SongActivated(Message):
        def __init__(self, index: int) -> None:
            super().__init__()
            self.index = index

    def on_click(self, event: events.Click) -> None:
        widget = event.widget
        if widget is None or widget not in self._rows: return 

        idx = self._rows.index(widget)
        self.selected = idx
        self.post_message(self.SongActivated(idx))
        event.stop()

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._songs: list[Song] = []
        self._rows: list[Static] = []
        self.playing: int | None = None

    def compose(self) -> ComposeResult:
        yield VerticalScroll(id="queue-scroll")

    def on_mount(self) -> None:
        self.set_songs([])

    def watch_selected(self) -> None:
        self._apply_styles()
        self._scroll_to_selected()

    def set_songs(self, songs: list[Song]) -> None:
        scroll = self.query_one("#queue-scroll", VerticalScroll)
        scroll.remove_children()
        self._songs = songs
        self._rows = []
        if not songs:
            scroll.mount(Static("队列为空", classes="queue-empty"))
            self.selected = 0
            return

        rows: list[Static] = []
        for song in songs:
            text = Text()
            text.append(song.label())
            text.append("  ")
            text.append(fmt_time(song.duration), style="dim")
            rows.append(Static(text, classes="queue-row", markup=False))
        scroll.mount_all(rows)
        self._rows = rows
        self.selected = 0
        self._apply_styles()
        scroll.scroll_to(y=0, animate=False)

    # 光标移动逻辑
    def move(self, delta: int) -> None:
        temp = len(self._songs)
        if temp == 0:
            return 

        next_pos = (self.selected+delta) % temp
        self.selected = next_pos

    # 获取当前歌曲序列
    def current_position(self) -> int | None:
        if not self._songs:
            return None
        return self.selected


    def uri_at(self, pos: int | None) -> str | None:
        if pos is None or pos < 0 or pos >= len(self._songs):
            return None
        else:
            return self._songs[pos].uri

    # 播放歌曲高亮显示
    def set_playing(self, pos: int | None) -> None:
        if pos == self.playing:
            return
        else:
            self.playing = pos
            self._apply_styles()

    def _apply_styles(self) -> None:
        for i, row in enumerate(self._rows):
            row.set_class(i == self.selected, "selected")
            row.set_class(i == self.playing, "playing") 

    def _scroll_to_selected(self) -> None:
        if not (0 <= self.selected < len(self._rows)): return
        scroll = self.query_one("#queue-scroll", VerticalScroll)
        scroll.scroll_to_widget(self._rows[self.selected], animate=False)

    