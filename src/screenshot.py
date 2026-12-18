# -*- coding: utf-8 -*-
"""
截图引擎

- 全屏 / 矩形框选 / 窗口吸附 / 滚动拼接长截图
- 框选浮层：把桌面截图铺满全屏，选中区域保持原亮度、其余压暗
- 全部走 Win32 + PIL，不依赖第三方截图库
"""
from i18n import tr as _T
import base64
import ctypes
import ctypes.wintypes as wt
import io
import os
from datetime import datetime

import tkinter as tk
from PIL import Image, ImageChops, ImageGrab, ImageStat

from widgets import C, UI_FONT, no_taskbar

user32 = ctypes.windll.user32
user32.WindowFromPoint.restype = wt.HWND
user32.WindowFromPoint.argtypes = [wt.POINT]
user32.GetAncestor.restype = wt.HWND
user32.GetAncestor.argtypes = [wt.HWND, wt.UINT]
user32.GetWindowRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
user32.GetWindowTextW.argtypes = [wt.HWND, wt.LPWSTR, ctypes.c_int]
user32.GetWindowTextLengthW.argtypes = [wt.HWND]
user32.IsWindowVisible.argtypes = [wt.HWND]
user32.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(wt.RECT)]
user32.ClientToScreen.argtypes = [wt.HWND, ctypes.POINTER(wt.POINT)]

GA_ROOT = 2
SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN = 76, 77
SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN = 78, 79


# ---------------------------------------------------------------- 屏幕

def virtual_screen():
    """整个虚拟桌面（含多显示器）的 (x, y, w, h)。"""
    return (user32.GetSystemMetrics(SM_XVIRTUALSCREEN),
            user32.GetSystemMetrics(SM_YVIRTUALSCREEN),
            user32.GetSystemMetrics(SM_CXVIRTUALSCREEN),
            user32.GetSystemMetrics(SM_CYVIRTUALSCREEN))


def grab_virtual():
    """抓整个虚拟桌面，返回 (PIL.Image, (origin_x, origin_y))。"""
    img = ImageGrab.grab(all_screens=True)
    vx, vy, _, _ = virtual_screen()
    return img, (vx, vy)


class _MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", wt.RECT),
                ("rcWork", wt.RECT), ("dwFlags", wt.DWORD)]


def monitor_at(x=None, y=None):
    """鼠标所在（或指定点所在）那块显示器的 (l, t, w, h)。

    多显示器时工具栏要跟着「用户正在看的那块屏」走，
    否则居中到整个虚拟桌面会正好落在两块屏的接缝上。
    """
    try:
        if x is None or y is None:
            pt = wt.POINT()
            user32.GetCursorPos(ctypes.byref(pt))
            x, y = pt.x, pt.y
        hmon = user32.MonitorFromPoint(wt.POINT(int(x), int(y)), 2)  # NEAREST
        mi = _MONITORINFO()
        mi.cbSize = ctypes.sizeof(_MONITORINFO)
        if user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
            r = mi.rcMonitor
            return (r.left, r.top, r.right - r.left, r.bottom - r.top)
    except Exception:
        pass
    return virtual_screen()


def grab_monitor(x=None, y=None):
    """抓鼠标所在那块显示器，返回 (PIL.Image, (l, t, w, h))。

    白板只铺一块屏：另一块屏上没有板书，不该被存进导出的图里。
    """
    ml, mt, mw, mh = monitor_at(x, y)
    img = grab_region((ml, mt, ml + mw, mt + mh))
    return img, (ml, mt, mw, mh)


def grab_region(bbox):
    """按屏幕坐标抓一块区域，bbox = (l, t, r, b)。

    直接按 bbox 抓，只截需要的那一块；抓整张虚拟桌面再裁会白占一倍内存
    （双屏 3840×1080 抓完只用一半）。个别环境 bbox 不生效时退回裁剪。
    """
    l, t, r, b = [int(v) for v in bbox]
    l, r = min(l, r), max(l, r)
    t, b = min(t, b), max(t, b)
    try:
        img = ImageGrab.grab(bbox=(l, t, r, b), all_screens=True)
        if img.size == (r - l, b - t):
            return img
    except Exception:
        pass
    full, (ox, oy) = grab_virtual()
    return full.crop((l - ox, t - oy, r - ox, b - oy))


