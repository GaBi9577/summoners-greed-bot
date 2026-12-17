"""集中管理所有畫面狀態 (Status) 的判定點 (D) 與可點擊點 (C)。"""
from dataclasses import dataclass, field

from .phone import ColorPoint


@dataclass(frozen=True)
class ScreenStatus:
    """單一畫面狀態：包含判定點 (determines) 與具名可點擊點 (clicks)。"""
    name: str
    determines: tuple[ColorPoint, ...]
    clicks: dict[str, ColorPoint] = field(default_factory=dict)

    def match(self, img):
        return all(p.match(img) for p in self.determines)

    def click_point(self, label):
        return self.clicks[label]


# ==========================================
# 所有畫面狀態定義（來源：stats-points.txt 與後續微調）
# ==========================================
BATTLE = ScreenStatus(
    name="battle",
    determines=(
        ColorPoint(642, 38, (253, 237, 163), "stage_gap"),
        ColorPoint(42, 360, (173, 248, 83), "summon_orb"),
    ),
    clicks={
        "summon_page_entrance": ColorPoint(42, 360, (173, 248, 83), "summon page entrance"),
        "mission_page_entrance": ColorPoint(606, 114, (160, 62, 30), "mission page entrance"),
        "setting_entrance": ColorPoint(700, 108, (118, 50, 32), "setting entrance"),
    },
)

BATTLE_CLEAR = ScreenStatus(
    name="battle_clear",
    determines=(
        ColorPoint(164, 992, (156, 230, 57), "continue_left"),
        ColorPoint(547, 991, (154, 229, 55), "continue_right"),
        ColorPoint(358, 831, (15, 27, 29), "not_trial_marker"),
    ),
    clicks={
        "continue": ColorPoint(547, 991, (154, 229, 55), "continue"),
    },
)

TRIAL_CLEAR = ScreenStatus(
    name="trial_clear",
    determines=(
        ColorPoint(164, 992, (156, 230, 57), "continue_left"),
        ColorPoint(547, 991, (154, 229, 55), "continue_right"),
        ColorPoint(358, 831, (3, 237, 178), "trial_marker"),
    ),
    clicks={
        "continue": ColorPoint(547, 991, (154, 229, 55), "continue"),
    },
)

FAIL = ScreenStatus(
    name="fail",
    determines=(
        ColorPoint(198, 989, (143, 217, 44), "time_travel"),
        ColorPoint(532, 991, (10, 175, 233), "retry"),
    ),
    clicks={
        "time_travel_entrance": ColorPoint(198, 989, (143, 217, 44), "time travel entrance"),
    },
)

BATTLE_PREPARE = ScreenStatus(
    name="battle_prepare",
    determines=(
        ColorPoint(267, 405, (7, 180, 238), "remove_monster_1"),
        ColorPoint(412, 402, (8, 180, 239), "remove_monster_2"),
    ),
    clicks={
        "confirm": ColorPoint(442, 1223, (150, 224, 51), "confirm"),
    },
)

MISSION_SLOTS = (
    ColorPoint(602, 225, (165, 239, 66), "claim slot 1"),
    ColorPoint(605, 384, (165, 239, 66), "claim slot 2"),
    ColorPoint(597, 545, (165, 239, 66), "claim slot 3"),
    ColorPoint(597, 705, (165, 239, 66), "claim slot 4"),
    ColorPoint(598, 865, (165, 239, 66), "claim slot 5"),
    ColorPoint(598, 1028, (165, 239, 66), "claim slot 6"),
)

MISSION_PAGE = ScreenStatus(
    name="mission_page",
    determines=(
        ColorPoint(127, 80, (142, 59, 35), "frame_top_left"),
        ColorPoint(611, 1165, (142, 59, 35), "frame_bottom_right"),
    ),
    clicks={
        "claim_slot_1": MISSION_SLOTS[0],
        "claim_slot_2": MISSION_SLOTS[1],
        "claim_slot_3": MISSION_SLOTS[2],
        "claim_slot_4": MISSION_SLOTS[3],
        "claim_slot_5": MISSION_SLOTS[4],
        "claim_slot_6": MISSION_SLOTS[5],
        "close": ColorPoint(632, 88, (211, 27, 40), "mission page X"),
    },
)

