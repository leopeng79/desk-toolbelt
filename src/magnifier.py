# -*- coding: utf-8 -*-
"""放大镜：跟着鼠标走的实体镜片。

不是「框选一块再开窗」那一套了。激活后屏幕上多一把实物放大镜，镜片跟着光标走，
落在镜片里的内容实时放大：
  · 滚轮            2x / 4x / 8x 循环
  · Ctrl + 滚轮     整把镜子（镜片 + 手柄）大小循环
  · 右键 / Esc      收起

两个关键点：
1. 镜片内容靠抓屏 + 重采样。窗口必须用 SetWindowDisplayAffinity(WDA_EXCLUDEFROMCAPTURE)
   从抓屏里排除自己，否则镜片会拍到镜片本身，无限套娃。
2. 鼠标不动时降到 ~5fps，只跟随不重采样，空闲时几乎不占 CPU。
"""
from i18n import tr as _T
import math
import time
import tkinter as tk

from PIL import Image, ImageDraw, ImageFilter, ImageGrab

import winapi
from widgets import UI_FONT, no_taskbar

ZOOMS = [2, 3, 4, 6, 8]          # 旧的框选放大仍用这套档位
LENS_ZOOMS = (2, 4, 8)           # 实体镜：滚轮三档
LENS_SIZES = (180, 240, 300, 380)
MODES = [("smooth", _T("平滑")), ("sharp", _T("锐利")), ("pixel", _T("像素"))]

KEY = (255, 0, 254)              # 透明色键，和项目其它自绘窗口一致
KEY_HEX = "#FF00FE"


def upscale(img, factor, mode="smooth"):
    """放大并做锐化补偿，尽量保持清晰。"""
    w = max(1, int(round(img.width * factor)))
    h = max(1, int(round(img.height * factor)))
    src = img.convert("RGB")
    if mode == "pixel":
        return src.resize((w, h), Image.NEAREST)
    if mode == "sharp":
        out = src.resize((w, h), Image.BICUBIC)
        return out.filter(ImageFilter.UnsharpMask(radius=2.0, percent=180,
                                                  threshold=2))
    out = src.resize((w, h), Image.LANCZOS)
    # 放大后必然偏软，用轻度 USM 把边缘拉回来（阈值挡掉纯色区的噪点）
    return out.filter(ImageFilter.UnsharpMask(radius=1.2, percent=110,
                                              threshold=3))


def grab_lens(mx, my, half):
    """抓鼠标周围 (2*half)×(2*half) 的屏幕；贴边时补底，不越界报错。"""
    half = max(4, int(half))
    side = half * 2
    vx, vy, vw, vh = winapi.virtual_screen()
    x0, y0 = mx - half, my - half
    x1, y1 = x0 + side, y0 + side
    cx0, cy0 = max(vx, x0), max(vy, y0)
    cx1, cy1 = min(vx + vw, x1), min(vy + vh, y1)
    if cx1 <= cx0 or cy1 <= cy0:
        return Image.new("RGB", (side, side), (245, 245, 247))
    img = ImageGrab.grab(bbox=(cx0, cy0, cx1, cy1), all_screens=True)
    if img.size == (side, side):
        return img.convert("RGB")
    canvas = Image.new("RGB", (side, side), (245, 245, 247))
    canvas.paste(img.convert("RGB"), (cx0 - x0, cy0 - y0))
    return canvas


def _lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


