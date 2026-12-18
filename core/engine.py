"""腳本執行引擎：支援狀態追蹤 (prev_status)、卡死停機保護、unknown 警報與逃生復原。"""
import argparse
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

from .console import alert, format_error, log
from .phone import ColorPoint, Phone, WaitTimeout
from .settings import (
    CONFIRM_HITS,
    COOLDOWN,
    HEIGHT,
    LOOP_INTERVAL,
    MAX_STUCK_COUNT,
    POLL_INTERVAL,
    RETRY_SECONDS,
    UNKNOWN_ALERT_SECONDS,
    WIDTH,
)
from .states import (
    AD_TRADER,
    BATTLE,
    BATTLE_CLEAR,
    CHOOSE_MAP_BOTTOM,
    CHOOSE_MAP_TOP,
    GOLD_TRADER,
    GOLD_TRADER_ACCEPTED,
    MISSION_PAGE,
    MISSION_SLOTS,
    SETTING_PAGE,
    SUMMON_PAGE,
    SUMMON_RESULT,
    SUMMONING,
    TRIAL_CLEAR,
    TRIAL_RESTART_PAGE,
    ScreenStatus,
    detect_status,
)


# ==========================================
# 命令列參數解析
# ==========================================
def parse_runs_by_cost(cost, argv=None):
    p = argparse.ArgumentParser(description=f"依手上的數量連續執行，每次花 {cost}")
    p.add_argument("amount", type=int, help=f"手上的數量；跑 數量 // {cost} 次")
    args = p.parse_args(argv)
    runs = args.amount // cost
    if runs < 1:
        p.error(f"數量不足：{args.amount} < {cost}，連一次都跑不了")
    return runs


def parse_runs(argv=None):
    p = argparse.ArgumentParser(description="重複執行 N 次")
    p.add_argument("runs", type=int, help="要跑幾次（正整數）")
    args = p.parse_args(argv)
    if args.runs < 1:
        p.error("次數要 >= 1")
    return args.runs


def parse_xy(argv=None):
    p = argparse.ArgumentParser(description="Summoner's Greed 掛機腳本")
    p.add_argument("x", type=int, help=f"重新進關的 x 座標 (0-{WIDTH - 1})")
    p.add_argument("y", type=int, help=f"重新進關的 y 座標 (0-{HEIGHT - 1})")
    args = p.parse_args(argv)
    if not (0 <= args.x < WIDTH and 0 <= args.y < HEIGHT):
        p.error(f"座標超出範圍，x 要在 0-{WIDTH - 1}，y 要在 0-{HEIGHT - 1}")
    return args.x, args.y


# ==========================================
# 共用流程：領任務（含雙重進出驗證）與逃生復原
# ==========================================
def claim_missions_once(phone: Phone, gap=0.2):
    """進入 mission page，只點擊符合綠色 (165,239,66) 的槽位，完成後關閉離開。"""
    phone.click(BATTLE.click_point("mission_page_entrance"))
    deadline = time.time() + 5
    hits = 0
    found = False
    while time.time() < deadline:
        hits = hits + 1 if MISSION_PAGE.match(phone.grab()) else 0
        if hits >= CONFIRM_HITS:
            found = True
            break
        time.sleep(POLL_INTERVAL)
    if not found:
        return False

    img = phone.grab()
    clicked = 0
    for slot in MISSION_SLOTS:
        if slot.match(img):
            phone.click(slot, wait=gap)
            clicked += 1
    phone.click(MISSION_PAGE.click_point("close"), wait=gap)
    phone.wait_for(BATTLE.determines[0], "battle", timeout=5, optional=True)
    return clicked > 0


def claim_missions_twice(phone: Phone, gap=0.2):
    """依需求：進去 mission page 領一次離開，再進去一次領一次退出。"""
    claim_missions_once(phone, gap=gap)
    claim_missions_once(phone, gap=gap)


KEEP_STATUSES = {
    TRIAL_CLEAR.name,
    TRIAL_RESTART_PAGE.name,
    CHOOSE_MAP_TOP.name,
    CHOOSE_MAP_BOTTOM.name,
    BATTLE_CLEAR.name,
}


