"""互動式地圖選點 GUI（使用 Python 內建 tkinter + Pillow）。

支援：
- 上滑 / 下滑（使用 settings.MAP_SWIPE_TOP / MAP_SWIPE_BOTTOM）
- 重新擷取畫面
- 直接在畫面上點擊目標地圖，回傳 (x, y) 座標（換算回 720x1280）
"""
import tkinter as tk
from PIL import ImageTk

from .console import log
from .settings import (
    HEIGHT,
    MAP_SWIPE_BOTTOM,
    MAP_SWIPE_DURATION_MS,
    MAP_SWIPE_TOP,
    WIDTH,
)


def pick_map_xy(phone, scale=0.65) -> tuple[int, int]:
    """開啟 tkinter 視窗供使用者滑動並點擊地圖位置，回傳 (x, y)。"""
    disp_w, disp_h = int(WIDTH * scale), int(HEIGHT * scale)
    result: dict[str, tuple[int, int] | None] = {"xy": None}

    root = tk.Tk()
    root.title("選擇重新進關地圖座標（點擊畫面確定）")
    root.resizable(False, False)

    canvas = tk.Canvas(root, width=disp_w, height=disp_h, cursor="crosshair")
    canvas.pack(padx=6, pady=6)

    state = {"photo": None}

    def refresh():
        img = phone.grab().resize((disp_w, disp_h))
        photo = ImageTk.PhotoImage(img)
        state["photo"] = photo
        canvas.delete("all")
        canvas.create_image(0, 0, anchor="nw", image=photo)

    def swipe_top():
        phone.swipe(*MAP_SWIPE_TOP, duration_ms=MAP_SWIPE_DURATION_MS)
        phone.sleep(0.8)
        refresh()

    def swipe_bottom():
        phone.swipe(*MAP_SWIPE_BOTTOM, duration_ms=MAP_SWIPE_DURATION_MS)
        phone.sleep(0.8)
        refresh()

    def on_click(event):
        x = max(0, min(WIDTH - 1, int(event.x / scale)))
        y = max(0, min(HEIGHT - 1, int(event.y / scale)))
        result["xy"] = (x, y)
        log(f"已選擇地圖座標：({x}, {y})")
        root.destroy()

    btn_frame = tk.Frame(root)
    btn_frame.pack(pady=(0, 8))
    tk.Button(btn_frame, text="上滑 (Top)", width=12, command=swipe_top).pack(side="left", padx=4)
    tk.Button(btn_frame, text="下滑 (Bottom)", width=12, command=swipe_bottom).pack(side="left", padx=4)
    tk.Button(btn_frame, text="重新截圖", width=10, command=refresh).pack(side="left", padx=4)

    canvas.bind("<Button-1>", on_click)
    refresh()
    root.mainloop()

    if result["xy"] is None:
        raise RuntimeError("未選擇地圖座標，已取消啟動")
    return result["xy"]
