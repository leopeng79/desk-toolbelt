# -*- coding: utf-8 -*-
"""
图形引擎（标注编辑器与白板共用）

- 几何：五角星 / 三角形 / 对勾 / 叉号 的顶点计算
- 渲染：把一份「图形模型」画到 PIL 图上（导出用，原图分辨率）
- 字体缓存：中文优先微软雅黑

模型统一是 dict：
    {"kind": ..., "color": "#RRGGBB", "width": int, ...}
    pts / box / text / size / img / zoom 按 kind 取用
"""
import math
import os

from PIL import Image, ImageDraw, ImageFont

STAR_INNER = 0.382          # 五角星内接半径比（标准五角星）


def hex2rgb(h):
    h = (h or "#FF3B30").lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _norm(box):
    l, t, r, b = box
    if r < l:
        l, r = r, l
    if b < t:
        t, b = b, t
    return l, t, r, b


def star_points(box):
    """五角星 10 个顶点（外 5 + 内 5 交替）。"""
    l, t, r, b = _norm(box)
    cx, cy = (l + r) / 2.0, (t + b) / 2.0
    rx, ry = (r - l) / 2.0, (b - t) / 2.0
    out = []
    for i in range(10):
        ang = -math.pi / 2 + i * math.pi / 5
        k = 1.0 if i % 2 == 0 else STAR_INNER
        out.append((cx + rx * k * math.cos(ang),
                    cy + ry * k * math.sin(ang)))
    return out


def tri_points(box):
    """等腰三角形：顶点在上边中点。"""
    l, t, r, b = _norm(box)
    return [((l + r) / 2.0, t), (r, b), (l, b)]


def check_points(box):
    """对勾：左短右下长。"""
    l, t, r, b = _norm(box)
    w, h = r - l, b - t
    return [(l, t + h * 0.55), (l + w * 0.36, b), (r, t + h * 0.12)]


def cross_points(box):
    """叉号：两条对角折线。"""
    l, t, r, b = _norm(box)
    return ([(l, t), (r, b)], [(r, t), (l, b)])


def arrow_head(d, p1, p2, color, width):
    """在 p2 端画箭头三角。"""
    x1, y1 = p1
    x2, y2 = p2
    ang = math.atan2(y2 - y1, x2 - x1)
    size = max(10.0, width * 4.2)
    for sign in (1, -1):
        a = ang + sign * 0.42
        d.line([x2, y2, x2 - size * math.cos(a), y2 - size * math.sin(a)],
               fill=color, width=max(1, int(width)))


_FONT_CACHE = {}
_FONT_FILES = ("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/msyhbd.ttc",
               "C:/Windows/Fonts/simhei.ttf", "C:/Windows/Fonts/arial.ttf")


def pil_font(size):
    key = max(8, int(size))
    f = _FONT_CACHE.get(key)
    if f is None:
        f = None
        for p in _FONT_FILES:
            if os.path.isfile(p):
                try:
                    f = ImageFont.truetype(p, key)
                    break
                except Exception:
                    continue
        if f is None:
            f = ImageFont.load_default()
        _FONT_CACHE[key] = f
    return f


def pixelate(region, block=10):
    """马赛克：缩小再放大。"""
    w, h = region.size
    if w < 2 or h < 2:
        return region
    small = region.resize((max(1, w // block), max(1, h // block)),
                          Image.BILINEAR)
    return small.resize((w, h), Image.NEAREST)


# 半透明叠加的图形（画在独立 overlay 上，最后 alpha_composite）
OVERLAY_KINDS = ("highlight",)


def draw_pil(out, sh, base, overlay=None):
    """把一条模型画到 out（RGBA）上。返回 (out, overlay)，mosaic 会重绑 Draw。"""
    k = sh["kind"]
    col = hex2rgb(sh.get("color", "#FF3B30"))
    wd = max(1, int(sh.get("width", 4)))
    d = ImageDraw.Draw(out)
    od = ImageDraw.Draw(overlay) if overlay is not None else None

    if k in ("rect", "ellipse", "star", "triangle"):
        box = _norm(sh["box"] if "box" in sh
                    else [sh["pts"][0][0], sh["pts"][0][1],
                          sh["pts"][1][0], sh["pts"][1][1]])
        if k == "rect":
            d.rectangle(box, outline=col + (255,), width=wd)
        elif k == "ellipse":
            d.ellipse(box, outline=col + (255,), width=wd)
        elif k == "star":
            d.line(star_points(box) + [star_points(box)[0]],
                   fill=col + (255,), width=wd, joint="curve")
        else:
            d.line(tri_points(box) + [tri_points(box)[0]],
                   fill=col + (255,), width=wd, joint="curve")

    elif k in ("line", "arrow"):
        (x1, y1), (x2, y2) = sh["pts"]
        d.line([x1, y1, x2, y2], fill=col + (255,), width=wd)
        if k == "arrow":
            arrow_head(d, (x1, y1), (x2, y2), col + (255,), wd)

    elif k == "check":
        pts = check_points(sh.get("box") or
                           [sh["pts"][0][0], sh["pts"][0][1],
                            sh["pts"][1][0], sh["pts"][1][1]])
        d.line(pts, fill=col + (255,), width=max(3, wd + 2), joint="curve")

    elif k == "cross":
        box = _norm(sh.get("box") or
                    [sh["pts"][0][0], sh["pts"][0][1],
                     sh["pts"][1][0], sh["pts"][1][1]])
        for seg in cross_points(box):
            d.line(seg, fill=col + (255,), width=max(3, wd + 2))

    elif k == "pen":
        pts = [tuple(p) for p in sh["pts"]]
        if len(pts) >= 2:
            d.line(pts, fill=col + (255,), width=wd, joint="curve")

    elif k == "highlight":
        (x1, y1), (x2, y2) = sh["pts"]
        if od is not None:
            od.line([x1, y1, x2, y2], fill=col + (110,),
                    width=max(10, wd * 5))

    elif k == "mosaic":
        l, t, r, b = _norm(sh["box"])
        if r - l > 2 and b - t > 2:
            out.paste(pixelate(out.crop((l, t, r, b))), (l, t))

    elif k == "erase":
        # 白板橡皮：沿路径把底图贴回去，露出原始桌面
        mask = Image.new("L", out.size, 0)
        md = ImageDraw.Draw(mask)
        pts = [tuple(p) for p in sh["pts"]]
        if len(pts) == 1:
            x, y = pts[0]
            md.ellipse([x - wd, y - wd, x + wd, y + wd], fill=255)
        else:
            md.line(pts, fill=255, width=max(4, wd * 2), joint="curve")
        out.paste(base, (0, 0), mask)

    elif k == "text":
        x, y = sh["pts"][0]
        d.text((x, y), sh["text"], fill=col + (255,),
               font=pil_font(sh.get("size", 20)))

    elif k == "image":
        x, y = sh["pts"][0]
        z = sh.get("zoom", 1.0)
        im = sh["img"].convert("RGBA")
        if abs(z - 1.0) > 0.002:
            im = im.resize((max(1, int(im.width * z)),
                            max(1, int(im.height * z))), Image.LANCZOS)
        out.paste(im, (int(x), int(y)), im)

    return out, overlay


def render(shapes, base):
    """把整份模型画到 base 上，返回 RGB 图。"""
    out = base.copy().convert("RGBA")
    overlay = Image.new("RGBA", out.size, (0, 0, 0, 0))
    for sh in shapes:
        out, overlay = draw_pil(out, sh, base, overlay)
    if overlay is not None:
        out = Image.alpha_composite(out, overlay)
    return out.convert("RGB")
