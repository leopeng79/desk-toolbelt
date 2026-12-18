# -*- coding: utf-8 -*-
"""皮带风格工具栏（ToolBelt）——随界面风格切换款式与颜色。

设计参考「皮带 + 工具卡片」：
- 左侧金属扣环，一条带缝线的皮带横贯，尾部三个皮带孔；
- 6 个工具卡片通过小挂环挂在皮带下缘，卡片里是线性图标；
- 全部用 PIL 超采样预渲染成图片贴到 Canvas：静态零重绘开销；
- 鼠标滑到 / 点按卡片：「拿起」——卡片快速上提 4px、放大 10%、轻微侧倾，
  阴影同时变淡（ease-out，约 145ms），停在悬停高亮态并显示工具名称气泡；
- 鼠标离开：先按重力加速落回原位，落定后绕挂环左右摇晃两下并衰减到静止
  （约 430ms），结束回静态图；
- 选中：卡片蓝色描边 + 底部柔光，图标变系统蓝。

三套款式（与 widgets.THEMES 的 belt 字段对应）：
- white：白色皮带（浅色 Apple 风）
- brown：棕色皮带（经典皮革款）
- dark ：炭黑皮带（深色界面）
"""
import math
import tkinter as tk
import tkinter.font as tkfont

from PIL import Image, ImageDraw, ImageTk

from widgets import C, UI_FONT, _rounded_bg, no_taskbar

SS = 3                       # 超采样倍数
H = 82                       # 控件高度
CARD = 44                    # 卡片边长
STRAP_Y0, STRAP_Y1 = 5, 33   # 皮带上下边
CARD_Y = 35                  # 卡片顶边
FIRST_CX = 76                # 第一个卡片中心 x
STEP = 74                    # 卡片间距
TAIL = 44                    # 皮带尾部（孔位区）
PIVOT_Y = 30                 # 摆动挂点（挂环处）
CARD_IMG_W, CARD_IMG_H = CARD + 8, CARD + 10   # 卡片图（含阴影/柔光）
CARD_OFF_Y = 3               # 卡片中心相对图像中心的偏移

TICK = 16                    # 动画帧间隔（ms）
LIFT_T = 9                   # 拿起帧数（≈145ms）
DROP_T = 7                   # 落下帧数（≈112ms，重力加速）
LIFT_DY = -4.0               # 拿起上提位移（px）
LIFT_SCALE = 0.10            # 拿起放大比例
LIFT_TILT = -2.5             # 拿起侧倾角（度）
LIFT_SHADOW = 0.28           # 拿起后阴影剩余透明度
# 落下后左右摇晃两下的衰减摆角（度，正=向右摆）：两下往返后归零
SWAY = [8.0, 7.0, 4.0, -0.8, -5.2, -6.6, -5.0, -1.6, 2.4, 4.2,
        3.2, 1.0, -1.0, -1.9, -1.3, -0.2, 0.7, 0.2, 0.0]

_METAL = {
    "buckle_out": (138, 143, 156), "buckle_mid": (216, 219, 227),
    "buckle_in": (244, 245, 248), "buckle_line": (170, 175, 188),
    "pin": (166, 171, 184), "pin_hi": (238, 240, 245),
}

