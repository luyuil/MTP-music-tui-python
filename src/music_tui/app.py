from __future__ import annotations

from typing import ClassVar

from textual import events
from textual.app import App, ComposeResult
from textual.binding import BindingType
from textual.containers import Horizontal, Vertical
from textual.widgets import ContentSwitcher, Static

from music_tui.config import MUSIC_DIR
from music_tui.core.lyrics import load_lyrics
from music_tui.core.playlists import Playlist, scan_playlists
from music_tui.services.mpd import (
    ConnectionEvent,
    CoverEvent,
    MpdService,
    QueueEvent,
    Status,
    StatusEvent,
)
from music_tui.widgets.cover import CoverPane
from music_tui.widgets.lyrics import LyricsPane
from music_tui.widgets.playlists import PlaylistsPane
from music_tui.widgets.queue import QueuePane
from music_tui.widgets.statusbar import ProgressBar, StatusBar, fmt_time


class MusicTui(App):

    TITLE = "music-tui"
    CSS = """
            Screen { background: rgb(59, 66, 82); }

            #tabs { height: 1; background: $panel; padding: 0 1; }
            #tabbar { width: 1fr; }
            .tab { width: auto; padding: 0 2; color: $text-muted; }
            .tab.active { color: $text; text-style: bold; }
            #hint { width: auto; }

            #body { height: 1fr; }
            #body.cover-mode #queue{width: 3fr;
                                    border: none;
                                    border-left: solid #6c7086;
                                    padding-right: 0;
                                    padding-left: 2;
                                   }
            #body.cover-mode #right{width: 7fr;
                                    padding-left: 0;
                                    padding-right: 2;
                                   }

            Pane {border: none}
            Pane:focus{border: none}

            #queue-scroll {
                height: 1fr;
            }
            .queue-row {
                height: 1;
                text-wrap: nowrap;
                text-overflow: ellipsis;
            }
            .queue-row.selected {
                background: $accent;
                color: $text;
            }
            .queue-row.playing {
                color: $warning;
            }
            .queue-row.selected.playing {
                background: $accent;
                color: $text;
            }
            .queue-empty {
                height: 1;
                color: $text-muted;
            }

            #queue { width: 1fr; 
                     border: none;
                     border-right: solid #6c7086;
                     padding-right: 2;
                   }
            #right { width: 1fr; 
                     padding-left: 2;
                   }

            #cover { height: 2fr;
                   }
            #cover-page .pane-body { content-align: center middle; }

            #musializer { height: 1fr; 
                   }
            
            .lyric { color: $text-muted; }
            .lyric.current { color: $text; text-style: bold; }

            #root { height: 1fr; }

            #main-screen { width: 1fr; height: 1fr; }

            #playlist-screen { width: 1fr; height: 1fr; }
            #playlist-title { height: 1; padding: 0 2; color: $text-muted; }
            #playlist-scroll { height: 1fr; }
            #playlist-body { padding: 0 2; }

            #pages { height: 1fr; }

            #cover .pane-body { content-align: center middle; }
            #musializer .pane-body { content-align: left top; }

            #queue-scroll,
            #lyrics-scroll,
            #playlist-scroll {
                scrollbar-size-vertical: 0;
            }

          """
    BINDINGS: ClassVar[list[BindingType]] = [
        ("q", "quit", "退出"),
        ("space", "play_pause", "暂停"),
        ("down", "row_down", "下移"),
        ("up", "row_up", "上移"),
        ("enter", "play_selected", "播放选中"),
        ("left", "page_prev", "上一页"),
        ("right", "page_next", "下一页"),
        ("escape", "back_playlist", "返回歌单"),
        ("n", "next_song", "下一首"),
        ("p", "prev_song", "上一首"),
        ("+", "volume_up", "音量+"),
        ("-", "volume_down", "音量-"),
    ]
    PAGES: ClassVar[tuple[str, ...]] = ("song-page", "cover-page","visualization-page")

    #-----------生命周期-----------
    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.svc: MpdService | None = None
        self._last: Status | None = None
        self._cover_uri: str | None = None
        self._cover_data: bytes | None = None
        self._lyrics_uri: str | None = None
        self._volume: int = 0
        self._page_index = 0
        self._mode: str = "playlist"
        self._playlists: list[Playlist] = []

    def compose(self) -> ComposeResult:
        with ContentSwitcher(initial="playlist-screen", id="root"):
            yield PlaylistsPane("playlists", id="playlist-screen")
            with Vertical(id="main-screen"):
                with Horizontal(id="tabs"):
                    with Horizontal(id="tabbar"):
                        yield Static("song", id="tab-song-page", classes="tab")
                        yield Static("cover", id="tab-cover-page", classes="tab")
                        yield Static("visualization", id="tab-visualization-page", classes="tab")
                    yield Static("[dim]space 暂停 · ↑/↓ 选择 · +/- 音量 · enter 播放 · q 退出 · Esc 歌单[/]", id="hint")


                with Horizontal(id="body"):
                    yield QueuePane("queue", id="queue")
                    with Vertical(id="right"):
                        yield ContentSwitcher(
                            LyricsPane("lyrics", id="song-page"),
                            CoverPane("cover", id="cover-page"),
                            Static("[dim]visualization page[/]", id="visualization-page"),
                            initial = "song-page",
                            id = "pages",
                        )

                yield StatusBar()

    def on_mount(self) -> None:
        self.svc = MpdService()
        self.svc.start()
        self._load_playlists()
        self.set_focus(self.query_one(PlaylistsPane))
        self.set_interval(0.1, self._pump)
        self._update_tabs()
        
    def on_unmount(self) -> None:
        if self.svc is not None:
            self.svc.stop()

    #-----------链接桥-------------
    def _pump(self) -> None:
        if self.svc is None:
            return
        
        for ev in self.svc.drain():
            if isinstance(ev, StatusEvent):
                self._last = ev.status
                self._apply_status(ev.status)
                self._maybe_load_cover()
                self._maybe_load_lyrics()
            elif isinstance(ev, QueueEvent):
                self.query_one(QueuePane).set_songs(ev.songs)
                self._maybe_load_cover()
                self._maybe_load_lyrics()
            elif isinstance(ev, ConnectionEvent):
                pass
            elif isinstance(ev, CoverEvent):
                if ev.uri == self._cover_uri:
                    self._cover_data = ev.data
                    self.query_one(CoverPane).set_cover(ev.data)

        if self._last is not None:
            pos = self._last.position()
            self.query_one(ProgressBar).progress = pos
            self.query_one("#elapsed", Static).update(fmt_time(pos))
            self.query_one(LyricsPane).set_position(int(pos * 1000))

    def _apply_status(self, status:Status) -> None:
        bar = self.query_one(ProgressBar)
        bar.duration = status.duration
        self.query_one("#total", Static).update(fmt_time(status.duration))
        self.query_one("#elapsed", Static).update(fmt_time(status.position()))
        icon = "▶" if status.state == "play" else "⏸"
        self._volume = status.volume or 0
        self.query_one("#info", Static).update(f"vol {status.volume or 0}  [b]{icon}[/]")
        self.query_one(QueuePane).set_playing(status.song)

    def _maybe_load_cover(self) -> None:
        if self.svc is None or self._last is None:
            return

        uri = self.query_one(QueuePane).uri_at(self._last.song)

        if uri is None:
            if self._cover_uri is not None:
                self._cover_uri = None
                self._cover_data = None
                self.query_one(CoverPane).set_cover(None)
            return

        if uri == self._cover_uri:
            return

        self._cover_uri = uri
        self.svc.load_cover(uri)

    def _maybe_load_lyrics(self) -> None:
        if self.svc is None or self._last is None:
            return 

        uri = self.query_one(QueuePane).uri_at(self._last.song)

        if uri is None:
            if self._lyrics_uri is not None:
                self._lyrics_uri = None
                self.query_one(LyricsPane).set_lines([])
            return 

        if uri == self._lyrics_uri: return 
        self._lyrics_uri = uri
        lines = load_lyrics(uri)
        self.query_one(LyricsPane).set_lines(lines or [])

    def _load_playlists(self) -> None:
        self._playlists = scan_playlists(MUSIC_DIR)
        names = [p.name for p in self._playlists]
        self.query_one(PlaylistsPane).set_playlists(names)

    # 进入歌单
    def _enter_playlist(self) -> None:
        if self._mode != "playlist" or self.svc is None: return
        name = self.query_one(PlaylistsPane).current_name()
        if name is None: return 
        self.svc.load_folder(name)
        self._mode = "main"
        root = self.query_one("#root", ContentSwitcher)
        root.current = "main-screen"
        self.set_focus(self.query_one("#queue"))
        self._update_tabs()

    # 内部音量控制
    def _change_volume(self, delta: int) -> None:
        if self.svc is None: return
        self._volume = max(0, min(100, self._volume + delta))
        self.svc.setvol(self._volume)

    #-----------按键动作-----------
    # 空格暂停
    def action_play_pause(self) -> None:
        if self._mode == "playlist": return
        if self._mode == "main" and self.svc is not None:
            self.svc.toggle()

    # 上下键选择
    def action_row_down(self) -> None:
        if self._mode == "playlist":
            self.query_one(PlaylistsPane).move(1)
        if self._mode == "main":
            self.query_one(QueuePane).move(1)
           
    def action_row_up(self) -> None:
        if self._mode == "playlist":
            self.query_one(PlaylistsPane).move(-1)
        if self._mode == "main":
            self.query_one(QueuePane).move(-1)

    # Enter键播放
    def action_play_selected(self) -> None:
        if self.svc is None:
            return

        if self._mode == "playlist":
            self._enter_playlist()
        elif self._mode == "main":
            pane = self.query_one(QueuePane)
            pos = pane.current_position()
            if pos is None:
                return 
            self.svc.play(pos)

    # Esc键返回歌单
    def action_back_playlist(self) -> None:
        if self._mode != "main": return 

        self._mode = "playlist"
        root = self.query_one("#root", ContentSwitcher)
        root.current = "playlist-screen"
        self.set_focus(self.query_one(PlaylistsPane))

    # 按N切换下一首歌
    def action_next_song(self) -> None:
        if self._mode != "main": return
        if self.svc is None: return 

        self.svc.next()

    # 按P切换上一首歌
    def action_prev_song(self) -> None:
        if self._mode != "main": return
        if self.svc is None: return 

        self.svc.previous()

    # 左右键切换UI界面
    def action_page_prev(self) -> None:
        if self._mode == "playlist": return
        if self._mode == "main":
            self._switch_page(-1)
    def action_page_next(self) -> None:
        if self._mode == "playlist": return
        if self._mode == "main":
            self._switch_page(1)
    def _switch_page(self, delta: int) -> None:
        count = len(self.PAGES)
        self._page_index = (self._page_index + delta) % count
        page_id = self.PAGES[self._page_index]
        switcher = self.query_one("#pages", ContentSwitcher)
        switcher.current = page_id
        body = self.query_one("#body")
        queue = self.query_one("#queue")
        right = self.query_one("#right")
        if page_id == "cover-page":
            body.move_child(right, before=queue)
        else:
            body.move_child(queue, before=right)
        body.set_class(page_id == "cover-page", "cover-mode")
        self._update_tabs()

    def _update_tabs(self) -> None:
        current = self.PAGES[self._page_index]
        for page_id in self.PAGES:
            tab = self.query_one(f"#tab-{page_id}")
            tab.set_class(page_id == current, "active")

    # 音量+5
    def action_volume_up(self):
        self._change_volume(+5)

    # 音量-5
    def action_volume_down(self):
            self._change_volume(-5)

    #---------------- 增加鼠标点击事件 ------------------#
    # 根据page_id跳转到对应UI界面
    def _goto_page(self, page_id) -> None:
        if page_id not in self.PAGES:
            return
        self._page_index = self.PAGES.index(page_id)

        switcher = self.query_one("#pages", ContentSwitcher)
        switcher.current = page_id
        
        body = self.query_one("#body")
        queue = self.query_one("#queue")
        right = self.query_one("#right")       
        if page_id == "cover-page":
            body.move_child(right, before=queue)
        else:
            body.move_child(queue, before=right)
        body.set_class(page_id == "cover-page", "cover-mode")
        self._update_tabs()

    # 鼠标点击更新page_id
    def on_click(self, event: events.Click) -> None:
        widget = event.widget
        if widget is None or widget.id is None: return 

        if not widget.id.startswith("tab-"): return

        page_id = widget.id.removeprefix("tab-")
        if page_id not in self.PAGES: return

        self._goto_page(page_id)
        event.stop()

    def on_queue_pane_song_activated(self,message:QueuePane.SongActivated) -> None:
        if self.svc != None and self._mode == "main":  
            self.svc.play(message.index)
        else: return 

    def on_playlists_pane_playlist_activated(self, _message:PlaylistsPane.PlaylistActivated) -> None:
        if self.svc != None and self._mode == "playlist":
            self._enter_playlist()

    # 处理seek_requested消息，自动跳转对应播放位置
    def on_progress_bar_seek_requested(self, message: ProgressBar.SeekRequested) -> None:
        if self.svc != None:
            self.svc.seek(message.seconds)
