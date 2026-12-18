"""全域設定：時間、容許誤差、滑動座標、串流與終端機參數。"""
from pathlib import Path

WIDTH, HEIGHT = 720, 1280          # 模擬器解析度（座標皆以此為準）

# ---------- 辨識 ----------
TOLERANCE = 15                      # 每個色彩通道的容許誤差
CONFIRM_HITS = 2                    # 連續幾次檢查命中才算數（避免轉場誤判）
POLL_INTERVAL = 0.1                 # 兩次檢查之間的秒數

# ---------- 動作節奏與安全上限 ----------
COOLDOWN = 1.0                      # StateBot：動作完成後的冷卻秒數（避免動畫未完連點）
WAIT_TIMEOUT = 15                   # wait_for：等畫面出現的預設上限秒數
LOOP_INTERVAL = 1.0                 # RoutineBot：每輪檢查之間的秒數
UNKNOWN_ALERT_SECONDS = 60          # 連續處於 unknown 狀態超過幾秒發送警報
MAX_STUCK_COUNT = 15                # 連續停在同一個狀態推不動幾次就停機警報

# ---------- 滑動（choose map 頁面） ----------
MAP_SWIPE_BOTTOM = (174, 1146, 558, 522)  # 由下往上滑（看 bottom）
MAP_SWIPE_TOP = (558, 522, 174, 1146)     # 由上往下滑（看 top）
MAP_SWIPE_DURATION_MS = 350

# ---------- 連線與串流 ----------
RETRY_SECONDS = 5                   # 出錯後的重試間隔
FIRST_FRAME_TIMEOUT = 15            # 等第一張串流畫面的上限秒數
STREAM_SECONDS = 170                # screenrecord 單次上限（系統上限 180），到了自動重開
STREAM_BITRATE = 4_000_000

# ---------- 進度條預設值 ----------
PROGRESS_WIDTH = 30                 # 進度條本體的格數
PROGRESS_FILL = "█"                 # 已完成的格子
PROGRESS_EMPTY = "░"                # 未完成的格子
PROGRESS_RAINBOW = True             # 彩虹漸層（True = 自動：只有在終端機才上色）
PROGRESS_HUE = (0, 300)             # 彩虹色相範圍，0=紅 120=綠 240=藍 300=紫紅

# ---------- log ----------
LOG_TIME_FORMAT = "%m-%d %H:%M:%S"  # 時間戳格式（月-日 時:分:秒）
LOG_ERROR_RGB = (150, 150, 150)     # 報錯行的灰色
ERROR_TEXT_MAX = 60                 # 錯誤原因最多保留幾個字

# ---------- 檔案 ----------
BATTLE_DIR = Path("battle_log")     # 截圖預設存放資料夾