def grab_full():
    return grab_virtual()[0]


# ---------------------------------------------------------------- 窗口探测

def window_at(x, y, exclude=()):
    """取屏幕坐标下的顶层窗口，返回 (hwnd, (l,t,r,b), title)；没有则 None。"""
    pt = wt.POINT(int(x), int(y))
    hwnd = user32.WindowFromPoint(pt)
    if not hwnd:
        return None
    root = user32.GetAncestor(hwnd, GA_ROOT) or hwnd
    if int(root) in exclude:
        return None
    if not user32.IsWindowVisible(root):
        return None
    r = wt.RECT()
    if not user32.GetWindowRect(root, ctypes.byref(r)):
        return None
    box = (r.left, r.top, r.right, r.bottom)
    if box[2] - box[0] < 8 or box[3] - box[1] < 8:
        return None
    n = user32.GetWindowTextLengthW(root)
    buf = ctypes.create_unicode_buffer(n + 2)
    user32.GetWindowTextW(root, buf, n + 2)
    return int(root), box, buf.value


# ---------------------------------------------------------------- 图像转换

def pil_to_photo(img):
    """PIL.Image → tk.PhotoImage（走 PNG + base64，不依赖 ImageTk）。"""
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return tk.PhotoImage(data=base64.b64encode(buf.getvalue()).decode("ascii"))


# ---------------------------------------------------------------- 保存

def save_shot(img, folder, prefix="Screenshot"):
    """保存为 Screenshots\\Screenshot_20261202-153012.png，返回完整路径。"""
    os.makedirs(folder, exist_ok=True)
    prefix = str(prefix or "Screenshot").replace(" ", "-")
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    name = "%s_%s.png" % (prefix, stamp)
    path = os.path.join(folder, name)
    i = 2
    while os.path.exists(path):
        name = "%s_%s_%d.png" % (prefix, stamp, i)
        path = os.path.join(folder, name)
        i += 1
    img.save(path, format="PNG")
    return path


def make_thumb(path, size=(248, 190)):
    """给截图生成缩略图缓存，返回缩略图路径（失败返回原图）。"""
    try:
        thumb = path.rsplit(".", 1)[0] + "_t.png"
        if os.path.isfile(thumb) and os.path.getmtime(thumb) >= os.path.getmtime(path):
            return thumb
        img = Image.open(path)
        img.load()
        img.thumbnail(size)
        img.save(thumb, format="PNG")
        return thumb
    except Exception:
        return path


# ---------------------------------------------------------------- 滚动拼接

