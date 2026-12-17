"""common_gacha：自動普通十連抽，每次抽完進出 mission page 領獎一次。

執行：python common_gacha.py 數量      （Ctrl+C 隨時停止）
例：  python common_gacha.py 12345     → 12345 // 100 = 123 次，跑滿就停
"""
from core.console import ProgressBar
from core.engine import Routine, RoutineBot, claim_missions_once, parse_runs_by_cost
from core.states import BATTLE, SUMMON_PAGE, SUMMON_RESULT, SUMMONING

SUMMON_COST = 100  # 每次十連抽花費（綠色寶珠）
GAP = 0.2          # 領任務各次點擊的間隔


def wait_battle(bot):
    bot.wait_for(BATTLE.determines[0], "戰鬥畫面")


def enter_summon(bot):
    bot.click(BATTLE.click_point("summon_page_entrance"))
    bot.wait_for(SUMMON_PAGE.determines[0], "召喚頁")


def draw_ten(bot):
    bot.click(SUMMON_PAGE.click_point("orb_gacha"))
    bot.wait_for(SUMMONING.determines[1], "略過動畫", timeout=5, optional=True)
    bot.click(SUMMONING.click_point("skip"))
    bot.wait_for(SUMMON_RESULT.determines[1], "抽卡結果確定", timeout=5, optional=True)
    bot.click(SUMMON_RESULT.click_point("okay"))


def leave_summon(bot):
    bot.click(SUMMON_PAGE.click_point("close"))
    wait_battle(bot)


def summon(bot):
    enter_summon(bot)
    draw_ten(bot)


def after_summon(bot):
    bot.wait_for(SUMMON_PAGE.determines[0], "召喚頁（結算後）")
    leave_summon(bot)
    claim_missions_once(bot, gap=GAP)


SUMMON_AND_MISSION = Routine(
    "十連抽＋領任務",
    trigger=BATTLE.click_point("summon_page_entrance"),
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
