"""trial_runner：自動重複挑戰試煉（使用 core.states 集中管理座標）。

執行：python trial_runner.py N      N = 要跑幾次（Ctrl+C 可隨時停止）
例：  python trial_runner.py 10
"""
from core.engine import State, StateBot, parse_runs
from core.states import TRIAL_CLEAR, TRIAL_RESTART_PAGE


def claim_result(bot):
    bot.click(TRIAL_CLEAR.click_point("continue"))


def restart_trial(bot):
    bot.click(TRIAL_RESTART_PAGE.click_point("free_challenge"))
    bot.click(350, 1200, wait=1.0)


STATES = (
    State("trial_restart", action=restart_trial, silent_log=True, probes=TRIAL_RESTART_PAGE.determines),
    State("trial_end", action=claim_result, is_round_end=True, probes=TRIAL_CLEAR.determines),
)

if __name__ == "__main__":
    StateBot(STATES, max_runs=parse_runs()).start()
