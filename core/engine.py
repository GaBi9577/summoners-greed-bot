"""腳本執行引擎與命令列參數工具：包含 StateBot（狀態機）與 RoutineBot（固定流程）。"""
import argparse
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

from .console import format_error, log
from .phone import ColorPoint, Phone, WaitTimeout
from .settings import (
    CONFIRM_HITS,
    COOLDOWN,
    HEIGHT,
    LOOP_INTERVAL,
    POLL_INTERVAL,
    RETRY_SECONDS,
    WIDTH,
)


# ==========================================
# 命令列參數解析
# ==========================================
def parse_runs_by_cost(cost, argv=None):
    """讀取持有數量，計算可執行次數 = 數量 // cost。"""
    p = argparse.ArgumentParser(description=f"依手上的數量連續執行，每次花 {cost}")
    p.add_argument("amount", type=int, help=f"手上的數量；跑 數量 // {cost} 次")
    args = p.parse_args(argv)
    runs = args.amount // cost
    if runs < 1:
        p.error(f"數量不足：{args.amount} < {cost}，連一次都跑不了")
    return runs


def parse_runs(argv=None):
    """讀取重複執行次數 N（正整數）。"""
    p = argparse.ArgumentParser(description="重複執行 N 次")
    p.add_argument("runs", type=int, help="要跑幾次（正整數）")
    args = p.parse_args(argv)
    if args.runs < 1:
        p.error("次數要 >= 1")
    return args.runs


def parse_xy(argv=None):
    """讀取重新進關的 (X, Y) 座標，超出範圍直接報錯。"""
    p = argparse.ArgumentParser(description="Summoner's Greed 掛機腳本")
    p.add_argument("x", type=int, help=f"重新進關的 x 座標 (0-{WIDTH - 1})")
    p.add_argument("y", type=int, help=f"重新進關的 y 座標 (0-{HEIGHT - 1})")
    args = p.parse_args(argv)
    if not (0 <= args.x < WIDTH and 0 <= args.y < HEIGHT):
        p.error(f"座標超出範圍，x 要在 0-{WIDTH - 1}，y 要在 0-{HEIGHT - 1}")
    return args.x, args.y


# ==========================================
# 基礎引擎類別
# ==========================================
class BaseBot:
    """所有機器人引擎的共同基底：管理連線、重試迴圈與執行次數上限。"""

    def __init__(self, phone=None, max_runs=None):
        self.phone = phone or Phone()
        self.max_runs = max_runs
        self.runs = 0
        self.done = False

    def check_done(self):
        if self.max_runs is not None and self.runs >= self.max_runs:
            self.done = True

    def tick(self):
        raise NotImplementedError

    def start(self):
        """啟動主迴圈，支援 Ctrl+C 正常結束與斷線自動重試。"""
        last_err = None
        try:
            while not self.done:
                try:
                    self.tick()
                    last_err = None
                except KeyboardInterrupt:
                    raise
                except Exception as e:
                    err_msg = format_error(e)
                    if err_msg != last_err:
                        last_err = err_msg
                        log(f"執行異常，{RETRY_SECONDS} 秒後重試：{err_msg}", error=True)
                    time.sleep(RETRY_SECONDS)
        except KeyboardInterrupt:
            log("使用者手動停止腳本")


# ==========================================
# 狀態機模式（StateBot）
# ==========================================
@dataclass(frozen=True)
class State:
    """狀態機單一規則：所有 probes 命中時執行 action(phone)。"""
    name: str
    probes: tuple[ColorPoint, ...]
    action: Callable[[Phone], None]
    silent_log: bool = False    # True：不逐次印 log，只累計次數
    is_round_end: bool = False  # True：代表一局結束，印出結算與累計

    def match(self, img):
        return all(p.match(img) for p in self.probes)


class StateBot(BaseBot):
    """狀態機引擎：不斷掃描畫面，符合哪個 State 就執行對應動作。"""

    def __init__(self, states, phone=None, max_runs=None):
        super().__init__(phone=phone, max_runs=max_runs)
        self.states = states
        self.last_state = None
        self.hits = 0
        self.counts = Counter()
        self.handled_state = None

    def detect(self, img):
        return next((s for s in self.states if s.match(img)), None)

    def summary(self):
        return " ".join(
            f"{s.name.removeprefix('trader_')} {self.counts[s.name]}"
            for s in self.states
            if s.silent_log and s.name.startswith("trader")
        )

    def report_run(self, state):
        text = self.summary()
        return f"{state.name}｜{text}" if text else f"{state.name}｜第 {self.runs} 次"

    def handle(self, state):
        new_run = state.is_round_end and state is not self.handled_state
        if state.silent_log:
            self.counts[state.name] += 1
        elif not state.is_round_end:
            log(f"狀態：{state.name}")
        state.action(self.phone)
        self.handled_state = state
        if new_run:
            self.runs += 1
            log(self.report_run(state))
            self.counts.clear()
        time.sleep(COOLDOWN)
        if new_run:
            self.check_done()

    def tick(self):
        state = self.detect(self.phone.grab())
        self.hits = self.hits + 1 if state is not None and state is self.last_state else 1
        self.last_state = state
        if state is not None and self.hits >= CONFIRM_HITS:
            self.handle(state)
            self.last_state, self.hits = None, 0
        time.sleep(POLL_INTERVAL)


# ==========================================
# 固定流程模式（RoutineBot）
# ==========================================
@dataclass(frozen=True)
class Routine:
    """固定流程單一規則：回到基準畫面後，若 trigger 亮起就執行 action(phone)。"""
    name: str
    trigger: ColorPoint
    action: Callable[[Phone], None]
    on_finish: Callable[[Phone], None] | None = None
    silent_log: bool = False

    def match(self, img):
        return self.trigger.match(img)


class RoutineBot(BaseBot):
    """固定流程引擎：確認回到 home 畫面後，依序執行符合觸發條件的 Routine。"""

    def __init__(self, home, routines, phone=None, max_runs=None, on_run=None):
        super().__init__(phone=phone, max_runs=max_runs)
        self.home = home        # 簽章：home(phone)
        self.routines = routines
        self.on_run = on_run
        self.counts = Counter()
        self.last_timeout = None

    def execute(self, routine):
        routine.action(self.phone)
        self.runs += 1
        self.counts[routine.name] += 1
        if not routine.silent_log:
            log(f"{routine.name}完成（累計 {self.counts[routine.name]} 次）")
        if self.on_run:
            self.on_run()
        self.check_done()
        if routine.on_finish:
            routine.on_finish(self.phone)

    def cycle(self):
        self.home(self.phone)
        for routine in self.routines:
            if routine.match(self.phone.grab()):
                self.execute(routine)
                if self.done:
                    return
        time.sleep(LOOP_INTERVAL)

    def tick(self):
        try:
            self.cycle()
            self.last_timeout = None
        except WaitTimeout as e:
            if str(e) != self.last_timeout:
                self.last_timeout = str(e)
                log(f"逾時：{e}", error=True)
