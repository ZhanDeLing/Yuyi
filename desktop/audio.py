"""《余忆》桌面版音频通道管理模块。

职责：独立管理背景配乐（循环播放）与动作音效两路通道，以及音量和静音切换。
"""
from pathlib import Path
from PyQt5.QtCore import QUrl
from PyQt5.QtMultimedia import QMediaContent, QMediaPlayer, QMediaPlaylist


class AudioManager:
    """封装 PyQt5 双通道播放器（BGM + SFX）。"""

    def __init__(self, parent, game_dir: Path, enabled: bool = True):
        self.game_dir = Path(game_dir)
        self.enabled = enabled
        self.track = None
        if enabled:
            self.music = QMediaPlayer(parent)
            self.effect = QMediaPlayer(parent)
            self.loop = QMediaPlaylist(parent)
            self.loop.setPlaybackMode(QMediaPlaylist.CurrentItemInLoop)
            self.music.setPlaylist(self.loop)

    def _media(self, folder: str, name: str) -> QMediaContent:
        return QMediaContent(QUrl.fromLocalFile(str(self.game_dir / folder / (name + '.mp3'))))

    def sync(self, track_name: str, bgm_vol: int, sfx_vol: int, quiet: bool, fx=None):
        if not self.enabled:
            return
        self.music.setMuted(quiet or bgm_vol <= 0)
        self.effect.setMuted(quiet or sfx_vol <= 0)
        self.music.setVolume(0 if quiet else bgm_vol)
        self.effect.setVolume(0 if quiet else sfx_vol)
        if self.track != track_name:
            self.track = track_name
            self.loop.clear()
            self.loop.addMedia(self._media('music', track_name))
            self.loop.setCurrentIndex(0)
            self.music.play()
        if fx and not quiet and sfx_vol > 0:
            self.effect.setMedia(self._media('sfx', fx))
            self.effect.play()