BELT_STYLES = {
    "white": dict(_METAL, **{
        "strap_top": (255, 255, 255), "strap_mid": (251, 251, 253),
        "strap_bot": (237, 238, 244),
        "strap_line": (215, 218, 228), "strap_hi": (255, 255, 255),
        "stitch_top": (211, 214, 223), "stitch_bot": (206, 209, 219),
        "hole": (176, 182, 196), "hole_in": (222, 226, 234),
        "ring": (164, 170, 184), "ring_hi": (240, 242, 247),
        "shadow_col": (110, 120, 150), "shadow_mix": 0.11, "shadow_mix2": 0.05,
        "card_top": (255, 255, 255), "card_bot": (238, 240, 245),
        "card_line": (221, 224, 232), "card_line_hover": (192, 197, 210),
        "card_shadow": (217, 220, 229), "card_shadow2": (232, 234, 241),
        "card_hole": (243, 244, 248),
        "icon": (84, 88, 98), "icon_hover": (29, 29, 31),
        "glow1": (196, 218, 255), "glow2": (138, 182, 255),
        "sel": (0, 122, 255),
    }),
    "brown": dict(_METAL, **{
        "strap_top": (205, 130, 80), "strap_mid": (171, 96, 50),
        "strap_bot": (130, 66, 30),
        "strap_line": (110, 54, 24), "strap_hi": (236, 190, 148),
        "stitch_top": (244, 214, 176), "stitch_bot": (228, 192, 150),
        "hole": (86, 42, 18), "hole_in": (112, 58, 30),
        "ring": (150, 112, 82), "ring_hi": (240, 212, 178),
        "shadow_col": (90, 60, 40), "shadow_mix": 0.18, "shadow_mix2": 0.08,
        "card_top": (255, 255, 255), "card_bot": (241, 238, 235),
        "card_line": (226, 219, 212), "card_line_hover": (198, 188, 178),
        "card_shadow": (210, 198, 188), "card_shadow2": (228, 220, 212),
        "card_hole": (246, 244, 241),
        "icon": (78, 72, 66), "icon_hover": (29, 29, 31),
        "glow1": (196, 218, 255), "glow2": (138, 182, 255),
        "sel": (0, 122, 255),
    }),
    "dark": dict(_METAL, **{
        "buckle_out": (46, 46, 52), "buckle_mid": (118, 120, 130),
        "buckle_in": (186, 188, 198), "buckle_line": (150, 152, 164),
        "pin": (110, 112, 122), "pin_hi": (196, 198, 208),
        "strap_top": (78, 78, 84), "strap_mid": (60, 60, 66),
        "strap_bot": (43, 43, 48),
        "strap_line": (96, 96, 104), "strap_hi": (128, 128, 138),
        "stitch_top": (116, 116, 126), "stitch_bot": (104, 104, 114),
        "hole": (24, 24, 28), "hole_in": (52, 52, 58),
        "ring": (104, 104, 114), "ring_hi": (70, 70, 78),
        "shadow_col": (0, 0, 0), "shadow_mix": 0.32, "shadow_mix2": 0.16,
        "card_top": (60, 60, 66), "card_bot": (44, 44, 49),
        "card_line": (88, 88, 96), "card_line_hover": (124, 124, 134),
        "card_shadow": (26, 26, 29), "card_shadow2": (32, 32, 36),
        "card_hole": (52, 52, 57),
        "icon": (200, 200, 208), "icon_hover": (255, 255, 255),
        "glow1": (30, 62, 108), "glow2": (20, 84, 156),
        "sel": (10, 132, 255),
    }),
}


def get_style(name):
    return BELT_STYLES.get(name or "white") or BELT_STYLES["white"]


def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _mix(c1, c2, t):
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


def _lerp(c1, c2, t):
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


def _S(v):
    return v * SS


# ---------------- 线性图标（24×24 网格，坐标按超采样画布） ----------------

def _stroke(d, pts, col, w):
    p = [(x, y) for x, y in pts]
    d.line(p, fill=col, width=w, joint="curve")
    r = w / 2.0
    for x, y in (p[0], p[-1]):
        d.ellipse([x - r, y - r, x + r, y + r], fill=col)


def _icon_calc(d, cx, cy, col):
    s = SS
    lw = max(1, int(round(1.9 * s)))
    d.rounded_rectangle([cx - 8.5 * s, cy - 10 * s, cx + 8.5 * s, cy + 10 * s],
                        radius=3.6 * s, outline=col, width=lw)
    d.rounded_rectangle([cx - 5.4 * s, cy - 6.8 * s, cx + 5.4 * s, cy - 2.2 * s],
                        radius=1.2 * s, fill=col)
    for px, py in ((-3.4, 1.8), (3.4, 1.8), (-3.4, 6.0), (3.4, 6.0)):
        r = 1.35 * s
        d.ellipse([cx + px * s - r, cy + py * s - r,
                   cx + px * s + r, cy + py * s + r], fill=col)


def _icon_unit(d, cx, cy, col):
    s = SS
    w = max(1, int(round(2.1 * s)))
    _stroke(d, [(cx - 8.2 * s, cy - 3.4 * s), (cx + 7.6 * s, cy - 3.4 * s)], col, w)
    _stroke(d, [(cx + 3.4 * s, cy - 7.2 * s), (cx + 8.0 * s, cy - 3.4 * s),
                (cx + 3.4 * s, cy + 0.4 * s)], col, w)
    _stroke(d, [(cx + 8.2 * s, cy + 3.6 * s), (cx - 7.6 * s, cy + 3.6 * s)], col, w)
    _stroke(d, [(cx - 3.4 * s, cy - 0.2 * s), (cx - 8.0 * s, cy + 3.6 * s),
                (cx - 3.4 * s, cy + 7.4 * s)], col, w)


