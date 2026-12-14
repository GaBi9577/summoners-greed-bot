"""common_gacha：自動普通十連抽，抽完領一次任務獎勵。

執行：python common_gacha.py 數量      （Ctrl+C 隨時停止）
例：  python common_gacha.py 12345     → 12345 // 100 = 123 次，跑滿就停
"""
from core.console import ProgressBar
from core.engine import Routine, RoutineBot, parse_runs_by_cost
from core.phone import ColorPoint

SUMMON_COST = 100  # 每次十連抽花費（綠色寶珠）
GAP = 0.2          # 領任務各次點擊的間隔

# ---------- 辨識點 ----------
BATTLE = ColorPoint(642, 38, (253, 237, 163))
SUMMON_DOT = ColorPoint(42, 360, (173, 248, 83))
SUMMON_PAGE = ColorPoint(394, 1164, (252, 21, 255))
MISSION_CLAIM = ColorPoint(608, 224, (165, 239, 66))


def wait_battle(bot):
    """等待回到主戰鬥畫面。"""
    bot.wait_for(BATTLE, "戰鬥畫面")


def enter_summon(bot):
    """點擊召喚入口並等待召喚頁載入。"""
    bot.click(42, 360)
    bot.wait_for(SUMMON_PAGE, "召喚頁")


def draw_ten(bot):
    """普通十連抽、跳過動畫並確認結果。"""
    bot.click(168, 1230)
    bot.click(684, 1234, wait=0.5)
    bot.click(260, 888, wait=0.5)


def leave_summon(bot):
    """離開召喚頁面並確認回到戰鬥畫面。"""
    bot.click(674, 100)
    wait_battle(bot)


def claim_missions(bot):
    """打開任務頁面，若有可領取按鈕才依序點擊領取。"""
    bot.click(622, 100)
    if bot.wait_for(MISSION_CLAIM, "任務領取鈕", timeout=3, optional=True):
        bot.click(608, 224)
        bot.click(602, 386, wait=GAP)
        bot.click(598, 542, wait=GAP)
    bot.click(676, 96, wait=GAP)
    wait_battle(bot)


def summon(bot):
    enter_summon(bot)
    draw_ten(bot)


def after_summon(bot):
    bot.wait_for(SUMMON_PAGE, "召喚頁（結算後）")
    leave_summon(bot)
    claim_missions(bot)


SUMMON_AND_MISSION = Routine(
    "十連抽＋領任務",
    trigger=SUMMON_DOT,
    action=summon,
    on_finish=after_summon,
    silent_log=True,
)

if __name__ == "__main__":
    runs = parse_runs_by_cost(SUMMON_COST)
    with ProgressBar(runs, prefix="十連抽") as bar:
        RoutineBot(
            home=wait_battle,
            routines=(SUMMON_AND_MISSION,),
            max_runs=runs,
            on_run=bar.advance,
        ).start()
