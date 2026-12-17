import sys
from adbutils import adb

d = adb.device()
img = d.screenshot().convert("RGB")
img.save("shot.png")
print("size:", img.size)
if len(sys.argv) == 3:
    x, y = int(sys.argv[1]), int(sys.argv[2])
    print("RGB at", (x, y), "=", img.getpixel((x, y)))