def _icon_clip(d, cx, cy, col):
    s = SS
    lw = max(1, int(round(1.9 * s)))
    d.rounded_rectangle([cx - 7.6 * s, cy - 8.2 * s, cx + 7.6 * s, cy + 10.4 * s],
                        radius=2.6 * s, outline=col, width=lw)
    d.rounded_rectangle([cx - 3.9 * s, cy - 10.8 * s, cx + 3.9 * s, cy - 6.2 * s],
                        radius=1.8 * s, fill=col)
    w2 = max(1, int(round(1.7 * s)))
    for y, xr in ((-1.2, 4.2), (2.4, 4.2), (6.0, 1.2)):
        _stroke(d, [(cx - 4.2 * s, cy + y * s), (cx + xr * s, cy + y * s)], col, w2)


def _icon_shot(d, cx, cy, col):
    s = SS
    w = max(1, int(round(1.9 * s)))
    L = 4.4
    for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        px, py = cx + sx * 8.4 * s, cy + sy * 8.4 * s
        _stroke(d, [(px - sx * L * s, py), (px, py), (px, py - sy * L * s)], col, w)
    _stroke(d, [(cx - 4.8 * s, cy + 4.6 * s), (cx - 1.2 * s, cy + 0.4 * s),
                (cx + 1.0 * s, cy + 2.8 * s), (cx + 2.8 * s, cy + 0.8 * s),
                (cx + 5.0 * s, cy + 4.6 * s)], col, w)
    r = 1.25 * s
    d.ellipse([cx + 2.2 * s - r, cy - 4.4 * s - r,
               cx + 2.2 * s + r, cy - 4.4 * s + r], fill=col)


def _icon_board(d, cx, cy, col, hole=(243, 244, 248, 255)):
    """调色板剪影：大圆挖出右下缺口 + 三个颜料孔。"""
    s = SS
    R = 8.6 * s
    d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=col)
    hx, hy, hr = cx + 8.6 * s, cy + 7.6 * s, 5.0 * s
    d.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=hole)
    for px, py in ((-3.8, -2.8), (2.2, -4.0), (4.2, 0.8)):
        r = 1.7 * s
        d.ellipse([cx + px * s - r, cy + py * s - r,
                   cx + px * s + r, cy + py * s + r], fill=hole)


def _icon_zoom(d, cx, cy, col):
    s = SS
    r = 6.6 * s
    ox, oy = cx - 1.6 * s, cy - 1.6 * s
    d.ellipse([ox - r, oy - r, ox + r, oy + r], outline=col,
              width=max(1, int(round(2.1 * s))))
    _stroke(d, [(cx + 3.2 * s, cy + 3.2 * s), (cx + 8.6 * s, cy + 8.6 * s)],
            col, max(1, int(round(2.8 * s))))


_ICON_FNS = [_icon_calc, _icon_unit, _icon_clip, _icon_shot, _icon_board,
             _icon_zoom]


def _icon_for(key):
    order = {"calc": 0, "unit": 1, "clips": 2, "shot": 3, "board": 4, "zoom": 5}
    return _ICON_FNS[order.get(key, 0)]


# ---------------- 卡片渲染 ----------------

