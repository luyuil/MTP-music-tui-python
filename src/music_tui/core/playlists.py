from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from music_tui.config import IGNORED_PLAYLIST_NAMES


@dataclass(frozen=True)
class Playlist:
    name: str
    path: Path

# 扫描函数，扫描音乐文件夹提取歌单
def scan_playlists(music_dir: Path) -> list[Playlist]:
    if not music_dir.is_dir(): return []

    playlists: list[Playlist] = []
    try:
        for p in music_dir.iterdir():
            if  (not p.is_dir() or
                 p.name in IGNORED_PLAYLIST_NAMES or
                 p.name.startswith(".")): 
                    continue
            else:
                playlists.append(Playlist(p.name, p))
    except OSError: 
        return []

    return sorted(playlists, key=lambda p: p.name)