class LensMagnifier(tk.Toplevel):
    """实体放大镜。show=False 只做逻辑，不显示窗口（测试用）。"""

    FRAME = 12                    # 镜框厚度
    PAD = 6                       # 窗口内留白

    def __init__(self, master, toast=None, show=True, zoom=4, size=240):
        super().__init__(master)
        self.withdraw()
        self.overrideredirect(True)
        try:
            self.attributes("-topmost", True)
        except Exception:
            pass
        self.configure(bg=KEY_HEX)
        no_taskbar(self)          # 放大镜不该在任务栏占一格

        self.zoom = zoom if zoom in LENS_ZOOMS else 4
        self.size = size if size in LENS_SIZES else 240
        self.toast = toast
        self._alive = True
        self._show = show
        self._photo = None
        self._base = None
        self._mask = None
        self._last = (-1, -1)
        self._last_draw = 0.0
        self._tick_id = None
        self._excluded = False

        self.cv = tk.Canvas(self, bg=KEY_HEX, highlightthickness=0, bd=0,
                            cursor="none")
        self.cv.pack(fill="both", expand=True)
        self._item = self.cv.create_image(0, 0, anchor="nw")
        self._hint = self.cv.create_text(0, 0, text="", fill="#FFFFFF",
                                         font=(UI_FONT, 10, "bold"))
        self._hint2 = self.cv.create_text(0, 0, text="", fill="#000000",
                                          font=(UI_FONT, 10, "bold"))

        self._rebuild()
        self._place_window()
        if show:
            self._show_up()
            self._tick()

    # ---------------- 几何 ----------------
    def metrics(self):
        """返回 (窗口边长, 镜片直径, 镜片中心x, 手柄长度, 手柄粗细)。"""
        d = self.size
        r = d // 2 + self.FRAME
        hl = int(d * 0.52)
        hw = max(14, int(d * 0.11))
        side = max(2 * (r + self.PAD),
                   (r + self.PAD) + int((r + hl) * 0.7071) + hw)
        return side, d, r + self.PAD, hl, hw

    def _place_window(self):
        side, _d, c, _hl, _hw = self.metrics()
        x, y = winapi.cursor_pos()
        self.geometry("%dx%d+%d+%d" % (side, side, x - c, y - c))

    def _show_up(self):
        try:
            self.attributes("-alpha", 0.0)     # 先藏起来，避免洋红闪一帧
        except Exception:
            pass
        self.deiconify()
        self.update_idletasks()
        try:
            self.attributes("-transparentcolor", KEY_HEX)
            self.attributes("-alpha", 0.985)
        except Exception:
            pass
        # 把自己从抓屏里摘出去，否则镜片会拍到镜片自己
        self._excluded = winapi.exclude_from_capture(
            winapi.top_hwnd(self.winfo_id()))
        try:
            self.focus_force()
        except Exception:
            pass
        self.cv.bind("<MouseWheel>", self._wheel)
        self.cv.bind("<Button-3>", lambda e: self.close())
        self.bind("<Escape>", lambda e: self.close())
        self.bind("<Button-3>", lambda e: self.close())

    # ---------------- 静态外观 ----------------
    def _rebuild(self):
        """重画镜框 + 手柄 + 遮罩（尺寸或倍数变了才需要）。"""
        side, d, c, hl, hw = self.metrics()
        r = d // 2 + self.FRAME
        ss = 3
        big = Image.new("RGBA", (side * ss, side * ss), (0, 0, 0, 0))
        dr = ImageDraw.Draw(big)

        def s(v):
            return int(round(v * ss))

        # 手柄（45° 伸出）
        ang = math.radians(45)
        x1 = c + r * math.cos(ang)
        y1 = c + r * math.sin(ang)
        x2 = x1 + hl * math.cos(ang)
        y2 = y1 + hl * math.sin(ang)
        dr.line([(s(x1), s(y1)), (s(x2), s(y2))],
                fill=(58, 58, 62, 255), width=s(hw))
        dr.ellipse([s(x2 - hw / 2), s(y2 - hw / 2),
                    s(x2 + hw / 2), s(y2 + hw / 2)], fill=(58, 58, 62, 255))
        # 手柄高光
        dr.line([(s(x1), s(y1)), (s(x2), s(y2))],
                fill=(96, 96, 102, 255), width=max(2, s(hw * 0.32)))

        # 镜框：外沿深 → 中段提亮 → 内沿稍暗，做出金属圆管的立体感
        n = max(1, self.FRAME - 1)
        for i in range(self.FRAME):
            t = i / float(n)
            if t < 0.18:
                col = _lerp((62, 62, 68), (152, 152, 160), t / 0.18)
            elif t > 0.82:
                col = _lerp((234, 234, 240), (166, 166, 174),
                            (t - 0.82) / 0.18)
            else:
                col = _lerp((152, 152, 160), (234, 234, 240),
                            (t - 0.18) / 0.64)
            rr = r - i
            dr.ellipse([s(c - rr), s(c - rr), s(c + rr), s(c + rr)],
                       outline=col + (255,), width=ss + 1)
        # 左上高光弧
        dr.arc([s(c - r + 2), s(c - r + 2), s(c + r - 2), s(c + r - 2)],
               200, 290, fill=(255, 255, 255, 210), width=max(2, s(2.5)))
        # 镜片位置挖空
        dr.ellipse([s(c - d / 2), s(c - d / 2), s(c + d / 2), s(c + d / 2)],
                   fill=(0, 0, 0, 0))

        small = big.resize((side, side), Image.LANCZOS)
        # 阈值取高一点：抗锯齿留下的半透明边会被 LANCZOS 混进色键的洋红，
        # 这些像素如果保留就会在镜框外缘显出一圈粉边。
        alpha = small.split()[3].point(lambda v: 255 if v >= 200 else 0)
        base = Image.new("RGB", (side, side), KEY)
        base.paste(small.convert("RGB"), (0, 0), alpha)
        self._base = base

        # 镜片圆形遮罩，尺寸必须和放大图一致，否则 paste 会拒绝
        m = Image.new("L", (d, d), 0)
        ImageDraw.Draw(m).ellipse([0, 0, d - 1, d - 1], fill=255)
        self._mask = m
        self.cv.configure(width=side, height=side)
        self.cv.coords(self._item, 0, 0)
        # 倍数提示（白字 + 黑描边）
        ty = c + d // 2 - 18
        for it, dx, dy in ((self._hint2, 1, 1), (self._hint, 0, 0)):
            self.cv.coords(it, c + dx, ty + dy)
        self._update_hint()

    def _update_hint(self):
        txt = "%dx" % self.zoom
        self.cv.itemconfigure(self._hint, text=txt)
        self.cv.itemconfigure(self._hint2, text=txt)

    # ---------------- 每帧 ----------------
    def _tick(self):
        self._tick_id = None
        if not self._alive:
            return
        try:
            if not self.winfo_exists():
                return
            x, y = winapi.cursor_pos()
            moved = (x, y) != self._last
            now = time.time()
            if moved or now - self._last_draw > 0.32:
                self._draw(x, y)
                self._last_draw = now
            self._last = (x, y)
            self._tick_id = self.after(16 if moved else 190, self._tick)
        except Exception:
            self.close()

    def _draw(self, mx, my):
        side, d, c, _hl, _hw = self.metrics()
        # 先跟着走（位置和内容同一帧更新，不会错位）
        self.geometry("%dx%d+%d+%d" % (side, side, mx - c, my - c))
        half = max(4, int(round(d / float(self.zoom * 2))))
        src = grab_lens(mx, my, half)
        lens = src.resize((d, d), Image.LANCZOS)
        lens = lens.filter(ImageFilter.UnsharpMask(radius=1.0, percent=90,
                                                   threshold=4))
        frame = self._base.copy()
        frame.paste(lens, (c - d // 2, c - d // 2), self._mask)
        self._photo = _photo(frame)
        self.cv.itemconfigure(self._item, image=self._photo)

    # ---------------- 交互 ----------------
    def _wheel(self, e):
        ctrl = bool(e.state & 0x0004)
        step = 1 if e.delta > 0 else -1
        if ctrl:
            i = LENS_SIZES.index(self.size) if self.size in LENS_SIZES else 1
            self.size = LENS_SIZES[(i + step) % len(LENS_SIZES)]
            self._rebuild()
            self._place_window()
            if self._show:
                self._draw(*winapi.cursor_pos())
            self._toast(_T("放大镜 %d px") % self.size)
        else:
            i = LENS_ZOOMS.index(self.zoom) if self.zoom in LENS_ZOOMS else 1
            self.zoom = LENS_ZOOMS[(i + step) % len(LENS_ZOOMS)]
            self._update_hint()
            if self._show:
                self._draw(*winapi.cursor_pos())
            self._toast("%dx" % self.zoom)
        return "break"

    def _toast(self, msg):
        if self.toast:
            try:
                self.toast.show(msg)
            except Exception:
                pass

    @property
    def alive(self):
        return self._alive

    def close(self):
        if not self._alive:
            return
        self._alive = False
        if self._tick_id:
            try:
                self.after_cancel(self._tick_id)
            except Exception:
                pass
            self._tick_id = None
        try:
            self.destroy()
        except Exception:
            pass


_photo_cache = {}


def _photo(img):
    """转 PhotoImage；旧引用留一份，避免被 GC 回收后画布变空白。"""
    from screenshot import pil_to_photo
    p = pil_to_photo(img)
    _photo_cache["last"] = p
    return p
