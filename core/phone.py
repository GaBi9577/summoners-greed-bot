"""手機端 I/O 與畫面顏色辨識：點擊／滑動改走單一常駐 adb shell 管線（消除 Port 5037 短連線風暴），畫面走 screenrecord 串流。

直接執行可測試連線並抓座標顏色：
    python -m core.phone
    python -m core.phone 350 900
"""
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import av
from adbutils import adb, adb_path

from .console import format_error, log
from .settings import (
    BATTLE_DIR,
    CONFIRM_HITS,
    FIRST_FRAME_TIMEOUT,
    HEIGHT,
    MAP_SWIPE_DURATION_MS,
    POLL_INTERVAL,
    STREAM_BITRATE,
    STREAM_SECONDS,
    TOLERANCE,
    WAIT_TIMEOUT,
    WIDTH,
)


class WaitTimeout(TimeoutError):
    """wait_for 超過上限時間仍未等到目標畫面時拋出。"""


@dataclass(frozen=True)
class ColorPoint:
    """儲存一組「座標 (x, y) + 目標顏色 (R, G, B)」的可辨識／可點擊點。"""
    x: int
    y: int
    rgb: tuple
    name: str = ""

    def match(self, img):
        """檢查傳入截圖中該座標的顏色是否在容許誤差內。"""
        px = img.getpixel((self.x, self.y))
        return all(abs(a - b) < TOLERANCE for a, b in zip(px, self.rgb))


class PersistentShell:
    """維持一條常駐的 `adb -s <serial> shell` 子程序，避免高頻點擊對 5037 產生大量短連線。"""

    def __init__(self, serial):
        self.serial = serial
        self._lock = threading.Lock()
        self._proc = None
        self._open()

    def _open(self):
        self.close()
        cmd = [adb_path(), "-s", self.serial, "shell"]
        self._proc = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            bufsize=1,
        )

    def send(self, command: str):
        with self._lock:
            if self._proc is None or self._proc.poll() is not None:
                self._open()
            assert self._proc is not None and self._proc.stdin is not None
            self._proc.stdin.write(command + "\n")
            self._proc.stdin.flush()

    def reconnect(self, serial: str):
        with self._lock:
            self.serial = serial
            self._open()

    def close(self):
        if self._proc is not None:
            try:
                if self._proc.poll() is None:
                    self._proc.kill()
                    self._proc.wait(timeout=2)
            except Exception:
                pass
            self._proc = None


class ScreenStream:
    """背景執行緒持續解碼 screenrecord 串流，斷線時自動重抓可用 ADB 序號。"""

    def __init__(self, serial=None):
        self.serial = serial
        self.frame = None
        self.lock = threading.Lock()
        threading.Thread(target=self._loop, daemon=True).start()

    def _resolve_serial(self):
        return adb.device().serial

    def _loop(self):
        last_err = None
        while True:
            try:
                if not self.serial:
                    self.serial = self._resolve_serial()
                self._run_once(self.serial)
                last_err = None
            except Exception as e:
                with self.lock:
                    self.frame = None
                self.serial = None
                err_msg = format_error(e)
                if err_msg != last_err:
                    last_err = err_msg
                    log(f"串流中斷，準備自動重連：{err_msg}", error=True)
            time.sleep(1)

    def _run_once(self, serial):
        cmd = [
            adb_path(), "-s", serial, "exec-out", "screenrecord",
            "--output-format=h264", "--size", f"{WIDTH}x{HEIGHT}",
            "--bit-rate", str(STREAM_BITRATE),
            "--time-limit", str(STREAM_SECONDS), "-",
        ]
        proc = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=0
        )
        codec = av.CodecContext.create("h264", "r")
        ok = False
        try:
            while chunk := proc.stdout.read(65536):
                ok = ok or b"\x00\x00\x00\x01" in chunk
                for packet in codec.parse(chunk):
                    for frame in codec.decode(packet):
                        with self.lock:
                            self.frame = frame
        finally:
            proc.kill()
            proc.wait()
            if not ok:
                with self.lock:
                    self.frame = None

    def latest(self):
        """回傳最新畫面（PIL RGB）；等不到第一張就丟 TimeoutError。"""
        deadline = time.time() + FIRST_FRAME_TIMEOUT
        while True:
            with self.lock:
                frame = self.frame
            if frame is not None:
                img = frame.to_image().convert("RGB")
                return img if img.size == (WIDTH, HEIGHT) else img.resize((WIDTH, HEIGHT))
            if time.time() > deadline:
                raise TimeoutError("等不到串流畫面")
            time.sleep(0.1)


class Phone:
    """代表模擬器手機本體，統一提供點擊、滑動、等待、截圖與辨識操作。"""

    def __init__(self, device=None, stream=None):
        self.device = device or adb.device()
        self.serial = self.device.serial
        self.shell = PersistentShell(self.serial)
        self.stream = stream or ScreenStream(self.serial)

    def reconnect(self):
        """ADB 斷線或異常時重新取得裝置連線並重建長連線 shell。"""
        self.device = adb.device()
        self.serial = self.device.serial
        self.shell.reconnect(self.serial)
        self.stream.serial = self.serial

    def grab(self):
        """取得當下最新畫面（PIL Image）。"""
        return self.stream.latest()

    def click(self, x_or_point, y=None, wait=0.0):
        """透過常駐 adb shell 點擊座標 (x, y) 或 ColorPoint 物件。"""
        if isinstance(x_or_point, ColorPoint):
            tx, ty = x_or_point.x, x_or_point.y
        else:
            tx, ty = x_or_point, y
        if wait > 0:
            time.sleep(wait)
        cmd = f"input tap {int(tx)} {int(ty)}"
        try:
            self.shell.send(cmd)
        except Exception:
            self.reconnect()
            self.shell.send(cmd)

    def swipe(self, x1, y1, x2, y2, duration_ms=MAP_SWIPE_DURATION_MS, wait=0.0):
        """透過常駐 adb shell 滑動螢幕。"""
        if wait > 0:
            time.sleep(wait)
        cmd = f"input swipe {int(x1)} {int(y1)} {int(x2)} {int(y2)} {int(duration_ms)}"
        try:
            self.shell.send(cmd)
        except Exception:
            self.reconnect()
            self.shell.send(cmd)

    def sleep(self, seconds):
        time.sleep(seconds)

    def is_visible(self, point):
        return point.match(self.grab())

    def wait_for(self, point, name="", timeout=WAIT_TIMEOUT, optional=False):
        label = name or point.name or f"({point.x},{point.y})"
        deadline = time.time() + timeout
        hits = 0
        while time.time() < deadline:
            hits = hits + 1 if point.match(self.grab()) else 0
            if hits >= CONFIRM_HITS:
                return True
            time.sleep(POLL_INTERVAL)
        if not optional:
            raise WaitTimeout(label)
        return False

    def screenshot(self, wait=0.0, folder=BATTLE_DIR):
        if wait > 0:
            time.sleep(wait)
        folder = Path(folder)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{time.strftime('%Y%m%d_%H%M')}.png"
        self.grab().save(path)
        log(f"已存戰鬥畫面：{path}")


if __name__ == "__main__":
    d = adb.device()
    img = d.screenshot().convert("RGB")
    img.save("shot.png")
    print("已存檔 shot.png，解析度:", img.size)
    if len(sys.argv) == 3:
        px_x, px_y = int(sys.argv[1]), int(sys.argv[2])
        print(f"RGB at ({px_x}, {px_y}) = {img.getpixel((px_x, px_y))}")
