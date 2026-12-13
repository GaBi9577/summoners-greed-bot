"""trial_runner：自動重複挑戰試煉。

執行：python trial_runner.py N      N = 要跑幾次（Ctrl+C 可隨時停止）
例：  python trial_runner.py 10
"""
from core.engine import State, StateBot, parse_runs
from core.phone import ColorPoint


def claim_result(bot):
    """試煉結束時點擊結算。"""
    bot.click(494, 984)


def restart_trial(bot):
    """點擊重新挑戰，並等待 1 秒後點擊準備畫面的確定。"""
    bot.click(603, 924)
    bot.click(350, 1200, wait=1.0)


STATES = (
    # 較嚴格的（兩個辨識點）排前面，避免被 trial_end 搶先命中
    State(
        "trial_restart",
        action=restart_trial,
        silent_log=True,
        probes=(
            ColorPoint(603, 924, (171, 245, 72)),
            ColorPoint(282, 946, (11, 193, 242)),
        ),
    ),
    State(
        "trial_end",
        action=claim_result,
        is_round_end=True,
        probes=(ColorPoint(494, 984, (158, 233, 59)),),
    ),
)

if __name__ == "__main__":
    StateBot(STATES, max_runs=parse_runs()).start()
