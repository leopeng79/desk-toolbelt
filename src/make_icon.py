# -*- coding: utf-8 -*-
"""生成「Desk Toolbelt」应用图标。

源图是 assets/logo_src.png（工具箱 + 皮带徽标，黑底）。处理流程：
1. 自动找非黑包围盒，裁掉四周黑边；
2. 用圆角矩形蒙版把四角黑底抠成透明（与 macOS / iOS 图标同款圆角比例）；
3. 超采样缩放到 1024，导出多尺寸 icon.ico、icon.png（256）、icon64.png。
"""
import os

from PIL import Image, ImageDraw

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
SRC = os.path.join(OUT_DIR, "logo_src.png")
RADIUS_RATIO = 0.225          # 与 Apple 图标一致的圆角比例


def _crop_nonblack(im):
    """裁掉四周纯黑边：逐行/列判断是否含可见像素。"""
    g = im.convert("L")
    w, h = g.size
    px = g.load()
    thr = 14
    x0, x1 = 0, w - 1
    while x0 < w - 1 and all(px[x0, y] < thr for y in range(0, h, 4)):
        x0 += 1
    while x1 > x0 and all(px[x1, y] < thr for y in range(0, h, 4)):
        x1 -= 1
    y0, y1 = 0, h - 1
    while y0 < h - 1 and all(px[x, y0] < thr for x in range(0, w, 4)):
        y0 += 1
    while y1 > y0 and all(px[x, y1] < thr for x in range(0, w, 4)):
        y1 -= 1
    # 非黑包围盒略向外扩一点，避免把圆角边缘的抗锯齿切掉
    pad = 2
    return im.crop((max(0, x0 - pad), max(0, y0 - pad),
                    min(w, x1 + 1 + pad), min(h, y1 + 1 + pad)))


def _round_mask(size, ratio=RADIUS_RATIO):
    # 4 倍超采样画蒙版，缩小时边缘才平滑
    ss = 4
    big = Image.new("L", (size * ss, size * ss), 0)
    ImageDraw.Draw(big).rounded_rectangle(
        [0, 0, size * ss - 1, size * ss - 1],
        radius=int(size * ss * ratio), fill=255)
    return big.resize((size, size), Image.LANCZOS)


def make_icon(size=1024):
    if not os.path.isfile(SRC):
        raise FileNotFoundError(SRC)
    im = Image.open(SRC).convert("RGB")
    im = _crop_nonblack(im)
    # 裁出来的区域不一定严格正方，居中补成正方形
    w, h = im.size
    side = max(w, h)
    sq = Image.new("RGB", (side, side), (18, 22, 32))
    sq.paste(im, ((side - w) // 2, (side - h) // 2))
    sq = sq.resize((size, size), Image.LANCZOS).convert("RGBA")
    sq.putalpha(_round_mask(size))
    return sq


def build():
    os.makedirs(OUT_DIR, exist_ok=True)
    big = make_icon(1024)
    ico = os.path.join(OUT_DIR, "icon.ico")
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64),
             (128, 128), (256, 256)]
    big.save(ico, format="ICO", sizes=sizes)
    big.resize((256, 256), Image.LANCZOS).save(os.path.join(OUT_DIR, "icon.png"))
    big.resize((64, 64), Image.LANCZOS).save(os.path.join(OUT_DIR, "icon64.png"))
    print("icon ->", ico)
    print("sizes ->", sizes)


if __name__ == "__main__":
    build()
