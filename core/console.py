"""終端機輸出：帶小時彩虹色時間戳的 log、醒目警報，以及固定在底部的進度條。"""
import colorsys
import os
import shutil
import sys
import threading
import time
import traceback
import unicodedata
from datetime import datetime
from pathlib import Path

from .settings import (
    ERROR_TEXT_MAX,
    LOG_ERROR_RGB,
    LOG_TIME_FORMAT,
    PROGRESS_EMPTY,
    PROGRESS_FILL,
    PROGRESS_HUE,
    PROGRESS_RAINBOW,
    PROGRESS_WIDTH,
)

_lock = threading.Lock()
_status_fn = None       # () -> str：固定顯示在最下面一行的文字
_status_shown = False   # 狀態列目前是否畫在畫面上

_RESET = "\x1b[0m"
_DIM = "\x1b[90m"
_MARGIN = 2
_MIN_BAR = 10


def _fg(r, g, b):
    return f"\x1b[38;2;{r};{g};{b}m"


HOUR_COLORS = tuple(
    _fg(*(round(c * 255) for c in colorsys.hsv_to_rgb(h / 24, 0.75, 1.0)))
    for h in range(24)
)
ERROR_COLOR = _fg(*LOG_ERROR_RGB)
ALERT_COLOR = _fg(255, 80, 80)


def supports_color():
    return sys.stdout.isatty() and "NO_COLOR" not in os.environ


if os.name == "nt" and supports_color():
    os.system("")


def _wipe_status():
    global _status_shown
    if _status_shown:
        cols = shutil.get_terminal_size().columns
        print("\r" + " " * max(cols - 1, 1) + "\r", end="")
        _status_shown = False


def _draw_status():
    global _status_shown
    if _status_fn:
        print("\r" + _status_fn(), end="", flush=True)
        _status_shown = True


def set_status(fn):
    global _status_fn
    with _lock:
        _wipe_status()
        _status_fn = fn
        _draw_status()


def refresh_status():
    with _lock:
        _wipe_status()
        _draw_status()


def format_line(msg, error=False, now=None):
    now = now or datetime.now()
    stamp = f"[{now:{LOG_TIME_FORMAT}}]"
    if not supports_color():
        return f"{stamp} {msg}"
    if error:
        return f"{ERROR_COLOR}{stamp} {msg}{_RESET}"
    return f"{HOUR_COLORS[now.hour]}{stamp}{_RESET} {msg}"


def log(msg, error=False):
    with _lock:
        _wipe_status()
        print(format_line(msg, error), flush=True)
        _draw_status()


def alert(msg):
    """上下空出多行並用醒目紅色凸顯的警報訊息。"""
    banner = "=" * 56
    now = datetime.now()
    stamp = f"[{now:{LOG_TIME_FORMAT}}]"
    with _lock:
        _wipe_status()
        print("\n\n\n", end="", flush=True)
        if supports_color():
            print(f"{ALERT_COLOR}{banner}\n{stamp} [警報] {msg}\n{banner}{_RESET}", flush=True)
        else:
            print(f"{banner}\n{stamp} [警報] {msg}\n{banner}", flush=True)
        print("\n\n", end="", flush=True)
        _draw_status()


def format_error(err):
    tb = traceback.extract_tb(err.__traceback__)
    where = f"{Path(tb[-1].filename).name}:{tb[-1].lineno}" if tb else "?"
    return f"{type(err).__name__}：{str(err)[:ERROR_TEXT_MAX]}（{where}）"


def _cols(text):
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in text)


def _clock(seconds):
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


class ProgressBar:
    """固定顯示在終端機最底部的進度條。"""

    def __init__(
        self,
        total,
        *,
        prefix="進度",
        width=PROGRESS_WIDTH,
        fill=PROGRESS_FILL,
        empty=PROGRESS_EMPTY,
        show_percent=True,
        show_count=True,
        show_eta=True,
        rainbow=None,
        hue=PROGRESS_HUE,
    ):
        if total < 1:
            raise ValueError("total 必須 >= 1")
        self.total = total
        self.prefix = prefix
        self.width = width
        self.fill = fill
        self.empty = empty
        self.show_percent = show_percent
        self.show_count = show_count
        self.show_eta = show_eta
        self.hue = hue
        rainbow = PROGRESS_RAINBOW if rainbow is None else rainbow
        self.rainbow = rainbow and supports_color()
        self.n = 0
        self.started = time.time()

    def __enter__(self):
        self.started = time.time()
        set_status(self.render)
        return self

    def __exit__(self, *exc):
        set_status(None)
        print(self.render(), flush=True)

    def advance(self, step=1):
        self.n = min(self.total, self.n + step)
        refresh_status()

    def eta_text(self):
        if self.n >= self.total:
            return "完成"
        if self.n == 0:
            return "剩餘 --:--"
        elapsed = time.time() - self.started
        return f"剩餘 {_clock(elapsed / self.n * (self.total - self.n))}"

    def cells(self, filled, width):
        if not self.rainbow:
            return self.fill * filled + self.empty * (width - filled)
        start, end = self.hue
        done = []
        for i in range(filled):
            h = (start + (end - start) * i / max(width - 1, 1)) / 360
            r, g, b = (round(c * 255) for c in colorsys.hsv_to_rgb(h, 0.75, 1.0))
            done.append(f"\x1b[38;2;{r};{g};{b}m{self.fill}")
        return "".join(done) + f"{_DIM}{self.empty * (width - filled)}{_RESET}"

    def render(self):
        ratio = self.n / self.total
        tail = []
        if self.show_percent:
            tail.append(f"{ratio:4.0%}")
        if self.show_count:
            tail.append(f"{self.n}/{self.total}")
        if self.show_eta:
            tail.append(self.eta_text())
        room = shutil.get_terminal_size().columns - _MARGIN
        while True:
            used = _cols(" ".join([self.prefix, "[]"] + tail))
            width = min(self.width, room - used)
            if width >= _MIN_BAR or not tail:
                break
            tail.pop()
        width = max(width, 1)
        bar = f"[{self.cells(int(width * ratio), width)}]"
        return " ".join([self.prefix, bar] + tail)