def _render_card(icon_fn, selected=False, hover=False, style=None, shadow=True,
                 res=1):
    """画一张卡片（RGBA，1x 尺寸 52×54，卡片本体 44×44 居中偏上）。

    shadow=False 时不画底部投影（动画时投影单独作为一层，可淡出）；
    res=2 返回 2 倍尺寸底图，供动画旋转/缩放后再降采样，边缘更清晰。
    """
    st = style or BELT_STYLES["white"]
    W, Hh = CARD_IMG_W, CARD_IMG_H
    im = Image.new("RGBA", (W * SS, Hh * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = 4, 2, 4 + CARD, 2 + CARD
    r = 13
    S = _S
    # 底部阴影
    if shadow:
        d.rounded_rectangle([S(x0), S(y0 + 3), S(x1), S(y1 + 3)], radius=S(r),
                            fill=st["card_shadow"] + (255,))
        d.rounded_rectangle([S(x0 + 1), S(y0 + 2), S(x1 - 1), S(y1 + 2)], radius=S(r - 1),
                            fill=st["card_shadow2"] + (255,))
    if selected:
        # 选中：底部柔光
        d.rounded_rectangle([S(x0 + 2), S(y1 + 1), S(x1 - 2), S(y1 + 5)], radius=S(3),
                            fill=st["glow1"] + (255,))
        d.rounded_rectangle([S(x0 + 8), S(y1 + 2), S(x1 - 8), S(y1 + 4)], radius=S(2),
                            fill=st["glow2"] + (255,))
    # 卡面：柔和渐变
    cw = int(S(CARD))
    grad = Image.new("RGBA", (cw, cw))
    gd = ImageDraw.Draw(grad)
    ctop, cbot = st["card_top"], st["card_bot"]
    for y in range(cw):
        t = y / max(1, cw - 1)
        gd.line([(0, y), (cw, y)], fill=_lerp(ctop, cbot, t) + (255,))
    mask = Image.new("L", (cw, cw), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, cw - 1, cw - 1], radius=S(r), fill=255)
    im.paste(grad, (int(S(x0)), int(S(y0))), mask)
    # 描边
    if selected:
        d.rounded_rectangle([S(x0), S(y0), S(x1), S(y1)], radius=S(r),
                            outline=st["sel"] + (255,), width=int(S(1.6)))
    elif hover:
        d.rounded_rectangle([S(x0), S(y0), S(x1), S(y1)], radius=S(r),
                            outline=st["card_line_hover"] + (255,), width=S(1))
    else:
        d.rounded_rectangle([S(x0), S(y0), S(x1), S(y1)], radius=S(r),
                            outline=st["card_line"] + (255,), width=S(1))
    # 图标
    if selected:
        col = st["sel"] + (255,)
    elif hover:
        col = st["icon_hover"] + (255,)
    else:
        col = st["icon"] + (255,)
    if icon_fn is _icon_board:
        icon_fn(d, S(W / 2), S(y0 + CARD / 2), col, hole=st["card_hole"] + (255,))
    else:
        icon_fn(d, S(W / 2), S(y0 + CARD / 2), col)
    return im.resize((W * res, Hh * res), Image.LANCZOS)


def _render_shadow(style=None, alpha=1.0, res=1):
    """单独的底部投影层（RGBA），alpha 0..1 控制浓淡；几何与 _render_card 一致。"""
    st = style or BELT_STYLES["white"]
    W, Hh = CARD_IMG_W, CARD_IMG_H
    im = Image.new("RGBA", (W * SS, Hh * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = 4, 2, 4 + CARD, 2 + CARD
    r = 13
    S = _S
    a = max(0, min(255, int(round(255 * max(0.0, min(1.0, alpha))))))
    d.rounded_rectangle([S(x0), S(y0 + 3), S(x1), S(y1 + 3)], radius=S(r),
                        fill=st["card_shadow"] + (a,))
    d.rounded_rectangle([S(x0 + 1), S(y0 + 2), S(x1 - 1), S(y1 + 2)], radius=S(r - 1),
                        fill=st["card_shadow2"] + (a,))
    return im.resize((W * res, Hh * res), Image.LANCZOS)


# ---------------- 皮带底图 ----------------

def _dash(d, x0, x1, y, col, dash=4.5, gap=3.5, w=1.0):
    x = x0
    while x < x1:
        xe = min(x + dash, x1)
        d.line([(x * SS, y * SS), (xe * SS, y * SS)], fill=col,
               width=max(1, int(round(w * SS))))
        x += dash + gap


def _render_base(w, bg, n=6, style=None):
    """静态底图：扣环 + 皮带 + 挂环 + 尾部孔（颜色/质感按款式）。

    几何约束：扣环、扣针、皮带三者共用同一条水平中线 cy；皮带左端一直伸到
    扣环左框后面，这样扣环镂空孔里看到的是铺满的皮带，不会左空右有。
    """
    st = style or BELT_STYLES["white"]
    W, Hh = w * SS, H * SS
    bgc = _rgb(bg) if isinstance(bg, str) else tuple(bg)
    im = Image.new("RGBA", (W, Hh), bgc + (255,))
    d = ImageDraw.Draw(im)
    S = _S
    x1 = w - 8
    y0, y1 = STRAP_Y0, STRAP_Y1
    cy = (y0 + y1) / 2.0              # 皮带中线（19）

    # --- 扣环几何：40×36，垂直居中于皮带中线 ---
    bx0, bx1 = 3, 43
    by0, by1 = cy - 18, cy + 18       # 1 .. 37
    hx0, hy0, hx1, hy1 = bx0 + 9, by0 + 8, bx1 - 9, by1 - 8   # 镂空孔 12..34 / 9..29
    x0 = 4                            # 皮带左端：圆头藏在扣环左框（3..12）后面

    # --- 皮带阴影（落在底上，很淡） ---
    d.rounded_rectangle([S(x0), S(y0 + 3), S(x1), S(y1 + 3)], radius=S((y1 - y0) / 2),
                        fill=_mix(bgc, st["shadow_col"], st["shadow_mix"]) + (255,))
    d.rounded_rectangle([S(x0 + 4), S(y0 + 2), S(x1 - 4), S(y1 + 2)], radius=S((y1 - y0) / 2),
                        fill=_mix(bgc, st["shadow_col"], st["shadow_mix2"]) + (255,))

    # --- 皮带本体：上→下渐变，圆头 ---
    sw, sh = int(S(x1 - x0)), int(S(y1 - y0))
    grad = Image.new("RGBA", (sw, sh))
    gd = ImageDraw.Draw(grad)
    top, mid, bot = st["strap_top"], st["strap_mid"], st["strap_bot"]
    for y in range(sh):
        t = y / max(1, sh - 1)
        c = _lerp(top, mid, t / 0.45) if t < 0.45 else _lerp(mid, bot, (t - 0.45) / 0.55)
        gd.line([(0, y), (sw, y)], fill=c + (255,))
    mask = Image.new("L", (sw, sh), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, sw - 1, sh - 1], radius=sh // 2, fill=255)
    im.paste(grad, (int(S(x0)), int(S(y0))), mask)
    # 皮带描边 + 顶部高光（扣环遮住的部分不用画，从扣环右边开始）
    d.rounded_rectangle([S(x0), S(y0), S(x1), S(y1)], radius=S((y1 - y0) / 2),
                        outline=st["strap_line"] + (255,), width=S(1))
    d.line([(S(bx1 + 2), S(y0 + 1.6)), (S(x1 - 18), S(y0 + 1.6))],
           fill=st["strap_hi"] + (255,), width=max(1, int(S(0.9))))
    # 上下缝线（从扣环右侧起针）
    _dash(d, bx1 + 3, x1 - TAIL + 6, y0 + 5.2, st["stitch_top"] + (255,))
    _dash(d, bx1 + 3, x1 - TAIL + 6, y1 - 5.2, st["stitch_bot"] + (255,))
    # 尾部三个孔
    for hx in (x1 - 34, x1 - 21, x1 - 8):
        r = 2.5
        d.ellipse([S(hx - r), S(cy - r), S(hx + r), S(cy + r)], fill=st["hole"] + (255,))
        d.ellipse([S(hx - r + 0.7), S(cy - r + 0.9), S(hx + r - 0.7), S(cy + r - 0.3)],
                  fill=st["hole_in"] + (255,))

    # --- 挂环（在皮带之上、卡片之下） ---
    for i in range(n):
        cx = FIRST_CX + i * STEP
        d.rounded_rectangle([S(cx - 6), S(26), S(cx + 6), S(45)], radius=S(6),
                            outline=st["ring"] + (255,), width=int(S(3.2)))
        d.rounded_rectangle([S(cx - 4.6), S(27.4), S(cx + 4.6), S(43.6)], radius=S(5),
                            outline=st["ring_hi"] + (255,), width=int(S(1.3)))

    # --- 金属扣环（画在皮带之上，与皮带同心；中间镂空可见皮带） ---
    ring = Image.new("RGBA", (W, Hh), (0, 0, 0, 0))
    rd = ImageDraw.Draw(ring)
    rd.rounded_rectangle([S(bx0), S(by0), S(bx1), S(by1)], radius=S(11),
                         fill=st["buckle_out"] + (255,))
    rd.rounded_rectangle([S(bx0 + 1.2), S(by0 + 1.2), S(bx1 - 1.2), S(by1 - 1.2)],
                         radius=S(10), fill=st["buckle_mid"] + (255,))
    rd.rounded_rectangle([S(bx0 + 2.8), S(by0 + 2.8), S(bx1 - 2.8), S(by1 - 2.8)],
                         radius=S(8.8), fill=st["buckle_in"] + (255,))
    hole = Image.new("L", (W, Hh), 0)
    ImageDraw.Draw(hole).rounded_rectangle(
        [S(hx0), S(hy0), S(hx1), S(hy1)], radius=S(5.5), fill=255)
    ring.putalpha(Image.composite(Image.new("L", (W, Hh), 0), ring.split()[3], hole))
    im.alpha_composite(ring)
    # 扣针：从左侧环体横跨到中部，压在皮带上（与皮带中线 cy 对齐）
    py0 = cy - 2.4
    d.rounded_rectangle([S(bx0 + 6), S(py0), S(bx0 + 26), S(py0 + 4.8)], radius=S(2.4),
                        fill=st["pin"] + (255,))
    d.rounded_rectangle([S(bx0 + 7), S(py0 + 0.8), S(bx0 + 25), S(py0 + 3.0)],
                        radius=S(1.1), fill=st["pin_hi"] + (255,))
    # 扣环内缘细描边
    d.rounded_rectangle([S(hx0), S(hy0), S(hx1), S(hy1)], radius=S(5.5),
                        outline=st["buckle_line"] + (255,), width=S(1))
    return im.resize((w, H), Image.LANCZOS)


class ToolBelt(tk.Canvas):
    """皮带工具栏。items = [(key, 显示名称), ...]；style = white / brown / dark。"""

    def __init__(self, master, items, command=None, bg=None, height=H, style=None):
        self._items = list(items)
        self._command = command
        self._bg = bg or C["panel"]
        self._style_name = style or C.get("belt", "white")
        self._st = get_style(self._style_name)
        self._n = len(self._items)
        w = FIRST_CX + max(0, self._n - 1) * STEP + CARD // 2 + 12 + TAIL + 8
        super().__init__(master, width=w, height=height, bg=self._bg,
                         highlightthickness=0, bd=0, cursor="hand2")
        # 注意：不能用 self._w / self._h —— tkinter 用 self._w 存控件路径名
        self._bw = w
        self._bh = height
        self._idx = 0
        self._hover = -1
        self._tick_job = None
        self._anim = {}                   # i -> {phase, k, sel, base, from, ph}
        self._tip = None
        self._tip_img = None
        self._static = {}                 # (i, selected, hover) -> PhotoImage
        self._hi = {}                     # (i, selected, hover) -> PIL 2x 底图
        self._shadow_imgs = {}            # (i, selected, alpha_q) -> PhotoImage
        self._imgs = []                   # 每张卡片的 canvas image item
        self._shadows = []                # 每张卡片的投影层 item（在卡片之下）

        self._base = ImageTk.PhotoImage(
            _render_base(w, self._bg, self._n, self._st), master=self)
        self.create_image(0, 0, anchor="nw", image=self._base)

        for i in range(self._n):
            cx, cy = self._card_center(i)
            sh = self.create_image(cx, cy, anchor="center", state="hidden")
            self._shadows.append(sh)
        for i, (key, _label) in enumerate(self._items):
            cx, cy = self._card_center(i)
            ph = self._photo(i, False, False)
            it = self.create_image(cx, cy, image=ph, anchor="center")
            self._imgs.append(it)

        self.bind("<Motion>", self._on_motion)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._click)

    # ---- 卡片图 ----
    def _photo(self, i, selected, hover):
        key = (i, bool(selected), bool(hover))
        ph = self._static.get(key)
        if ph is None:
            key_name = self._items[i][0]
            im = _render_card(_icon_for(key_name), bool(selected), bool(hover),
                              self._st)
            ph = ImageTk.PhotoImage(im, master=self)
            self._static[key] = ph
        return ph

    def _card_center(self, i):
        return FIRST_CX + i * STEP, CARD_Y + CARD // 2 + CARD_OFF_Y

    def set_index(self, idx, notify=False):
        if not self._items:
            return
        idx = max(0, min(int(idx), self._n - 1))
        if idx == self._idx and not notify:
            return
        old = self._idx
        self._idx = idx
        if old != idx:
            self._rebase(old)
        self._rebase(idx)
        if notify and self._command:
            self._command(self._items[idx][0])

    def index_of(self, key, default=0):
        for i, (k, _t) in enumerate(self._items):
            if k == key:
                return i
        return default

    # ---- 命中 ----
    def _hit(self, x, y):
        if y < CARD_Y - 10 or y > CARD_Y + CARD + 4:
            return -1
        for i in range(self._n):
            cx = FIRST_CX + i * STEP
            if cx - CARD / 2 - 3 <= x <= cx + CARD / 2 + 3:
                return i
        return -1

    def _on_motion(self, e):
        i = self._hit(e.x, e.y)
        if i == self._hover:
            return
        old = self._hover
        self._hover = i
        if old >= 0:
            self._begin_drop(old)
        if i >= 0:
            self._begin_lift(i)
            self._show_tip(i)
        else:
            self._hide_tip()

    def _on_leave(self, _=None):
        old = self._hover
        self._hover = -1
        if old >= 0:
            self._begin_drop(old)
        self._hide_tip()

    def _click(self, e):
        i = self._hit(e.x, e.y)
        if i >= 0 and i != self._idx:
            self.set_index(i, notify=True)

    # ---- 卡片底图 / 投影 ----
    def _hi_card(self, i, selected, hover):
        """2 倍尺寸、无投影的卡片底图（动画帧基于它缩放/旋转后降采样）。"""
        key = (i, bool(selected), bool(hover))
        im = self._hi.get(key)
        if im is None:
            im = _render_card(_icon_for(self._items[i][0]), bool(selected),
                              bool(hover), self._st, shadow=False, res=2)
            self._hi[key] = im
        return im

    def _shadow_photo(self, i, selected, alpha):
        q = max(0.0, min(1.0, round(alpha * 20) / 20.0))
        key = (i, bool(selected), q)
        ph = self._shadow_imgs.get(key)
        if ph is None:
            im = _render_shadow(self._st, q, res=1)
            ph = ImageTk.PhotoImage(im, master=self)
            self._shadow_imgs[key] = ph
        return ph

    def _apply_static(self, i):
        if 0 <= i < self._n:
            ph = self._photo(i, i == self._idx, i == self._hover)
            self.itemconfigure(self._imgs[i], image=ph)
            cx, cy = self._card_center(i)
            self.coords(self._imgs[i], cx, cy)
            if i not in self._anim:
                self.itemconfigure(self._shadows[i], state="hidden")

    def _rebase(self, i):
        """选中态变化后刷新卡片（静态或动画中保持当前姿态）。"""
        if not (0 <= i < self._n):
            return
        st = self._anim.get(i)
        if st is None:
            self._apply_static(i)
            return
        sel = (i == self._idx)
        st["sel"] = sel
        if st["phase"] in ("lift", "hold"):
            st["base"] = self._hi_card(i, sel, True)
        else:
            st["base"] = self._hi_card(i, sel, False)
        self._show_pose(i, *self._cur_pose(st))

    # ---- 拿起 / 放下动画 ----
    def _cancel_anim(self):
        if self._tick_job is not None:
            try:
                self.after_cancel(self._tick_job)
            except Exception:
                pass
            self._tick_job = None

    def _ensure_tick(self):
        if self._tick_job is None:
            try:
                self._tick_job = self.after(TICK, self._tick)
            except Exception:
                self._tick_job = None

    @staticmethod
    def _lift_e(k):
        t = min(1.0, k / float(LIFT_T))
        return 1.0 - (1.0 - t) ** 3          # ease-out：起手快、收尾柔

    @staticmethod
    def _lift_at(e, f):
        """从初始姿态 f=(dy,scale,ang,shadow) 向「拿起」目标姿态过渡。"""
        return (f[0] + (LIFT_DY - f[0]) * e,
                f[1] + (1.0 + LIFT_SCALE - f[1]) * e,
                f[2] + (LIFT_TILT - f[2]) * e,
                f[3] + (LIFT_SHADOW - f[3]) * e)

    def _cur_pose(self, st):
        ph = st["phase"]
        if ph == "lift":
            return self._lift_at(self._lift_e(st["k"]), st["from"])
        if ph == "hold":
            return self._lift_at(1.0, st["from"])
        if ph == "drop":
            f = st["from"]
            t = min(1.0, st["k"] / float(DROP_T))
            e = t * t                        # ease-in：越落越快（重力）
            return (f[0] + (0.0 - f[0]) * e,
                    f[1] + (1.0 - f[1]) * e,
                    f[2] + (SWAY[0] - f[2]) * e,
                    f[3] + (1.0 - f[3]) * e)
        k = max(0, min(st["k"], len(SWAY) - 1))
        return (0.0, 1.0, SWAY[k], 1.0)

    def _begin_lift(self, i):
        sel = (i == self._idx)
        cur = self._anim.get(i)
        if cur is not None and cur["phase"] in ("lift", "hold"):
            if cur["sel"] != sel:
                cur["sel"] = sel
                cur["base"] = self._hi_card(i, sel, True)
                self._show_pose(i, *self._cur_pose(cur))
            return
        if cur is not None:                  # 放下/摇晃途中再次拿起：从当前姿态接续
            f = self._cur_pose(cur)
        else:
            f = (0.0, 1.0, 0.0, 1.0)
        st = {"phase": "lift", "k": 0, "sel": sel, "from": f,
              "base": self._hi_card(i, sel, True), "ph": None}
        self._anim[i] = st
        self._show_pose(i, *self._lift_at(0.0, f))
        self._ensure_tick()

    def _begin_drop(self, i):
        st = self._anim.get(i)
        if st is None:
            self._apply_static(i)
            return
        if st["phase"] in ("drop", "sway"):
            return
        cur = self._cur_pose(st)
        sel = (i == self._idx)
        st["sel"] = sel
        st["base"] = self._hi_card(i, sel, False)
        st["phase"] = "drop"
        st["k"] = 0
        st["from"] = cur
        self._ensure_tick()

    def _step_anim(self, i):
        st = self._anim.get(i)
        if st is None:
            return "done"
        ph = st["phase"]
        if ph == "hold":
            return "hold"
        if ph == "lift":
            st["k"] += 1
            if st["k"] >= LIFT_T:
                st["k"] = LIFT_T
                st["phase"] = "hold"
                self._show_pose(i, *self._lift_at(1.0, st["from"]))
                return "hold"
            self._show_pose(i, *self._cur_pose(st))
            return "active"
        if ph == "drop":
            st["k"] += 1
            self._show_pose(i, *self._cur_pose(st))
            if st["k"] >= DROP_T:
                st["phase"] = "sway"
                st["k"] = 1
            return "active"
        if ph == "sway":
            k = st["k"]
            if k >= len(SWAY):
                self._finish_anim(i)
                return "done"
            self._show_pose(i, 0.0, 1.0, SWAY[k], 1.0)
            st["k"] = k + 1
            return "active"
        return "hold"

    def _tick(self):
        self._tick_job = None
        if not self.winfo_exists():
            return
        active = False
        for i in list(self._anim.keys()):
            if self._step_anim(i) == "active":
                active = True
        if active and self.winfo_exists():
            self._ensure_tick()

    def _show_pose(self, i, dy, scale, ang, sa):
        """把第 i 张卡片画到指定姿态：上移 dy、缩放 scale、绕挂环倾 ang、投影浓淡 sa。"""
        st = self._anim.get(i)
        if st is None:
            return
        im = st["base"]
        if abs(scale - 1.0) > 1e-3:
            nw = max(1, int(round(im.width * scale)))
            nh = max(1, int(round(im.height * scale)))
            im = im.resize((nw, nh), Image.BICUBIC)
        if abs(ang) > 0.05:
            im = im.rotate(-ang, resample=Image.BICUBIC, expand=True)
        im = im.resize((max(1, im.width // 2), max(1, im.height // 2)),
                       Image.LANCZOS)
        try:
            ph = ImageTk.PhotoImage(im, master=self)
        except Exception:
            self._finish_anim(i)
            return
        st["ph"] = ph
        self.itemconfigure(self._imgs[i], image=ph)
        cx, cy = self._card_center(i)
        d = cy - PIVOT_Y
        rad = math.radians(ang)
        nx = cx + d * math.sin(rad)
        ny = PIVOT_Y + d * math.cos(rad) + dy
        self.coords(self._imgs[i], nx, ny)
        self.itemconfigure(self._shadows[i],
                           image=self._shadow_photo(i, st["sel"], sa),
                           state="normal")
        self.coords(self._shadows[i], cx, cy)

    def _finish_anim(self, i):
        st = self._anim.pop(i, None)
        if st is not None:
            st["ph"] = None
        if not self.winfo_exists():
            return
        self.itemconfigure(self._shadows[i], state="hidden")
        self._apply_static(i)

    # ---- 工具名称气泡 ----
    def _show_tip(self, i):
        self._hide_tip()
        text = self._items[i][1]
        try:
            f = tkfont.Font(family=UI_FONT, size=9)
            w = f.measure(text) + 22
            h = 26
            key = "#010203"
            bgimg = _rounded_bg(w, h, 9, fill=C["hud"], border=C["hud"],
                                bg=key, owner=self)
            tip = tk.Toplevel(self)
            tip.withdraw()
            tip.overrideredirect(True)
            tip.attributes("-topmost", True)
            tip.configure(bg=key)
            try:
                tip.attributes("-transparentcolor", key)
            except Exception:
                pass
            lbl = tk.Label(tip, text=text, image=bgimg, compound="center",
                           bg=key, fg=C["hud_fg"], font=(UI_FONT, 9), bd=0)
            lbl.image = bgimg
            lbl.pack()
            cx = FIRST_CX + i * STEP
            x = self.winfo_rootx() + cx - w // 2
            y = self.winfo_rooty() + CARD_Y + CARD + 8
            tip.geometry("+%d+%d" % (x, y))
            tip.deiconify()
            no_taskbar(tip)
            self._tip = tip
            self._tip_img = bgimg
        except Exception:
            self._tip = None

    def _hide_tip(self):
        if self._tip is not None:
            try:
                self._tip.destroy()
            except Exception:
                pass
            self._tip = None
            self._tip_img = None

    def destroy(self):
        self._cancel_anim()
        self._anim.clear()
        self._hi.clear()
        self._shadow_imgs.clear()
        self._hide_tip()
        super().destroy()