SETTING_PAGE = ScreenStatus(
    name="setting_page",
    determines=(
        ColorPoint(538, 834, (245, 196, 47), "setting_marker"),
    ),
    clicks={
        "close": ColorPoint(684, 258, (204, 22, 47), "setting page X"),
        "choose_map_entrance": ColorPoint(154, 624, (255, 255, 214), "choose map entrance"),
    },
)

GOLD_TRADER = ScreenStatus(
    name="gold_trader",
    determines=(
        ColorPoint(600, 860, (72, 179, 113), "green_cape"),
        ColorPoint(613, 702, (7, 180, 238), "accept"),
    ),
    clicks={
        "accept": ColorPoint(613, 702, (7, 180, 238), "accept"),
    },
)

GOLD_TRADER_ACCEPTED = ScreenStatus(
    name="gold_trader_accepted",
    determines=(
        ColorPoint(90, 700, (155, 57, 40), "left_brown"),
        ColorPoint(489, 706, (165, 239, 66), "okay_right"),
    ),
    clicks={
        "okay": ColorPoint(221, 706, (165, 239, 66), "okay"),
    },
)

AD_TRADER = ScreenStatus(
    name="ad_trader",
    determines=(
        ColorPoint(600, 860, (75, 141, 207), "blue_cape"),
        ColorPoint(613, 702, (29, 145, 215), "watch_ad"),
    ),
    clicks={
        "deny": ColorPoint(293, 713, (241, 43, 51), "deny"),
    },
)

SUMMON_PAGE = ScreenStatus(
    name="summon_page",
    determines=(
        ColorPoint(177, 1220, (7, 180, 238), "orb_btn"),
        ColorPoint(414, 1218, (7, 180, 238), "gem_btn"),
    ),
    clicks={
        "orb_gacha": ColorPoint(177, 1220, (7, 180, 238), "orb gacha"),
        "gem_gacha": ColorPoint(414, 1218, (7, 180, 238), "gem gacha"),
        "close": ColorPoint(687, 104, (204, 22, 47), "summon page X"),
    },
)

SUMMONING = ScreenStatus(
    name="summoning",
    determines=(
        ColorPoint(124, 1223, (15, 15, 23), "dark_bottom"),
        ColorPoint(679, 1238, (106, 118, 139), "skip"),
    ),
    clicks={
        "skip": ColorPoint(679, 1238, (106, 118, 139), "skip"),
    },
)

SUMMON_RESULT = ScreenStatus(
    name="summon_result",
    determines=(
        ColorPoint(124, 1223, (15, 15, 23), "dark_bottom"),
        ColorPoint(471, 894, (165, 239, 66), "okay"),
    ),
    clicks={
        "okay": ColorPoint(471, 894, (165, 239, 66), "okay"),
    },
)

CHOOSE_MAP_TOP = ScreenStatus(
    name="choose_map_top",
    determines=(
        ColorPoint(117, 529, (255, 211, 103), "top_marker"),
    ),
)

CHOOSE_MAP_BOTTOM = ScreenStatus(
    name="choose_map_bottom",
    determines=(
        ColorPoint(213, 1091, (163, 237, 64), "bottom_marker"),
    ),
)

TRIAL_RESTART_PAGE = ScreenStatus(
    name="trial_restart_page",
    determines=(
        ColorPoint(590, 957, (150, 224, 51), "free_challenge"),
        ColorPoint(272, 955, (7, 183, 238), "sweep"),
    ),
    clicks={
        "free_challenge": ColorPoint(590, 957, (150, 224, 51), "free challenge"),
    },
)

ALL_STATUSES: tuple[ScreenStatus, ...] = (
    TRIAL_CLEAR,
    BATTLE_CLEAR,
    FAIL,
    BATTLE_PREPARE,
    MISSION_PAGE,
    SETTING_PAGE,
    GOLD_TRADER,
    GOLD_TRADER_ACCEPTED,
    AD_TRADER,
    SUMMON_PAGE,
    SUMMONING,
    SUMMON_RESULT,
    CHOOSE_MAP_TOP,
    CHOOSE_MAP_BOTTOM,
    TRIAL_RESTART_PAGE,
    BATTLE,
)


def detect_status(img) -> ScreenStatus | None:
    """回傳當下畫面命中的 ScreenStatus；全部不符合則回傳 None（unknown）。"""
    return next((s for s in ALL_STATUSES if s.match(img)), None)