def find_overlap(prev, new, min_ov=24, scale=4, tolerance=4.0, flat=4.0):
    """在 prev 底部与 new 顶部之间找最佳重叠高度。

    两段式：先在 1/scale 缩图上用三条竖带粗扫（快），
    再回原图在候选附近精算。两个关键防护：
    1) 三条竖带而不是一条，避免被局部重复图案骗到；
    2) 平坦区域（纯白页边距、纯色块）不参与判分，否则「白对白」会给出假完美匹配。
    返回重叠像素数；找不到可信重叠返回 0。
    """
    w = min(prev.width, new.width)
    if w < 8:
        return 0
    prev = prev.crop((0, 0, w, prev.height))
    new = new.crop((0, 0, w, new.height))
    ph, nh = prev.height, new.height
    max_ov = min(ph, nh) - 2
    if max_ov <= min_ov:
        return 0

    def strips(width, band):
        b = max(4, min(band, width))
        return [(0, b),
                (max(0, width // 2 - b // 2), min(width, width // 2 + b // 2)),
                (max(0, width - b), width)]

    def measure(img_a, img_b, bands, off_a, off_b, k, flat_limit):
        """只对「两边都有内容」的竖带计分。

        纯白页边距、纯色块这类平坦区域差异恒为 0，会让任意偏移都拿到
        完美分数，必须排除；全都不含内容则视为无效候选。
        返回 (平均差异, 有效竖带数)。
        """
        tot, n = 0.0, 0
        for x0, x1 in bands:
            a = img_a.crop((x0, off_a - k, x1, off_a)).convert("L")
            b = img_b.crop((x0, off_b, x1, off_b + k)).convert("L")
            if min(ImageStat.Stat(a).stddev[0],
                   ImageStat.Stat(b).stddev[0]) <= flat_limit:
                continue
            tot += sum(ImageStat.Stat(ImageChops.difference(a, b)).mean)
            n += 1
        if n == 0:
            return 1e9, 0
        return tot / n, n

    # ---- 粗扫：缩图 + 三条竖带 ----
    sw = max(12, w // scale)
    pa = prev.resize((sw, max(2, ph // scale)), Image.BILINEAR)
    pb = new.resize((sw, max(2, nh // scale)), Image.BILINEAR)
    ph2, nh2 = pa.height, pb.height
    max_k2 = min(ph2, nh2) - 1
    min_k2 = max(2, min_ov // scale)
    if max_k2 <= min_k2:
        return 0
    bands2 = strips(sw, 16)

    cands = []
    for k in range(max_k2, min_k2 - 1, -1):
        s, n = measure(pa, pb, bands2, ph2, 0, k, flat * 0.6)
        if n:
            cands.append((s, k))
    if not cands:
        return 0
    cands.sort()

    # ---- 精算：原图上验证前几名 ----
    bands = strips(w, 64)
    scored = []
    for _, k2 in cands[:5]:
        center = k2 * scale
        for k in range(max(min_ov, center - scale * 2),
                       min(max_ov, center + scale * 2) + 1):
            s, n = measure(prev, new, bands, ph, 0, k, flat)
            if n:
                scored.append((s, k))
    if not scored:
        return 0
    scored.sort()
    best_s, best_k = scored[0]

    if best_s <= 0.6:               # 几乎逐像素相同，直接采信
        return best_k
    if best_s > tolerance:          # 找不到可信重叠
        return 0
    # 区分度检查：若别处还有几乎一样好的匹配，说明内容周期性重复，
    # 这种时候宁可报「没识别到重叠」，也不能拼错把内容吃掉。
    for s, k in scored[1:]:
        if s - best_s >= 1.0:
            break
        if abs(k - best_k) > scale * 2:
            return 0
    return best_k


def stitch_append(base, new):
    """把 new 拼到 base 下面（自动去掉重叠），返回 (新图, 重叠像素, 是否可信)。"""
    if base is None:
        return new, 0, True
    w = min(base.width, new.width)
    if base.width != new.width:
        base = base.crop((0, 0, w, base.height))
        new = new.crop((0, 0, w, new.height))
    ov = find_overlap(base, new)
    if ov <= 0:
        out = Image.new("RGB", (w, base.height + new.height), (255, 255, 255))
        out.paste(base, (0, 0))
        out.paste(new, (0, base.height))
        return out, 0, False
    part = new.crop((0, ov, w, new.height))
    out = Image.new("RGB", (w, base.height + part.height), (255, 255, 255))
    out.paste(base, (0, 0))
    out.paste(part, (0, base.height))
    return out, ov, True


# ---------------------------------------------------------------- 框选浮层

class RegionSelector:
    """全屏框选浮层。

    用法：
        sel = RegionSelector(root, hint="拖动框选，双击选中窗口，Esc 取消")
        rect = sel.run()      # 返回 (l,t,r,b) 屏幕坐标，取消返回 None
    """

    DIM = "gray50"

    def __init__(self, master, hint="", exclude=()):
        self.master = master
        self.hint = hint
        self.exclude = set(int(h) for h in exclude)
        self.result = None
        self.window_hwnd = None

        self.vx, self.vy, self.vw, self.vh = virtual_screen()
        self.full = grab_region((self.vx, self.vy,
                                 self.vx + self.vw, self.vy + self.vh))
        # 浮层必须 1:1 铺满整个虚拟屏，否则框选坐标会对不上真实像素
        self.disp = self.full
        self.scale = 1.0

        self._start = None
        self._cur = None
        self._drag = False
        self._win_box = None
        self._win_hwnd = None
        self._after = None

        self.top = tk.Toplevel(master)
        self.top.withdraw()
        self.top.overrideredirect(True)
        self.top.geometry("%dx%d+%d+%d" % (self.vw, self.vh, self.vx, self.vy))
        self.top.configure(bg="black")
        try:
            self.top.attributes("-topmost", True)
        except Exception:
            pass
        no_taskbar(self.top)      # 全屏选区浮层不进任务栏

        self.cv = tk.Canvas(self.top, width=self.vw, height=self.vh,
                            highlightthickness=0, bd=0, bg="black",
                            cursor="crosshair")
        self.cv.pack(fill="both", expand=True)

        self._photo = pil_to_photo(self.disp)
        self.cv.create_image(0, 0, image=self._photo, anchor="nw")

        # 压暗层：先整屏压暗，框选后只压暗四边
        self._dim = [self.cv.create_rectangle(0, 0, self.vw, self.vh,
                                              fill="black", stipple=self.DIM,
                                              outline="")]
        # 窗口吸附提示框
        self._win_rect = self.cv.create_rectangle(0, 0, 0, 0,
                                                  outline=C["accent"], width=2,
                                                  state="hidden")
        self._win_tag = self.cv.create_text(0, 0, text="", anchor="sw",
                                            fill="#FFFFFF",
                                            font=(UI_FONT, 9), state="hidden")
        # 选区
        self._sel_rect = self.cv.create_rectangle(0, 0, 0, 0,
                                                  outline=C["accent"], width=2,
                                                  state="hidden")
        self._sel_size = self.cv.create_text(0, 0, text="", anchor="nw",
                                             fill="#FFFFFF",
                                             font=(UI_FONT, 9), state="hidden")
        # 十字线
        self._cx = self.cv.create_line(0, 0, 0, 0, fill="#FF7A45", width=1,
                                       dash=(4, 4), state="hidden")
        self._cy = self.cv.create_line(0, 0, 0, 0, fill="#FF7A45", width=1,
                                       dash=(4, 4), state="hidden")
        # 顶部提示条
        self.cv.create_text(self.vw // 2, 24, text=self.hint,
                            fill="#FFFFFF", font=(UI_FONT, 10),
                            anchor="n")

        self.cv.bind("<Button-1>", self._press)
        self.cv.bind("<B1-Motion>", self._motion)
        self.cv.bind("<ButtonRelease-1>", self._release)
        self.cv.bind("<Motion>", self._hover)
        self.cv.bind("<Double-Button-1>", self._double)
        self.cv.bind("<Escape>", lambda e: self._cancel())
        self.cv.bind("<Return>", lambda e: self._confirm())

    # ---------- 坐标换算 ----------
    def _real(self, dx, dy):
        """画布坐标 → 屏幕坐标。"""
        return self.vx + int(dx / self.scale), self.vy + int(dy / self.scale)

    def _disp_box(self, box):
        """屏幕坐标 → 画布坐标。"""
        return ((box[0] - self.vx) * self.scale, (box[1] - self.vy) * self.scale,
                (box[2] - self.vx) * self.scale, (box[3] - self.vy) * self.scale)

    # ---------- 事件 ----------
    def _press(self, e):
        self._drag = True
        self._start = (e.x, e.y)
        self._cur = (e.x, e.y)
        self.cv.itemconfigure(self._win_rect, state="hidden")
        self.cv.itemconfigure(self._win_tag, state="hidden")
        self.cv.itemconfigure(self._cx, state="hidden")
        self.cv.itemconfigure(self._cy, state="hidden")
        self._paint_sel()

    def _motion(self, e):
        if not self._drag:
            return
        self._cur = (e.x, e.y)
        self._paint_sel()

    def _release(self, e):
        if not self._drag:
            return
        self._drag = False
        self._cur = (e.x, e.y)
        x1, y1 = self._start
        x2, y2 = self._cur
        if abs(x2 - x1) < 4 or abs(y2 - y1) < 4:
            self._reset_dim()
            self.cv.itemconfigure(self._sel_rect, state="hidden")
            self.cv.itemconfigure(self._sel_size, state="hidden")
            return
        self._confirm()

    def _hover(self, e):
        if self._drag:
            return
        # 十字线
        self.cv.coords(self._cx, e.x, 0, e.x, self.vh)
        self.cv.coords(self._cy, 0, e.y, self.vw, e.y)
        self.cv.itemconfigure(self._cx, state="normal")
        self.cv.itemconfigure(self._cy, state="normal")

        # 窗口吸附（节流）
        if self._after:
            return
        self._after = self.top.after(40, lambda: self._detect_window(e.x, e.y))

    def _detect_window(self, dx, dy):
        self._after = None
        rx, ry = self._real(dx, dy)
        hit = window_at(rx, ry, exclude=self.exclude | {int(self.top.winfo_id())})
        if not hit:
            self.cv.itemconfigure(self._win_rect, state="hidden")
            self.cv.itemconfigure(self._win_tag, state="hidden")
            self._win_box = None
            return
        hwnd, box, title = hit
        self._win_hwnd, self._win_box = hwnd, box
        l, t, r, b = self._disp_box(box)
        self.cv.coords(self._win_rect, l, t, r, b)
        self.cv.itemconfigure(self._win_rect, state="normal")
        txt = "%d × %d" % (box[2] - box[0], box[3] - box[1])
        if title:
            txt = title[:40] + "   " + txt
        self.cv.coords(self._win_tag, l + 2, t - 4)
        self.cv.itemconfigure(self._win_tag, text=txt, state="normal")

    def _double(self, e):
        """双击：截当前鼠标下的窗口。"""
        if self._win_box:
            self.result = self._win_box
            self.window_hwnd = self._win_hwnd
            self._close()

    def _confirm(self):
        if self._drag or not self._start or not self._cur:
            return
        x1, y1 = self._start
        x2, y2 = self._cur
        l, t = self._real(min(x1, x2), min(y1, y2))
        r, b = self._real(max(x1, x2), max(y1, y2))
        if r - l < 4 or b - t < 4:
            return
        self.result = (l, t, r, b)
        self._close()

    def _cancel(self):
        self.result = None
        self._close()

    def _close(self):
        try:
            self.top.destroy()
        except Exception:
            pass

    # ---------- 绘制 ----------
    def _reset_dim(self):
        for d in self._dim:
            self.cv.coords(d, 0, 0, self.vw, self.vh)
        self._dim = [self._dim[0]]

    def _paint_sel(self):
        x1, y1 = self._start
        x2, y2 = self._cur
        l, t = min(x1, x2), min(y1, y2)
        r, b = max(x1, x2), max(y1, y2)

        # 四边压暗，中间保持原亮度
        for d in self._dim:
            self.cv.delete(d)
        self._dim = []
        for box in ((0, 0, self.vw, t), (0, b, self.vw, self.vh),
                    (0, t, l, b), (r, t, self.vw, b)):
            self._dim.append(self.cv.create_rectangle(
                box[0], box[1], box[2], box[3], fill="black",
                stipple=self.DIM, outline=""))

        self.cv.coords(self._sel_rect, l, t, r, b)
        self.cv.itemconfigure(self._sel_rect, state="normal")

        rl, rt = self._real(l, t)
        rr, rb = self._real(r, b)
        self.cv.coords(self._sel_size, l + 3, t + 3)
        self.cv.itemconfigure(self._sel_size,
                              text="%d × %d" % (rr - rl, rb - rt), state="normal")

    # ---------- 运行 ----------
    def run(self):
        self.top.deiconify()
        self.top.lift()
        try:
            self.top.focus_force()
        except Exception:
            pass
        self.cv.focus_set()
        self.master.wait_window(self.top)
        return self.result


# ---------------------------------------------------------------- 长截图

class LongShot:
    """滚动拼接长截图。

    流程：框选区域 → 抓第一屏 → 用户滚动内容 → 点「截下一屏」→ 自动去重叠拼上。
    控制条会自动避开选区，不会把自己截进去。
    """

    def __init__(self, master, rect, on_done=None, toast=None):
        self.master = master
        self.rect = rect
        self.on_done = on_done
        self.toast = toast
        self.img = None
        self.count = 0
        self._busy = False

        self.top = tk.Toplevel(master)
        self.top.title(_T("长截图"))
        self.top.configure(bg=C["bg"])
        self.top.resizable(False, False)
        try:
            self.top.attributes("-topmost", True)
        except Exception:
            pass
        no_taskbar(self.top)

        wrap = tk.Frame(self.top, bg=C["bg"])
        wrap.pack(fill="both", expand=True, padx=14, pady=12)

        self.lbl = tk.Label(wrap, text="", bg=C["bg"], fg=C["text"],
                            font=(UI_FONT, 10), anchor="w", justify="left")
        self.lbl.pack(fill="x")
        self.tip = tk.Label(wrap, text=_T("滚动页面后点「截下一屏」，重复到内容截完"),
                            bg=C["bg"], fg=C["faint"], font=(UI_FONT, 8),
                            anchor="w")
        self.tip.pack(fill="x", pady=(2, 8))

        btns = tk.Frame(wrap, bg=C["bg"])
        btns.pack(fill="x")
        self.btn_next = tk.Button(btns, text=_T("截下一屏"), command=self.next_frame,
                                  bg=C["accent"], fg=C["on_accent"], bd=0,
                                  font=(UI_FONT, 9), padx=14, pady=5,
                                  activebackground=C["accent_dark"],
                                  activeforeground=C["on_accent"], cursor="hand2")
        self.btn_next.pack(side="left")
        tk.Button(btns, text=_T("完成"), command=self.finish, bg=C["panel"],
                  fg=C["text"], bd=0, font=(UI_FONT, 9), padx=14, pady=5,
                  activebackground=C["sel"], cursor="hand2").pack(side="left",
                                                                 padx=(8, 0))
        tk.Button(btns, text=_T("取消"), command=self.close, bg=C["panel"],
                  fg=C["subtle"], bd=0, font=(UI_FONT, 9), padx=12, pady=5,
                  activebackground=C["sel"], cursor="hand2").pack(side="left",
                                                                 padx=(6, 0))

        self._place_bar()
        self.top.bind("<Return>", lambda e: self.next_frame())
        self.top.bind("<Escape>", lambda e: self.close())
        self.top.bind("<space>", lambda e: self.next_frame())
        self._first_frame()

    def _place_bar(self):
        """把控制条放到选区外面，避免被截进去。"""
        self.top.update_idletasks()
        bw = max(320, self.top.winfo_reqwidth())
        bh = max(96, self.top.winfo_reqheight())
        l, t, r, b = self.rect
        vx, vy, vw, vh = virtual_screen()
        x = max(vx + 8, min(l, vx + vw - bw - 8))
        y = b + 10
        if y + bh > vy + vh - 8:
            y = t - bh - 10
        if y < vy + 8:
            y = vy + 8
            x = max(vx + 8, min(r + 10, vx + vw - bw - 8))
        self.top.geometry("%dx%d+%d+%d" % (bw, bh, x, y))

    def _first_frame(self):
        try:
            self.img = grab_region(self.rect)
        except Exception:
            self.img = None
        self._update_label()

    def next_frame(self):
        if self._busy:
            return
        self._busy = True
        try:
            frame = grab_region(self.rect)
        except Exception:
            self._busy = False
            return
        self.img, ov, ok = stitch_append(self.img, frame)
        self.count += 1
        if not ok:
            self.tip.configure(text=_T("这一屏没找到重叠，已直接接上（可能重复一小段）"),
                               fg=C["accent_dark"])
        else:
            self.tip.configure(
                text=_T("滚动页面后点「截下一屏」，重复到内容截完"), fg=C["faint"])
        self._busy = False
        self._update_label()

    def _update_label(self):
        if self.img is None:
            self.lbl.configure(text=_T("第一屏抓取失败"))
            return
        self.lbl.configure(
            text=_T("已拼接 %d 屏   ·   当前 %d × %d") % (self.count + 1,
                                                      self.img.width,
                                                      self.img.height))

    def finish(self):
        img = self.img
        self.close()
        if img is not None and self.on_done:
            self.on_done(img)

    def close(self):
        try:
            self.top.destroy()
        except Exception:
            pass
