"""Summoner's Greed 主線掛機：
啟動時自動進入 setting -> choose map 並彈出 tkinter 視窗供點擊地圖座標，
之後自動處理商人、失敗重來、過關繼續，並在每次 battle clear 重新進關後領兩次任務。

執行：python bot.py
"""
from core.console import log
from core.engine import State, StateBot, claim_missions_twice
from core.map_picker import pick_map_xy
from core.phone import Phone
from core.states import (
    AD_TRADER,
    BATTLE,
    BATTLE_CLEAR,
    BATTLE_PREPARE,
    FAIL,
    GOLD_TRADER,
    GOLD_TRADER_ACCEPTED,
    SETTING_PAGE,
)


def accept_trader(bot):
    bot.click(GOLD_TRADER.click_point("accept"))


def accept_trader_okay(bot):
    bot.click(GOLD_TRADER_ACCEPTED.click_point("okay"))


def refuse_trader(bot):
    bot.click(AD_TRADER.click_point("deny"))


def confirm_prepare(bot):
    bot.click(BATTLE_PREPARE.click_point("confirm"))
    bot.screenshot(wait=1.0)


def open_choose_map_and_pick(phone: Phone) -> tuple[int, int]:
    """從 battle 進入 setting -> choose map，開啟 tkinter 視窗讓使用者點擊座標。"""
    phone.click(BATTLE.click_point("setting_entrance"))
    phone.wait_for(SETTING_PAGE.determines[0], "setting page", timeout=10)
    phone.click(SETTING_PAGE.click_point("choose_map_entrance"))
    phone.sleep(0.8)
    return pick_map_xy(phone)


def build_states(restart_xy: tuple[int, int]):
    def restart(bot):
        bot.click(*restart_xy, wait=1.0)

    def time_travel(bot):
        bot.click(FAIL.click_point("time_travel_entrance"))
        bot.click(200, 900, wait=0.5)
        restart(bot)

    def next_stage(bot):
        bot.click(BATTLE_CLEAR.click_point("continue"))
        restart(bot)
        bot.wait_for(BATTLE_PREPARE.determines[0], "battle prepare", timeout=10, optional=True)
        bot.click(BATTLE_PREPARE.click_point("confirm"))
        bot.wait_for(BATTLE.determines[0], "battle", timeout=10, optional=True)
        claim_missions_twice(bot)

    return (
        State("trader_coin", action=accept_trader, silent_log=True, probes=GOLD_TRADER.determines),
        State("trader_coin_ok", action=accept_trader_okay, silent_log=True, probes=GOLD_TRADER_ACCEPTED.determines),
        State("trader_ad", action=refuse_trader, silent_log=True, probes=AD_TRADER.determines),
        State("fail", action=time_travel, is_round_end=True, probes=FAIL.determines),
        State("clear", action=next_stage, is_round_end=True, probes=BATTLE_CLEAR.determines),
        State("prepare", action=confirm_prepare, silent_log=True, probes=BATTLE_PREPARE.determines),
    )


if __name__ == "__main__":
    phone = Phone()
    xy = open_choose_map_and_pick(phone)
    log(f"重新進關座標已鎖定：{xy}")
    StateBot(build_states(xy), phone=phone).start()
