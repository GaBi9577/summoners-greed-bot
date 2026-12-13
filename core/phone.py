"""手機端 I/O 與畫面顏色辨識：點擊走 adb，畫面走 screenrecord 串流。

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
    """儲存一組「座標 (x, y) + 目標顏色 (R, G, B)」的辨識點。"""
    x: int
    y: int
    rgb: tuple

    def match(self, img):
        """檢查傳入截圖中該座標的顏色是否在容許誤差內。"""
        px = img.getpixel((self.x, self.y))
        return all(abs(a - b) < TOLERANCE for a, b in zip(px, self.rgb))


class ScreenStream:
    """背景執行緒持續解碼 screenrecord 串流，只保留最新一幀。"""

    def __init__(self, serial):
        self.serial = serial
        self.frame = None
        self.lock = threading.Lock()
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        last_err = None
        while True:
            try:
                self._run_once()
                last_err = None
            except Exception as e:
                err_msg = format_error(e)
                if err_msg != last_err:
                    last_err = err_msg
                    log(f"串流中斷 {err_msg}", error=True)
            time.sleep(1)

    def _run_once(self):
        cmd = [
            adb_path(), "-s", self.serial, "exec-out", "screenrecord",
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
    """代表模擬器手機本體，統一提供點擊、等待、截圖與辨識操作。"""

    def __init__(self, device=None, stream=None):
        if device is None:
            device = adb.device()
        if stream is None:
            stream = ScreenStream(device.serial)
        self.device = device
        self.stream = stream

    def grab(self):
        """取得當下最新畫面（PIL Image）。"""
        return self.stream.latest()

    def click(self, x, y, wait=0.0):
        """點擊座標 (x, y)；wait = 點擊前先等幾秒。"""
        if wait > 0:
            time.sleep(wait)
        self.device.click(x, y)

    def sleep(self, seconds):
        """單純等待指定秒數。"""
        time.sleep(seconds)

    def is_visible(self, point):
        """立刻看一眼當下畫面是否符合指定的辨識點（不等待）。"""
        return point.match(self.grab())

    def wait_for(self, point, name, timeout=WAIT_TIMEOUT, optional=False):
        """等到畫面出現指定辨識點（連續 CONFIRM_HITS 次命中）。"""
        deadline = time.time() + timeout
        hits = 0
        while time.time() < deadline:
            hits = hits + 1 if point.match(self.grab()) else 0
            if hits >= CONFIRM_HITS:
                return True
            time.sleep(POLL_INTERVAL)
        if not optional:
            raise WaitTimeout(name)
        return False

    def screenshot(self, wait=0.0, folder=BATTLE_DIR):
        """存下當前畫面為 PNG（檔名為日期時間，到分鐘）。"""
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