def recover_to_battle(phone: Phone, status: ScreenStatus) -> bool:
    """依據當前狀態執行逃生路線回到 battle 頁面。"""
    name = status.name
    if name in KEEP_STATUSES or name == BATTLE.name:
        return False
    if name == GOLD_TRADER.name:
        phone.click(GOLD_TRADER.click_point("accept"))
        return True
    if name == GOLD_TRADER_ACCEPTED.name:
        phone.click(GOLD_TRADER_ACCEPTED.click_point("okay"))
        return True
    if name == AD_TRADER.name:
        phone.click(AD_TRADER.click_point("deny"))
        return True
    if name == SUMMONING.name:
        phone.click(SUMMONING.click_point("skip"))
        return True
    if name == SUMMON_RESULT.name:
        phone.click(SUMMON_RESULT.click_point("okay"))
        return True
    if name == SUMMON_PAGE.name:
        phone.click(SUMMON_PAGE.click_point("close"))
        return True
    if name == MISSION_PAGE.name:
        phone.click(MISSION_PAGE.click_point("close"))
        return True
    if name == SETTING_PAGE.name:
        phone.click(SETTING_PAGE.click_point("close"))
        return True
    return False


# ==========================================
# 基礎引擎類別
# ==========================================
class BaseBot:
    """管理連線、prev_status、卡死停機保護與 unknown 警報。"""

    def __init__(self, phone=None, max_runs=None):
        self.phone = phone or Phone()
        self.max_runs = max_runs
        self.runs = 0
        self.done = False
        self.prev_status: str | None = None
        self.stuck_count = 0
        self.unknown_since: float | None = None
        self.unknown_alerted = False

    def record_before_click(self, status_name: str | None):
        """點擊之前把目前 status 複製到 prev_status，並檢查連續卡死上限。"""
        if status_name is not None and status_name == self.prev_status:
            self.stuck_count += 1
        else:
            self.stuck_count = 1
        self.prev_status = status_name

        if self.stuck_count >= MAX_STUCK_COUNT:
            alert(f"連續 {self.stuck_count} 次停留在狀態 [{status_name}] 無法推進，強制停機！")
            self.done = True
            return False
        return True

    def check_unknown(self, status: ScreenStatus | None):
        """畫面處於 unknown 超過 60 秒時發送醒目警報。"""
        if status is not None:
            self.unknown_since = None
            self.unknown_alerted = False
            return
        if self.unknown_since is None:
            self.unknown_since = time.time()
        elif not self.unknown_alerted and (time.time() - self.unknown_since >= UNKNOWN_ALERT_SECONDS):
            self.unknown_alerted = True
            alert(f"畫面已連續 {UNKNOWN_ALERT_SECONDS} 秒處於 unknown 狀態（前一個狀態：{self.prev_status}）")

    def check_done(self):
        if self.max_runs is not None and self.runs >= self.max_runs:
            self.done = True

    def tick(self):
        raise NotImplementedError

    def start(self):
        last_err = None
        try:
            while not self.done:
                try:
                    self.tick()
                    last_err = None
                except KeyboardInterrupt:
                    raise
                except Exception as e:
                    # 發生 ADB 斷線或串流逾時等例外時重置卡死計數，避免重連後誤殺停機
                    self.stuck_count = 0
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
    name: str
    probes: tuple[ColorPoint, ...]
    action: Callable[[Phone], None]
    silent_log: bool = False
    is_round_end: bool = False

    def match(self, img):
        return all(p.match(img) for p in self.probes)


class StateBot(BaseBot):
    def __init__(self, states, phone=None, max_runs=None, enable_recovery=True):
        super().__init__(phone=phone, max_runs=max_runs)
        self.states = states
        self.enable_recovery = enable_recovery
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
        if not self.record_before_click(state.name):
            return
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
        img = self.phone.grab()
        screen_status = detect_status(img)
        self.check_unknown(screen_status)

        state = self.detect(img)
        self.hits = self.hits + 1 if state is not None and state is self.last_state else 1
        self.last_state = state
        if state is not None and self.hits >= CONFIRM_HITS:
            self.handle(state)
            self.last_state, self.hits = None, 0
        elif (
            state is None
            and self.enable_recovery
            and screen_status is not None
            and self.prev_status is not None
            and screen_status.name != self.prev_status
        ):
            if recover_to_battle(self.phone, screen_status):
                log(f"狀態偏離 ({self.prev_status} -> {screen_status.name})，執行復原")
                self.prev_status = screen_status.name
                time.sleep(COOLDOWN)
        time.sleep(POLL_INTERVAL)


# ==========================================
# 固定流程模式（RoutineBot）
# ==========================================
@dataclass(frozen=True)
class Routine:
    name: str
    trigger: ColorPoint
    action: Callable[[Phone], None]
    on_finish: Callable[[Phone], None] | None = None
    silent_log: bool = False

    def match(self, img):
        return self.trigger.match(img)


class RoutineBot(BaseBot):
    def __init__(self, home, routines, phone=None, max_runs=None, on_run=None):
        super().__init__(phone=phone, max_runs=max_runs)
        self.home = home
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
