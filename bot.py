"""Summoner's Greed 主線掛機：依畫面顏色判斷狀態並點擊。

執行：python bot.py X Y      X Y = 「重新進關」要點的座標（Ctrl+C 停止）
例：  python bot.py 350 900
需要：pip install adbutils pillow av
"""
from core.console import log
from core.engine import State, StateBot, parse_xy
from core.phone import ColorPoint


def accept_trader(bot):
    """遇到綠帽商人時，點擊接受並確認。"""
    bot.click(600, 700)
    bot.click(350, 700, wait=0.5)


def refuse_trader(bot):
    """遇到看廣告的藍帽商人時，點擊拒絕。"""
    bot.click(200, 700)


def confirm_prepare(bot):
    """戰鬥準備畫面點擊確定，並於 1 秒後截圖留存。"""
    bot.click(350, 1200)
    bot.screenshot(wait=1.0)


def build_states(restart_xy):
    def restart(bot):
        bot.click(*restart_xy, wait=1.0)

    def time_travel(bot):
        bot.click(200, 950)
        bot.click(200, 900, wait=0.5)
        restart(bot)

    def next_stage(bot):
        bot.click(350, 1000)
        restart(bot)

    return (
        State(
            "trader_coin",
            action=accept_trader,
            silent_log=True,
            probes=(ColorPoint(600, 860, (72, 179, 113)),),
        ),
        State(
            "trader_ad",
            action=refuse_trader,
            silent_log=True,
            probes=(ColorPoint(600, 860, (75, 141, 207)),),
        ),
        State(
            "fail",
            action=time_travel,
            is_round_end=True,
            probes=(
                ColorPoint(200, 950, (154, 229, 55)),
                ColorPoint(500, 950, (8, 182, 233)),
            ),
        ),
        State(
            "clear",
            action=next_stage,
            is_round_end=True,
            probes=(ColorPoint(650, 50, (74, 221, 254)),),
        ),
        State(
            "prepare",
            action=confirm_prepare,
            silent_log=True,
            probes=(
                ColorPoint(350, 1200, (167, 241, 68)),
                ColorPoint(360, 1065, (142, 55, 26)),
            ),
        ),
    )


if __name__ == "__main__":
    xy = parse_xy()
    log(f"重新進關座標 {xy}")
    StateBot(build_states(xy)).start()
