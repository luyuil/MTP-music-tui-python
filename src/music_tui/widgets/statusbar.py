from __future__ import annotations

from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.message import Message
from textual.reactive import reactive
from textual.widgets import Static


def fmt_time(seconds: float) -> str:
    total = max(0, int(seconds))
    return f"{total // 60:02d}:{total % 60:02d}"


class ProgressBar(Static):
    """自己画的进度条：用 ● 表示游标，左右两边填充。"""

    # 播放位置
    progress = reactive(0.0)
    # 播放总时长
    duration = reactive(0.0)

    DEFAULT_CSS = """
    ProgressBar { width: 1fr; height: 1; }
    """

    # 鼠标点击事件
    class SeekRequested(Message):
        def __init__(self, seconds: float) -> None:
            super().__init__()
            self.seconds = seconds

    def on_click(self, event: events.Click) -> None:
        if self.duration <= 0:
            return
        width = max(1, self.size.width)
        # 根据鼠标点击坐标计算播放比例，再反推播放时间
        ratio = (event.x + 0.5) / width
        ratio = max(0, min(1.0, ratio))
        seconds = ratio * self.duration
        # 发送请求
        self.post_message(self.SeekRequested(seconds))
        event.stop()
        
    # 进度条计算和重画
    def watch_progress(self) -> None:
        self.refresh()                   # 值变了就重画

    def watch_duration(self) -> None:
        self.refresh()

    def render(self) -> Text:
        # 计算控件所占的列数
        width = max(3, self.size.width)
        # 计算播放比例
        ratio = 0.0 if self.duration <= 0 else min(1.0, self.progress / self.duration)
        # 计算游标左边-的个数
        head = int(ratio * (width - 1))
        text = Text()
        text.append("─" * head, style="cyan")
        text.append("●", style="bold cyan")
        text.append("─" * (width - 1 - head), style="grey37")
        return text

class StatusBar(Horizontal):
    DEFAULT_CSS = """
    StatusBar {
        height: 1;
        background: $panel;
        padding: 0 1;
    }
    #elapsed { width: 6; }
    #total   { width: 6; text-align: right; padding: 0 1 0 0; }
    #info    { width: auto; }
    """

    def compose(self) -> ComposeResult:
        yield Static("00:00", id="elapsed")
        yield ProgressBar()
        yield Static("00:00", id="total")
        yield Static("[dim]vol 80[/]  [b]⏸[/]", id="info")