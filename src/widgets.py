# -*- coding: utf-8 -*-
"""配色、字体与通用小控件（全部自绘，避免系统主题干扰）。"""
import os
import sys

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk

# 主题配色。C 是全局共享的同一份字典：各模块 `from widgets import C` 拿到的是
# 同一个对象，apply_theme() 原地更新它，所有模块立即可见；已创建的控件需要重建
# 界面才会换色（App._rebuild_ui 负责）。
# belt 字段决定顶部工具栏（ToolBelt）的皮带款式：white / brown / dark。
_THEME_LIGHT = {
    "bg": "#FFFFFF",          # 内容区
    "panel": "#F5F5F7",       # 侧栏 / 顶栏（macOS 灰）
    "panel2": "#ECECF1",      # 次级面板
    "border": "#E8E8ED",      # 极细分隔线
    "border2": "#DCDCE1",     # 控件描边
    "text": "#1D1D1F",        # 主文本（Apple 近黑）
    "subtle": "#6E6E73",      # 次级文本
    "faint": "#9A9AA0",       # 弱化文本
    "accent": "#007AFF",      # 系统蓝
    "accent_dark": "#0062CC",
    "accent_soft": "#E8F1FF", # 蓝色浅底（选中/高亮）
    "on_accent": "#FFFFFF",   # 强调色上的文字
    "sel": "#E7E7EC",         # 选中底
    "hover": "#F0F0F4",       # 悬停底
    "error": "#FF3B30",       # 系统红
    "ok": "#34C759",          # 系统绿
    "white": "#FFFFFF",       # 输入框 / 卡片底
    "seg": "#EDEDF2",         # 分段控件底
    "segline": "#D8D8DE",     # 分段控件描边
    "seg_thumb": "#FFFFFF",   # 分段控件选中滑块
    "seg_thumb_line": "#D2D2D8",
    "hud": "#2C2C2E",         # 提示浮层
    "hud_fg": "#FFFFFF",
    "select": "#CFE0FB",      # 文本选中背景
    "cur": "#ECEEF1",         # 编辑器当前行高亮
    "banner_bg": "#EEF4FF",   # 提示横幅底
    "banner_fg": "#1F4E9E",
    "banner_sub": "#5B7BB5",
    "scroll": "#C7C7CC",      # 滚动条滑块
    "scroll_active": "#AEAEB2",
    "switch_off": "#D1D1D6",  # 开关关闭态
    "menu_border": "#D8D8DE", # 菜单描边
    "danger_soft": "#FFE3E1", # 删除按钮悬停底
    "belt": "white",
}

_THEME_DARK = {
    "bg": "#1E1E20",
    "panel": "#252528",
    "panel2": "#2C2C2E",
    "border": "#38383B",
    "border2": "#48484C",
    "text": "#F5F5F7",
    "subtle": "#A6A6AC",
    "faint": "#7E7E85",
    "accent": "#0A84FF",
    "accent_dark": "#5AA9FF",
    "accent_soft": "#1E3556",
    "on_accent": "#FFFFFF",
    "sel": "#3A3A3E",
    "hover": "#303034",
    "error": "#FF453A",
    "ok": "#30D158",
    "white": "#2C2C2F",
    "seg": "#2C2C2F",
    "segline": "#3C3C40",
    "seg_thumb": "#545459",
    "seg_thumb_line": "#64646A",
    "hud": "#48484C",
    "hud_fg": "#FFFFFF",
    "select": "#3D4F6E",
    "cur": "#2A2A2E",
    "banner_bg": "#1D3350",
    "banner_fg": "#9EC5FF",
    "banner_sub": "#7FA6DD",
    "scroll": "#5A5A60",
    "scroll_active": "#77777E",
    "switch_off": "#48484C",
    "menu_border": "#4A4A4E",
    "danger_soft": "#4A2624",
    "belt": "dark",
}

# 经典：浅色界面 + 棕色皮带（对应「棕色皮带」参考款）
_THEME_CLASSIC = dict(_THEME_LIGHT, belt="brown")

C = dict(_THEME_LIGHT)

THEMES = {
    "light": {"name": "浅色 · 白皮带", "colors": _THEME_LIGHT},
    "dark": {"name": "深色 · 炭黑皮带", "colors": _THEME_DARK},
    "classic": {"name": "经典 · 棕皮带", "colors": _THEME_CLASSIC},
}
_theme = ["light"]


def apply_theme(name):
    """切换全局配色（原地更新 C）。返回实际生效的主题名。"""
    if name not in THEMES:
        name = "light"
    _theme[0] = name
    C.clear()
    C.update(THEMES[name]["colors"])
    return name


def current_theme():
    return _theme[0]


UI_FONT = "Noto Sans SC"      # 思源黑体系，最接近 PingFang SC；缺失时 resolve_ui_font 会回退
ICON_FONT = "Segoe Fluent Icons"
ICON_FALLBACK = "Segoe MDL2 Assets"

# Segoe 图标码位（Fluent / MDL2 通用）
ICONS = {
    "add": "\uE710",
    "delete": "\uE74D",
    "lock": "\uE72E",
    "unlock": "\uE785",
    "edit": "\uE70F",
    "save": "\uE74E",
    "pin": "\uE718",
    "unpin": "\uE77A",
    "copy": "\uE8C8",
    "search": "\uE721",
    "menu": "\uE712",
    "settings": "\uE713",
    "clock": "\uE823",
    "calendar": "\uE787",
    "doc": "\uE8A5",
    "paste": "\uE77F",
    "image": "\uEB9F",
    "clear": "\uE894",
    "folder": "\uE8B7",
    "play": "\uE768",
    "pause": "\uE769",
    "more": "\uE712",
    "close": "\uE711",
    "check": "\uE73E",
    "box": "\uE739",
    "boxon": "\uE73A",
    "sum": "\uE8EF",
    "refresh": "\uE72C",
}


_UI_MODULES = ("app", "screenshot", "annotate", "board", "magnifier",
               "pinwin", "converter", "saveas", "widgets", "toolbelt",
               "about", "cliplist")


def resolve_ui_font(root):
    """按当前界面语言挑一个系统真正装了的正文字体，并同步到各模块的 UI_FONT。

    各模块都是 `from widgets import UI_FONT` 拿的字符串副本，光改这里的全局
    不会影响它们，所以要把模块里的同名常量一起改掉。换语言重建界面时也会
    再调一次，让日/韩/泰/繁体等各自用上合适的字体。
    """
    global UI_FONT
    try:
        fams = set(tkfont.families(root))
    except Exception:
        return UI_FONT
    cands = []
    try:
        import i18n
        cands.extend(i18n.font_candidates())
    except Exception:
        pass
    cands += [UI_FONT, "Noto Sans SC", "PingFang SC", "Microsoft YaHei UI",
              "Microsoft YaHei", "Segoe UI"]
    for cand in cands:
        if cand in fams:
            UI_FONT = cand
            break
    for name in _UI_MODULES:
        mod = sys.modules.get(name)
        if mod is not None and hasattr(mod, "UI_FONT"):
            mod.UI_FONT = UI_FONT
    return UI_FONT


def resolve_icon_font(root):
    global ICON_FONT
    fams = set(tkfont.families(root))
    if ICON_FONT in fams:
        return ICON_FONT
    if ICON_FALLBACK in fams:
        ICON_FONT = ICON_FALLBACK
        return ICON_FONT
    ICON_FONT = UI_FONT
    return ICON_FONT


def round_pts(x1, y1, x2, y2, r=6):
    """圆角矩形的平滑多边形顶点（hover 高亮靠改坐标复用同一个 item）。"""
    r = min(r, (x2 - x1) / 2, (y2 - y1) / 2)
    return [
        x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
        x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
        x1, y2, x1, y2 - r, x1, y1 + r, x1, y1,
    ]


def round_rect(canvas, x1, y1, x2, y2, r=6, **kw):
    return canvas.create_polygon(round_pts(x1, y1, x2, y2, r), smooth=True, **kw)


def foreground_pid():
    """当前前台窗口属于哪个进程（判断用户有没有切到别的程序）。"""
    try:
        import ctypes
        import ctypes.wintypes as wt
        u32 = ctypes.windll.user32
        h = u32.GetForegroundWindow()
        if not h:
            return 0
        p = wt.DWORD()
        u32.GetWindowThreadProcessId(h, ctypes.byref(p))
        return p.value
    except Exception:
        return 0


_VK_BUTTONS = (0x01, 0x02, 0x04)      # 左 / 右 / 中键


def mouse_buttons():
    """(当前按下的键位掩码, 自上次调用后按下过的键位掩码)。

    Tk 的 grab_set() 只是 Tk 内部的过滤，并不持有系统鼠标捕获
    （实测 GetCapture() 为空），所以点在别的程序窗口上的点击**根本到不了
    我们进程**——靠 grab 收「点外面」是行不通的，必须自己轮询系统按键。
    0x8000 = 现在按着，0x0001 = 自上次查询后按下过（快按快放也能抓到）。
    """
    down = clicked = 0
    try:
        import ctypes
        u32 = ctypes.windll.user32
        for i, vk in enumerate(_VK_BUTTONS):
            st = u32.GetAsyncKeyState(vk)
            if st & 0x8000:
                down |= 1 << i
            if st & 0x0001:
                clicked |= 1 << i
    except Exception:
        pass
    return down, clicked


_GWL_EXSTYLE = -20
_WS_EX_TOOLWINDOW = 0x00000080
_WS_EX_APPWINDOW = 0x00040000
_WS_CHILD = 0x40000000
_SWP = 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020   # NOSIZE|NOMOVE|NOZORDER|NOACTIVATE|FRAMECHANGED


def _apply_toolwindow(win):
    try:
        import ctypes
        u32 = ctypes.windll.user32
        u32.GetWindowLongW.restype = ctypes.c_long
        h = win.winfo_id()
        st = u32.GetWindowLongW(h, -16) & 0xFFFFFFFF
        if st & _WS_CHILD:                       # 有装饰的窗口：样式在外层框上
            h = u32.GetParent(h) or h
        ex = u32.GetWindowLongW(h, _GWL_EXSTYLE) & 0xFFFFFFFF
        new = (ex | _WS_EX_TOOLWINDOW) & ~_WS_EX_APPWINDOW
        if new != ex:
            u32.SetWindowLongW(h, _GWL_EXSTYLE, new)
            u32.SetWindowPos(h, 0, 0, 0, 0, 0, _SWP)
        return True
    except Exception:
        return False


def no_taskbar(win):
    """把窗口标成工具窗：不出现在任务栏 / Alt+Tab。

    Tk 的 overrideredirect 窗口是无主 WS_POPUP，Explorer 会照样给它一个任务栏
    按钮——弹菜单、放大镜、贴图、悬浮窗全都会冒出一个「顺手」。样式在窗口
    **映射之后**才不会被 Tk 重写，所以顺手挂一个 <Map> 钩子，每次显示都补一次。
    """
    _apply_toolwindow(win)
    try:
        win.bind("<Map>", lambda e, w=win: _apply_toolwindow(w), add="+")
    except Exception:
        pass
    return True


_corner_cache = {}
_corner_owner = [None]


def _corner_images(r, fill, bg, border=None, owner=None):
    """用 PIL 超采样画四个角的圆角贴图，比 Tk 的圆弧平滑得多。

    每个角是一张 r×r 的小图：圆角外侧是父容器底色，内侧是卡片底色，
    中间是抗锯齿过渡，所以贴上去看不出接缝。
    """
    # 贴图绑定在具体的 Tk 解释器上：换了根窗口必须清缓存并重新注册
    if owner is not None and _corner_owner[0] is not owner:
        _corner_cache.clear()
        _corner_owner[0] = owner
    key = (r, fill, bg, border)
    if key in _corner_cache:
        return _corner_cache[key]
    try:
        from PIL import Image, ImageDraw, ImageTk
    except Exception:
        return None
    S = 4                                   # 4 倍超采样再缩回来
    n = r * S
    base = Image.new("RGB", (n, n), bg)
    d = ImageDraw.Draw(base)
    # 圆心放在这张小图的右下角，画面里只剩左上那一段弧
    d.ellipse([0, 0, 2 * n - 1, 2 * n - 1], fill=fill)
    if border:
        d.arc([0, 0, 2 * n - 1, 2 * n - 1], 180, 270, fill=border, width=S)
    base = base.resize((r, r), Image.LANCZOS)
    # 顺序：左上 / 右上 / 右下 / 左下；右上和左下是同一张图各转 90°
    if owner is not None:
        imgs = [ImageTk.PhotoImage(base.rotate(a), master=owner)
                for a in (0, 270, 180, 90)]
    else:
        imgs = [ImageTk.PhotoImage(base.rotate(a)) for a in (0, 270, 180, 90)]
    _corner_cache[key] = imgs
    return imgs


def round_corners(widget, radius=12, fill=None, bg=None, border=None):
    """把方角 Frame 的四个角遮成圆角，做出 macOS 那种分组卡片。

    tk.Frame 自己画不了圆角，就在四个角各贴一个 radius×radius 的小画布，
    把直角盖掉。用 PIL 预渲染的贴图，边缘是抗锯齿的。
    """
    fill = fill or widget.cget("bg")
    bg = bg or C["bg"]
    r = max(4, int(radius))
    imgs = _corner_images(r, fill, bg, border, widget)
    spots = (dict(x=0, y=0),
             dict(relx=1.0, y=0, anchor="ne"),
             dict(relx=1.0, rely=1.0, anchor="se"),
             dict(x=0, rely=1.0, anchor="sw"))
    out = []
    for i, place_kw in enumerate(spots):
        cv = tk.Canvas(widget, width=r, height=r, bg=bg,
                       highlightthickness=0, bd=0, takefocus=0)
        cv.place(**place_kw)
        if imgs:
            cv.create_image(0, 0, image=imgs[i], anchor="nw")
            cv.image = imgs[i]              # 留引用，否则图会被回收
        out.append(cv)
    return out


class Tooltip:
    def __init__(self, widget, text, delay=550):
        self.widget = widget
        self.text = text
        self.delay = delay
        self.tip = None
        self._after = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")

    def _schedule(self, _=None):
        self._cancel()
        self._after = self.widget.after(self.delay, self._show)

    def _cancel(self):
        if self._after:
            try:
                self.widget.after_cancel(self._after)
            except Exception:
                pass
            self._after = None

    def _show(self):
        if self.tip or not self.text:
            return
        try:
            x = self.widget.winfo_rootx()
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
        except Exception:
            return
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.attributes("-topmost", True)
        frame = tk.Frame(self.tip, bg=C["hud"], bd=0)
        frame.pack()
        tk.Label(frame, text=self.text, bg=C["hud"], fg=C["hud_fg"],
                 font=(UI_FONT, 9), padx=8, pady=4).pack()
        self.tip.wm_geometry("+%d+%d" % (x, y))
        no_taskbar(self.tip)

    def _hide(self, _=None):
        self._cancel()
        if self.tip:
            try:
                self.tip.destroy()
            except Exception:
                pass
            self.tip = None


class IconButton(tk.Canvas):
    """纯图标按钮，带 hover 背景与 tooltip。"""

    def __init__(self, master, glyph, command=None, size=30, icon_size=11,
                 bg=None, fg=None, hover=None, tip=None, radius=6):
        bg = bg or C["bg"]
        super().__init__(master, width=size, height=size, bg=bg,
                         highlightthickness=0, bd=0, cursor="hand2")
        self._bg = bg
        self._fg = fg or C["subtle"]
        self._hover = hover or C["hover"]
        self._command = command
        self._enabled = True
        self._hover_on = False
        self._rect = round_rect(self, 1, 1, size - 1, size - 1, radius,
                                fill=bg, outline="")
        self._txt = self.create_text(size / 2, size / 2, text=glyph,
                                     font=(ICON_FONT, icon_size), fill=self._fg)
        self.bind("<Enter>", self._enter)
        self.bind("<Leave>", self._leave)
        self.bind("<Button-1>", self._press)
        self.bind("<ButtonRelease-1>", self._release)
        if tip:
            Tooltip(self, tip)

    def set_glyph(self, glyph, fg=None):
        self.itemconfigure(self._txt, text=glyph)
        if fg:
            self._fg = fg
            self.itemconfigure(self._txt, fill=fg)

    def set_color(self, fg):
        self._fg = fg
        self.itemconfigure(self._txt, fill=fg)

    def set_enabled(self, on):
        self._enabled = bool(on)
        self.itemconfigure(self._txt, fill=self._fg if on else C["faint"])

    def _enter(self, _=None):
        if self._enabled:
            self.itemconfigure(self._rect, fill=self._hover)
            self._hover_on = True

    def _leave(self, _=None):
        self.itemconfigure(self._rect, fill=self._bg)
        self._hover_on = False

    def _press(self, _=None):
        if self._enabled:
            self.itemconfigure(self._rect, fill=C["sel"])

    def _release(self, _=None):
        if not self._enabled:
            return
        self.itemconfigure(self._rect, fill=self._hover if self._hover_on else self._bg)
        if self._command:
            self._command()


class PillButton(tk.Canvas):
    """圆角胶囊按钮：图标 + 文字。

    width 只是「最小宽度」：文字比它宽时自动加宽，避免英文等长文案被裁掉。
    """

    PAD_L, PAD_R, ICON_W = 14, 14, 18

    def __init__(self, master, text, command=None, glyph=None, width=None,
                 height=30, bg=None, fg=None, fill=None, border=None,
                 font_size=10, radius=15, hover_fill=None):
        bg = bg or C["panel"]
        fill = fill or C["bg"]
        border = border or C["border2"]
        fg = fg or C["text"]
        self._command = command
        self._bg = bg
        self._fill = fill
        self._hover_fill = hover_fill or C["hover"]
        self._border = border
        self._enabled = True
        self._text = text
        self._glyph = glyph
        self._fg = fg
        self._font = tkfont.Font(family=UI_FONT, size=font_size)
        self._radius = radius
        self._min_w = int(width or 0)
        w = max(self._min_w, self._natural_width(text))
        super().__init__(master, width=w, height=height, bg=bg,
                         highlightthickness=0, bd=0, cursor="hand2")
        self._cw, self._ch = w, height
        self._rect = round_rect(self, 1, 1, w - 1, height - 1, radius,
                                fill=fill, outline=border)
        x = self.PAD_L
        self._icon = None
        if glyph:
            self._icon = self.create_text(x, height / 2, text=glyph,
                                          font=(ICON_FONT, font_size - 1),
                                          fill=fg, anchor="w")
            x += self.ICON_W
        self._label = self.create_text(x, height / 2, text=text, anchor="w",
                                       font=(UI_FONT, font_size), fill=fg)
        self.bind("<Enter>", lambda e: self._paint(self._hover_fill))
        self.bind("<Leave>", lambda e: self._paint(self._fill))
        self.bind("<Button-1>", lambda e: self._paint(C["sel"]))
        self.bind("<ButtonRelease-1>", self._click)

    def _natural_width(self, text):
        """左内边距 +（图标）+ 文字宽 + 右内边距，保证文字两端都留白。"""
        return (self.PAD_L + (self.ICON_W if self._glyph else 0)
                + self._font.measure(text) + self.PAD_R)

    def _resize(self, w):
        if w == self._cw:
            return
        self._cw = w
        self.configure(width=w)
        try:
            self.delete(self._rect)
            self._rect = round_rect(self, 1, 1, w - 1, self._ch - 1,
                                    self._radius, fill=self._fill,
                                    outline=self._border)
            self.tag_lower(self._rect)
        except Exception:
            pass

    def _paint(self, color):
        if self._enabled:
            self.itemconfigure(self._rect, fill=color)

    def _click(self, _=None):
        if not self._enabled:
            return
        self._paint(self._hover_fill)
        if self._command:
            self._command()

    def set_text(self, text):
        self._text = text
        self.itemconfigure(self._label, text=text)
        self._resize(max(self._min_w, self._natural_width(text)))

    def set_enabled(self, on):
        self._enabled = bool(on)
        color = C["text"] if on else C["faint"]
        self.itemconfigure(self._label, fill=color)
        if self._glyph:
            self.itemconfigure(self._icon, fill=color)


_MAGIC = "#FF00FE"          # 透明色键，用来做圆角弹窗
_bg_cache = {}
_bg_owner = [None]


def _rounded_bg(w, h, radius=10, fill="#FFFFFF", border="#D8D8DE",
                bg=_MAGIC, scale=4, owner=None):
    """预渲染一张圆角面板底图。

    圆角外侧必须是**纯色键**（用来做透明），所以遮罩先超采样再二值化：
    抗锯齿的半透明像素会被色键吃掉，否则四个角上会留一圈洋红毛边。
    PhotoImage 绑定在具体的 Tk 解释器上，换根窗口必须清缓存。
    """
    if owner is not None and _bg_owner[0] is not owner:
        _bg_cache.clear()
        _bg_owner[0] = owner
    key = (w, h, radius, fill, border, bg)
    if key in _bg_cache:
        return _bg_cache[key]
    try:
        from PIL import Image, ImageDraw, ImageTk
    except Exception:
        return None
    W, H, r = w * scale, h * scale, radius * scale
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, W - 1, H - 1], radius=r,
                                           fill=255)
    mask = mask.resize((w, h), Image.LANCZOS).point(
        lambda v: 255 if v >= 128 else 0)

    panel = Image.new("RGB", (W, H), fill)
    ImageDraw.Draw(panel).rounded_rectangle([0, 0, W - 1, H - 1], radius=r,
                                            outline=border, width=scale)
    panel = panel.resize((w, h), Image.LANCZOS)

    out = Image.new("RGB", (w, h), bg)
    out.paste(panel, (0, 0), mask)
    ph = ImageTk.PhotoImage(out)
    _bg_cache[key] = ph
    return ph


def _screen_area(px, py):
    """包含屏幕坐标 (px, py) 的那块显示器的可用区域 (l, t, r, b)。

    多屏关键：Tk 的 winfo_screenwidth/height 只给主屏尺寸，且坐标原点在主屏
    左上角——副屏在左侧/上方时坐标是负数，在主屏右侧时坐标大于主屏宽。
    用主屏尺寸去夹菜单位置，菜单就会被拽到另一块屏上。
    """
    try:
        import winapi
        return winapi.monitor_work_area(px, py)
    except Exception:
        return (0, 0, 1920, 1080)


class MacMenu:
    """macOS 风格弹出菜单（替代 tk.Menu）。

    外观：白色圆角面板、极细描边、hover 时整行系统蓝高亮、右侧灰色快捷键、
    左侧勾选标记、级联子菜单。

    性能与窗口卫生（v2.6）：
    - 每个菜单**复用一个常驻 Toplevel**，关闭只是 withdraw，不再每次销毁重建；
    - hover 只移动一个高亮多边形 + 改两行文字颜色，不整块重画；
    - 所有弹窗都打上 WS_EX_TOOLWINDOW，任务栏不会再冒出「顺手」；
    - 一个 150ms 看门狗盯着：主窗口最小化/隐藏、或前台切到别的程序就关掉整条链，
      避免菜单留在桌面上、以及残留 grab 把主界面拖成「卡死」。
    """

    ITEM_H = 30
    SEP_H = 9
    PAD_Y = 6
    PAD_X = 12
    CHECK_W = 20
    ARROW_W = 14
    RADIUS = 10

    _open_chain = []        # 当前打开着的菜单（根 → 子）
    _live = []              # 复用中的菜单窗口（LRU，超上限就销毁最旧的）
    MAX_IDLE = 10
    _watch_job = None
    _watch_master = None
    _watch_n = 0
    _away_n = 0
    _fg_bad = 0
    _watch_px = _watch_py = -1
    _pointer_hook = None     # 测试用：替掉真实鼠标坐标（自测时不碰用户鼠标）
    _fg_probe = None         # 测试用：替掉「前台进程」判定
    _btn_hook = None         # 测试用：替掉「鼠标按键」探测
    _btn_down = 0            # 上一次拍子看到的按键状态
    TICK_MS = 28            # 悬停刷新间隔（≈36fps，跟手且几乎不占 CPU）
    SUB_DELAY = 70          # 悬停到「有子菜单」的项，多少毫秒后弹出子菜单

    def __init__(self, master, tearoff=0, font=None, parent=None, **kw):
        self.master = master
        self.parent = parent
        self.postcommand = None
        self.on_close = kw.get("on_close")
        self._items = []
        self._win = None        # 复用的 Toplevel（关掉只隐藏）
        self._top = None        # 当前可见窗口；关闭后置 None
        self._cv = None
        self._photo = None
        self._hl = None
        self._row_items = []
        self._cv_w = self._cv_h = 0
        self._keyed = False
        self._hover = -1
        self._sub = None
        self._sub_index = -1
        self._sub_job = None
        self._sub_pending = -1
        self._want = False           # 「现在应该看得见吗」——Map 守卫的唯一依据
        self._rx = self._ry = 0      # 弹出后的屏幕坐标（跟手判定用）
        self._fg0 = 0
        self._metrics_cache = None
        self._rows_cache = None
        self._size = 10
        self._f = self._fa = self._fi = None
        self._set_font(font)

    def _set_font(self, font):
        size = 10
        if isinstance(font, (tuple, list)) and len(font) >= 2:
            try:
                size = int(font[1])
            except Exception:
                size = 10
        self._size = size
        self._f = tkfont.Font(family=UI_FONT, size=size)
        self._fa = tkfont.Font(family=UI_FONT, size=max(8, size - 1))
        self._fi = tkfont.Font(family=ICON_FONT, size=max(8, size - 1))

    # ---------- 构建（对齐 tk.Menu 的写法） ----------
    def _dirty(self):
        self._metrics_cache = None
        self._rows_cache = None

    def add_command(self, label="", accelerator=None, command=None,
                    state="normal", **kw):
        self._items.append(dict(kind="command", label=label,
                                accel=accelerator, command=command,
                                state=state, checked=None))
        self._dirty()

    def add_separator(self, **kw):
        self._items.append(dict(kind="separator", label=""))
        self._dirty()

    def add_cascade(self, label="", menu=None, **kw):
        self._items.append(dict(kind="cascade", label=label, menu=menu,
                                state=kw.get("state", "normal")))
        self._dirty()

    def add_radiobutton(self, label="", variable=None, value=None,
                        command=None, accelerator=None, state="normal", **kw):
        self._items.append(dict(kind="radiobutton", label=label,
                                variable=variable, value=value,
                                command=command, accel=accelerator,
                                state=state))
        self._dirty()

    def add_checkbutton(self, label="", variable=None, command=None,
                        accelerator=None, state="normal", **kw):
        self._items.append(dict(kind="checkbutton", label=label,
                                variable=variable, command=command,
                                accel=accelerator, state=state))
        self._dirty()

    def configure(self, **kw):
        if "postcommand" in kw:
            self.postcommand = kw["postcommand"]
        if "font" in kw:
            self._set_font(kw["font"])
            self._dirty()

    config = configure

    def delete(self, a, b=None):
        if str(a) in ("0", "1") and str(b) in ("end", "None"):
            self._items = []
        else:
            try:
                del self._items[int(a):(None if b is None else int(b) + 1)]
            except Exception:
                self._items = []
        self._dirty()

    def index(self, which="end"):
        return len(self._items) - 1

    def type(self, i):
        try:
            return self._items[int(i)]["kind"]
        except Exception:
            return None

    def entrycget(self, i, opt):
        try:
            it = self._items[int(i)]
        except Exception:
            return None
        if opt == "label":
            return it.get("label", "")
        return it.get(opt)

    def labels(self):
        return [it.get("label", "") for it in self._items
                if it["kind"] != "separator"]

    def menu_at(self, i):
        try:
            return self._items[int(i)].get("menu")
        except Exception:
            return None

    def set_entry(self, i, **kw):
        """改某一项的文字/状态（菜单常驻复用后，动态内容走这里而不是重建）。"""
        try:
            it = self._items[int(i)]
        except Exception:
            return
        changed = False
        if "label" in kw and kw["label"] != it.get("label"):
            it["label"] = kw["label"]
            changed = True
        if "state" in kw and kw["state"] != it.get("state"):
            it["state"] = kw["state"]
            changed = True
        if "accel" in kw and kw["accel"] != it.get("accel"):
            it["accel"] = kw["accel"]
            changed = True
        if changed:
            self._dirty()

    # ---------- 尺寸 ----------
    def _checked(self, it):
        k = it["kind"]
        if k == "radiobutton":
            try:
                return it["variable"].get() == it["value"]
            except Exception:
                return False
        if k == "checkbutton":
            try:
                return bool(it["variable"].get())
            except Exception:
                return False
        return False

    def _metrics(self):
        if self._metrics_cache is not None:
            return self._metrics_cache
        has_check = any(it["kind"] in ("radiobutton", "checkbutton")
                        for it in self._items)
        has_sub = any(it["kind"] == "cascade" for it in self._items)
        w = 150
        for it in self._items:
            if it["kind"] == "separator":
                continue
            tw = self._f.measure(it.get("label", ""))
            aw = self._fa.measure(it.get("accel") or "")
            w = max(w, tw + aw + (self.PAD_X * 2) + 26)
        w += (self.CHECK_W if has_check else 0) + (self.ARROW_W if has_sub else 0)
        h = self.PAD_Y * 2 + sum(
            self.SEP_H if it["kind"] == "separator" else self.ITEM_H
            for it in self._items)
        self._metrics_cache = (int(w), int(h), has_check)
        return self._metrics_cache

    def _rows(self):
        """(起始 y, 高) 逐项。"""
        if self._rows_cache is None:
            y = self.PAD_Y
            out = []
            for it in self._items:
                hh = self.SEP_H if it["kind"] == "separator" else self.ITEM_H
                out.append((y, hh))
                y += hh
            self._rows_cache = out
        return self._rows_cache

    # ---------- 窗口（每个菜单只建一次） ----------
    def _ensure_window(self):
        if self._win is not None:
            try:
                if self._win.winfo_exists():
                    return self._win, self._cv
            except Exception:
                pass
            self._win = self._cv = None
        top = tk.Toplevel(self.master)
        top.withdraw()
        # Tk 的 Toplevel 默认继承应用标题（也叫「顺手」），而按标题找主窗口的
        # 逻辑会命中 topmost 的菜单窗口——清掉标题，断掉这条路。
        try:
            top.title("")
        except Exception:
            pass
        top.overrideredirect(True)
        try:
            top.attributes("-topmost", True)
        except Exception:
            pass
        top.configure(bg=_MAGIC)
        cv = tk.Canvas(top, bg=_MAGIC, highlightthickness=0, bd=0)
        cv.pack()
        top.bind("<Escape>", lambda e: self.close())
        top.bind("<Button-1>", self._outside)
        top.bind("<Map>", self._on_map, add="+")
        cv.bind("<Motion>", self._motion)
        cv.bind("<ButtonRelease-1>", self._click)
        cv.bind("<Leave>", self._leave)
        self._win, self._cv = top, cv
        self._cv_w = self._cv_h = 0
        self._keyed = False
        no_taskbar(top)          # 绝不进任务栏
        if self in MacMenu._live:
            MacMenu._live.remove(self)
        MacMenu._live.append(self)
        return top, cv

    def _on_map(self, _=None):
        """兜底：不在「正在弹出」状态下的任何映射，立刻藏回去。

        菜单窗口是独立顶层窗口，一旦被别的代码（窗口恢复、SetWindowPos、
        按标题找窗口后 ShowWindow……）弄成可见，它就会带着上一次的画布内容
        挂在桌面上——用户看到的就是「软件一打开就自动挂着一份菜单」。
        这条钩子让那种映射活不过一帧，不管是谁干的。
        """
        if self._want and self in MacMenu._open_chain:
            return
        try:
            self._win.withdraw()
        except Exception:
            pass

    def _dispose(self):
        """真正销毁窗口（LRU 回收 / destroy 时用）。"""
        win, self._win, self._cv = self._win, None, None
        self._top = None
        self._want = False
        self._photo = None
        self._hl = None
        self._row_items = []
        self._cv_w = self._cv_h = 0
        self._keyed = False
        if self in MacMenu._live:
            MacMenu._live.remove(self)
        if win is not None:
            try:
                win.destroy()
            except Exception:
                pass

    @classmethod
    def _trim(cls):
        """闲置窗口超过上限就回收最旧的（正在打开的一律跳过）。"""
        for m in list(cls._live):
            if len(cls._live) <= cls.MAX_IDLE:
                break
            if m._top is not None or m in cls._open_chain:
                continue
            m._dispose()

    # ---------- 弹出 ----------
    def _paint_bg(self, w, h):
        """按尺寸铺一张圆角底图（尺寸没变就跳过）。"""
        cv = self._cv
        if cv is None or (w, h) == (self._cv_w, self._cv_h):
            return
        cv.configure(width=w, height=h)
        cv.delete("all")
        photo = _rounded_bg(w, h, self.RADIUS, C["white"], C["menu_border"],
                            owner=self.master.tk)
        if photo is not None:
            cv.create_image(0, 0, image=photo, anchor="nw")
            self._photo = photo
        else:
            self._photo = None
            round_rect(cv, 1, 1, w - 1, h - 1, self.RADIUS,
                       fill=C["white"], outline=C["menu_border"])
        self._cv_w, self._cv_h = w, h

    def prewarm(self):
        """提前把窗口和圆角底图建好（保持隐藏），第一次点开菜单就不卡。"""
        if not self._items:
            return
        try:
            w, h, _ = self._metrics()
            self._ensure_window()
            self._paint_bg(w, h)
        except Exception:
            pass

    def tk_popup(self, x, y, entry=None):
        self.popup(x, y)

    def popup(self, x, y, anchor=None):
        """在 (x, y) 弹出；anchor 是判定「在哪块屏」的参考点（默认就是 x,y）。

        菜单始终夹在参考点所在那块显示器的可用区域里（不含任务栏），
        多屏、负坐标副屏都不会跑到另一块屏上。
        """
        self._close_siblings()
        if callable(self.postcommand):
            try:
                self.postcommand()
            except Exception:
                pass
        if not self._items:
            return
        w, h, has_check = self._metrics()
        ax, ay = anchor if anchor is not None else (x, y)
        left, top, right, bottom = _screen_area(ax, ay)
        x = max(left, min(int(x), right - w))
        y = max(top, min(int(y), bottom - h))

        top, _cv = self._ensure_window()
        self._paint_bg(w, h)

        self._top = top
        self._hover = -1
        # 上一轮可能留下「已关闭的子菜单」引用（close_all 的清理顺序问题），
        # 不清掉的话 _schedule_sub 会以为它开着，从此再也不弹子菜单。
        self._sub = None
        self._sub_index = -1
        self._sub_pending = -1
        self._draw(w, h, has_check)

        top.geometry("%dx%d+%d+%d" % (w, h, x, y))
        # 先置位、先入链，再 deiconify：<Map> 守卫按这两个条件判断，
        # 顺序反了会在弹出瞬间被自己藏回去。
        self._want = True
        if self not in MacMenu._open_chain:
            MacMenu._open_chain.append(self)
        top.deiconify()
        top.update_idletasks()
        # 记下真实屏幕坐标：跟手判定只做整数比较，不再每次去问 Tk
        try:
            self._rx, self._ry = top.winfo_rootx(), top.winfo_rooty()
        except Exception:
            self._rx, self._ry = x, y
        if not self._keyed:
            # 色键必须等窗口真正显示出来再设，否则不生效（圆角会露出洋红）
            try:
                top.wm_attributes("-transparentcolor", _MAGIC)
            except Exception:
                top.configure(bg=C["white"])
                self._cv.configure(bg=C["white"])
            self._keyed = True
        try:
            top.lift()
        except Exception:
            pass
        try:
            top.grab_set()
        except Exception:
            pass
        # 故意不抢焦点：Windows 每次切换焦点要 50-70ms（IME 框架跟着换），
        # 菜单一弹就顿一下。Esc 由主窗口 / 标注器 / 白板的绑定统一处理。
        MacMenu._start_watch()
        return self

    # ---------- 绘制 ----------
    def _draw(self, w, h, has_check):
        cv = self._cv
        if cv is None:
            return
        cv.delete("item")
        self._row_items = []
        for i, (it, (y, hh)) in enumerate(zip(self._items, self._rows())):
            if it["kind"] == "separator":
                cv.create_line(self.PAD_X, y + hh // 2, w - self.PAD_X,
                               y + hh // 2, fill=C["border"], tags="item")
                self._row_items.append({})
                continue
            d = {}
            x = self.PAD_X
            if has_check:
                if self._checked(it):
                    d["check"] = cv.create_text(
                        x + 6, y + hh / 2, text=ICONS["check"], font=self._fi,
                        fill=C["accent"], tags="item")
                x += self.CHECK_W
            disabled = it.get("state") == "disabled"
            fg = C["faint"] if disabled else C["text"]
            d["label"] = cv.create_text(x, y + hh / 2, text=it.get("label", ""),
                                        font=self._f, fill=fg, anchor="w",
                                        tags="item")
            if it.get("accel"):
                d["accel"] = cv.create_text(
                    w - self.PAD_X - (self.ARROW_W
                                      if it["kind"] == "cascade" else 0),
                    y + hh / 2, text=it["accel"], font=self._fa,
                    fill=C["faint"], anchor="e", tags="item")
            if it["kind"] == "cascade":
                d["arrow"] = cv.create_text(w - self.PAD_X, y + hh / 2,
                                            text="▸", font=self._fa, fill=fg,
                                            anchor="e", tags="item")
            self._row_items.append(d)
        # 常驻高亮块：hover 只改坐标，不重建
        self._hl = cv.create_polygon(round_pts(0, 0, 0, 0, 6), smooth=True,
                                     fill=C["accent"], outline="",
                                     state="hidden")
        try:
            cv.tag_lower(self._hl, "item")     # 压到文字下面、底图上面
        except Exception:
            pass

    def _paint_row(self, i):
        if not (0 <= i < len(self._row_items)):
            return
        d = self._row_items[i]
        if not d:
            return
        cv = self._cv
        it = self._items[i]
        on = (i == self._hover)
        disabled = it.get("state") == "disabled"
        fg = C["on_accent"] if on else (C["faint"] if disabled else C["text"])
        cv.itemconfigure(d["label"], fill=fg)
        if d.get("check"):
            cv.itemconfigure(d["check"], fill=C["on_accent"] if on else C["accent"])
        if d.get("accel"):
            cv.itemconfigure(d["accel"], fill=C["on_accent"] if on else C["faint"])
        if d.get("arrow"):
            cv.itemconfigure(d["arrow"], fill=fg)

    def _set_hover(self, i):
        old = self._hover
        self._hover = i
        cv = self._cv
        if cv is None or self._hl is None:
            return
        if 0 <= i < len(self._items) and self._items[i]["kind"] != "separator":
            y, hh = self._rows()[i]
            try:
                cv.coords(self._hl, *round_pts(4, y + 1, self._cv_w - 4,
                                               y + hh - 1, 6))
                cv.itemconfigure(self._hl, state="normal")
            except Exception:
                pass
        else:
            try:
                cv.itemconfigure(self._hl, state="hidden")
            except Exception:
                pass
        if old != i:
            self._paint_row(old)
        self._paint_row(i)

    def _hit(self, y):
        for i, (yy, hh) in enumerate(self._rows()):
            if yy <= y < yy + hh:
                return i
        return -1

    # ---------- 悬停 / 子菜单 ----------
    def _contains(self, px, py):
        if self._top is None or not self._cv_w:
            return False
        return (self._rx <= px < self._rx + self._cv_w and
                self._ry <= py < self._ry + self._cv_h)

    def _motion(self, e):
        self._hover_at(e.x_root, e.y_root)

    def _hover_at(self, px, py):
        """按屏幕坐标更新高亮并决定子菜单开合。

        为什么不用 e.y：菜单一弹出就会 grab_set()，子菜单一开，指针事件全被
        它截走，父菜单从此收不到 <Motion>——鼠标继续往下滑时高亮卡在原项、
        上面的子菜单也不消失，就是 v2.6 的病根。改成由 _watch_tick 按屏幕
        坐标统一分发：谁在鼠标底下，谁负责高亮。
        """
        i = self._hit(py - self._ry)
        if 0 <= i < len(self._items) and self._items[i]["kind"] == "separator":
            i = -1
        if i != self._hover:
            self._set_hover(i)
        it = self._items[i] if 0 <= i < len(self._items) else None
        if it is not None and it["kind"] == "cascade":
            self._schedule_sub(i)
        else:
            self._cancel_sub()

    def _schedule_sub(self, i):
        """延时弹子菜单：已开的旧子菜单先留着，等新的真要弹时再换，不闪。"""
        if (self._sub is not None and self._sub_index == i
                and self._sub._top is not None):
            return                  # 这一项的子菜单确实开着，别重置计时器
        if self._sub_job is not None and self._sub_pending == i:
            return                  # 已经在等这一项，别把计时器重置了
        self._cancel_job()
        self._sub_pending = i
        self._sub_job = self.master.after(
            self.SUB_DELAY, lambda: self._open_sub(i, self._rows()[i][0]))

    def _sub_origin(self, w, h, item_y):
        """子菜单落点：默认贴父菜单右缘；右边放不下就翻到左边。

        竖直方向优先与父项顶部对齐，底部超出屏幕时上移（最多顶到屏幕底），
        保证父菜单和子菜单都完整可见、互不覆盖（只压 4px 边）。

        三级子菜单（主菜单 → 外观 → 界面风格）还要避开祖父菜单：窗口贴屏幕
        右边时，外观翻到主菜单左侧，界面风格若再往右放就会盖住主菜单，
        所以优先选不压住任何祖先的一侧。
        """
        overlap = 4
        left, top, right, bottom = _screen_area(
            self._rx + self._cv_w // 2, self._ry + item_y + 10)
        x_right = self._rx + self._cv_w - overlap
        x_left = self._rx - w + overlap
        y = self._ry + item_y
        if y + h > bottom:
            y = bottom - h
        if y < top:
            y = top
        y = int(y)

        def hits_ancestor(x):
            p = self.parent
            while p is not None:
                if p._top is not None:
                    ax, ay, aw, ah = p._rx, p._ry, p._cv_w, p._cv_h
                    if (x < ax + aw - overlap and x + w > ax + overlap
                            and y < ay + ah and y + h > ay):
                        return True
                p = p.parent
            return False

        fit_r = x_right + w <= right
        fit_l = x_left >= left
        if fit_r and not hits_ancestor(x_right):
            x = x_right
        elif fit_l and not hits_ancestor(x_left):
            x = x_left
        elif fit_r:
            x = x_right
        elif fit_l:
            x = x_left
        else:
            # 两侧都放不下（屏幕太窄）：选空间大的一侧，夹回屏内
            room_r = right - (self._rx + self._cv_w)
            room_l = self._rx - left
            x = x_right if room_r >= room_l else x_left
            x = max(left, min(x, right - w))
        return int(x), y

    def _open_sub(self, i, y):
        self._sub_job = None
        self._sub_pending = -1
        sub = self._items[i].get("menu")
        if sub is None:
            return
        old = self._sub
        if old is not None and old is not sub:
            self._sub = None
            self._sub_index = -1
            try:
                old.close()         # 换项时才收旧的，避免一开一关闪两下
            except Exception:
                pass
        sub.parent = self
        self._sub_index = i
        self._sub = sub
        # 贴着父菜单边缘弹出；靠近屏幕边缘时自动翻到另一侧
        try:
            sw_, sh_, _ = sub._metrics()
            px, py = self._sub_origin(sw_, sh_, y)
        except Exception:
            px, py = self._rx + self._cv_w - 4, self._ry + y
        sub.popup(px, py, anchor=(self._rx + 8, self._ry + 8))

    def _cancel_job(self):
        if self._sub_job:
            try:
                self.master.after_cancel(self._sub_job)
            except Exception:
                pass
            self._sub_job = None
        self._sub_pending = -1

    def _cancel_sub(self):
        self._cancel_job()
        if self._sub is not None:
            sub, self._sub = self._sub, None
            self._sub_index = -1
            try:
                sub.close()
            except Exception:
                pass

    def _leave(self, _=None):
        if self._sub is None and self._hover != -1:
            self._set_hover(-1)

    def _outside(self, e):
        """点到菜单外面就收掉整条链（靠 grab 才收得到）。"""
        if MacMenu._deepest_at(e.x_root, e.y_root) is None:
            MacMenu.close_all()

    def _click(self, e):
        px, py = e.x_root, e.y_root
        if not self._contains(px, py):
            # grab 让点击落在最上层菜单上：按坐标转交给真正被点的那一个
            tgt = MacMenu._deepest_at(px, py)
            if tgt is not None and tgt is not self:
                tgt._click_at(px, py)
            return
        self._click_at(px, py)

    def _click_at(self, px, py):
        i = self._hit(py - self._ry)
        if i < 0:
            return
        it = self._items[i]
        if it["kind"] == "separator" or it.get("state") == "disabled":
            return
        if it["kind"] == "cascade":
            self._open_sub(i, self._rows()[i][0])
            return
        if it["kind"] in ("radiobutton", "checkbutton") and it.get("variable"):
            try:
                it["variable"].set(it.get("value", True))
            except Exception:
                pass
        cmd = it.get("command")
        self.close()
        if cmd:
            try:
                cmd()
            except Exception:
                pass

    def _close_siblings(self):
        """关掉不相干的菜单，但保留自己的祖先链（否则子菜单一弹父菜单就没了）。"""
        for m in list(MacMenu._open_chain):
            p, keep = self, False
            while p is not None:
                if p is m:
                    keep = True
                    break
                p = p.parent
            if not keep:
                m.close()

    # ---------- 看门狗：别让菜单赖在桌面上 ----------
    @classmethod
    def any_open(cls):
        return bool(cls._open_chain)

    @classmethod
    def _prune(cls):
        """摘掉「还在链上、但已经不可见」的幽灵成员。

        子菜单被收起、父菜单被外部隐藏之后，链里可能残留 _top 为 None 的成员：
        看门狗会一直以为还有菜单开着（定时器不停、孤儿判定误伤、Esc 收不掉），
        最后表现为「菜单关不干净」。
        """
        for m in list(cls._open_chain):
            if m._top is None:
                try:
                    cls._open_chain.remove(m)
                except ValueError:
                    pass
        return cls._open_chain

    @classmethod
    def _deepest_at(cls, px, py):
        """屏幕坐标落在哪一层菜单上（返回最深的那层）。"""
        hit = None
        for m in cls._open_chain:
            if m._contains(px, py):
                hit = m
        return hit

    @classmethod
    def _start_watch(cls):
        if cls._watch_job is not None or not cls._open_chain:
            return
        cls._watch_n = 0
        cls._away_n = 0
        cls._fg_bad = 0
        # 记下基线：把「点开菜单的那一下」吃掉，否则菜单刚弹就自己关了
        try:
            cls._btn_down = (cls._btn_hook() if cls._btn_hook
                             else mouse_buttons())[0]
        except Exception:
            cls._btn_down = 0
        cls._watch_px = cls._watch_py = -1
        try:
            cls._watch_master = cls._open_chain[0].master
            cls._watch_job = cls._watch_master.after(cls.TICK_MS, cls._watch_tick)
        except Exception:
            cls._watch_job = None

    @classmethod
    def _stop_watch(cls):
        if cls._watch_job is not None and cls._watch_master is not None:
            try:
                cls._watch_master.after_cancel(cls._watch_job)
            except Exception:
                pass
        cls._watch_job = None
        cls._watch_master = None

    @classmethod
    def close_all(cls):
        """关掉所有打开的菜单（主窗口最小化 / 隐藏 / 退出时调用）。"""
        for m in list(cls._open_chain):
            try:
                m.close()
            except Exception:
                pass
        cls._open_chain = []
        cls._stop_watch()

    @classmethod
    def _still_wanted(cls, chain=None):
        """菜单链还该不该活着。

        三条否决：主窗口被收起 / 前台换成了别的程序 / 父菜单已经关了——
        最后一种会让子菜单变成孤儿，一直 topmost 赖在桌面上。

        注意用**实时**的开链，不能用调用方传进来的快照：同一拍里鼠标从
        「有子菜单的项」滑到普通项时子菜单已经关了，快照里它还是 _top=None，
        会被误判成孤儿，把整条菜单连带收掉（用户看到的就是「菜单自己没了」）。
        """
        me = os.getpid()
        live = list(cls._open_chain)
        if not live:
            return True
        for m in live:
            try:
                r = m.master.winfo_toplevel()
                if r.state() in ("iconic", "withdrawn") or not r.winfo_viewable():
                    return False
                p = m.parent
                if p is not None and (p._top is None or p._sub is not m):
                    return False
            except Exception:
                return False
        fg = cls._fg_probe() if cls._fg_probe is not None else foreground_pid()
        if fg and fg != me:
            cls._fg_bad += 1
            if cls._fg_bad >= 2:        # 连续两拍（≈280ms）都不是自己
                return False
        else:
            cls._fg_bad = 0
        return True

    @classmethod
    def _watch_tick(cls):
        """菜单打开期间唯一的定时器：跟手高亮 + 收起兜底。

        一拍（28ms）干三件事，任何一件出事都不许把定时器弄死——定时器一死，
        菜单就永久赖在桌面上（v2.7 之前就踩过这个坑）。
        """
        cls._watch_job = None
        chain = list(cls._prune())
        if not chain:
            cls._stop_watch()
            return
        root = chain[0].master
        try:
            if cls._tick_once(chain):
                return                  # 已经整链收掉了
        except Exception:
            pass                        # 一拍出错不能让定时器断
        if not cls._open_chain:
            return
        try:
            cls._watch_job = root.after(cls.TICK_MS, cls._watch_tick)
        except Exception:
            cls._watch_job = None

    @classmethod
    def _tick_once(cls, chain):
        """跑一拍，返回 True 表示已经把整条链收掉。"""
        root = chain[0].master
        try:
            if cls._pointer_hook is not None:
                px, py = cls._pointer_hook()
            else:
                px, py = root.winfo_pointerxy()
        except Exception:
            px = py = -1

        # ① 全局鼠标按下：点在任何非菜单区域就整链收掉。
        #    这是「点外面关菜单」唯一靠得住的办法——Tk 的 grab 收不到别的程序上的点击。
        try:
            down, clicked = (cls._btn_hook() if cls._btn_hook
                             else mouse_buttons())
        except Exception:
            down = clicked = 0
        pressed = (down & ~cls._btn_down) | clicked
        cls._btn_down = down
        if pressed:
            hit = cls._deepest_at(px, py)
            if hit is None:
                cls.close_all()         # 点在菜单外面 → 整链收掉
                return True
            # 点在菜单里，但 grab 在最上层那层身上：Tk 会把这一下丢掉，
            # 松手时被点的那层就收不到事件。把 grab 交还给被点的那层。
            try:
                if str(root.grab_current() or "") != str(hit._win):
                    hit._top.grab_set()
            except Exception:
                pass

        # ② 跟手：谁在鼠标底下，谁负责高亮和子菜单
        moved = (px != cls._watch_px or py != cls._watch_py)
        if moved:
            cls._watch_px, cls._watch_py = px, py
        m = cls._deepest_at(px, py)
        if m is not None:
            cls._away_n = 0
            if moved:
                try:
                    m._hover_at(px, py)
                except Exception:
                    pass
        else:
            cls._away_n += 1
            if cls._away_n == 1:        # 一离开就清高亮
                for mm in chain:
                    if mm._hover != -1:
                        mm._set_hover(-1)
            elif cls._away_n == 5:      # 约 140ms 后才收子菜单，擦边不闪
                for mm in chain:
                    if mm._sub is not None:
                        mm._cancel_sub()

        # ③ 兜底：主窗口没了 / 切了程序 / 子菜单成孤儿（约 140ms 一次）
        cls._watch_n += 1
        if cls._watch_n % 5 == 0 and not cls._still_wanted():
            cls.close_all()
            return True
        return False

    def close(self):
        if self in MacMenu._open_chain:
            MacMenu._open_chain.remove(self)
        self._cancel_sub()
        self._want = False          # 先撤「应该可见」，守卫就不会再放它出来
        top = self._top
        self._top = None
        if top is not None:
            try:
                top.grab_release()
            except Exception:
                pass
            try:
                top.withdraw()
            except Exception:
                pass
        if callable(self.on_close):
            try:
                self.on_close()
            except Exception:
                pass
        p = self.parent
        if p is not None and p._sub is self:
            # 无条件清引用：close_all 会先把父菜单踢出链再关子菜单，
            # 那时若还要求「父菜单在链上」，就会留下一个已关闭子菜单的引用。
            p._sub = None
            p._sub_index = -1
            p._sub_pending = -1
            if p in MacMenu._open_chain and p._top is not None:
                try:
                    p._top.grab_set()      # 子菜单收起后把 grab 还给父菜单
                except Exception:
                    pass
        if not MacMenu._open_chain:
            MacMenu._stop_watch()
        MacMenu._trim()

    def destroy(self):
        self.close()
        self._dispose()


class MenuBar(tk.Canvas):
    """自绘菜单栏（macOS 那种一排小字），点开对应 MacMenu。"""

    def __init__(self, master, bg=None, height=30, font_size=10):
        super().__init__(master, height=height, bg=bg or C["bg"],
                         highlightthickness=0, bd=0)
        self._h = height
        self._f = tkfont.Font(family=UI_FONT, size=font_size)
        self._items = []          # [label, menu, x, w]
        self._hover = -1
        self._open = -1
        self.bind("<Motion>", self._motion)
        self.bind("<Leave>", self._leave)
        self.bind("<Button-1>", self._click)

    def add_menu(self, label, menu):
        menu.on_close = lambda: self._closed()
        self._items.append([label, menu, 0, 0])
        self._layout()

    def _layout(self):
        x = 6
        for it in self._items:
            w = self._f.measure(it[0]) + 20
            it[2], it[3] = x, w
            x += w
        self.configure(width=x + 6)
        self._draw()

    def _draw(self):
        self.delete("all")
        for i, (label, _m, x, w) in enumerate(self._items):
            if i == self._open:
                round_rect(self, x, 3, x + w, self._h - 3, 6,
                           fill=C["accent"], outline="")
                fg = C["white"]
            elif i == self._hover:
                round_rect(self, x, 3, x + w, self._h - 3, 6,
                           fill=C["hover"], outline="")
                fg = C["text"]
            else:
                fg = C["text"]
            self.create_text(x + w / 2, self._h / 2, text=label,
                             font=self._f, fill=fg)

    def _index_at(self, x):
        for i, (_l, _m, xx, w) in enumerate(self._items):
            if xx <= x <= xx + w:
                return i
        return -1

    def _motion(self, e):
        i = self._index_at(e.x)
        if i != self._hover:
            self._hover = i
            self._draw()

    def _leave(self, _=None):
        if self._hover != -1:
            self._hover = -1
            self._draw()

    def _click(self, e):
        i = self._index_at(e.x)
        if i >= 0:
            self.invoke(i)

    def invoke(self, i):
        if not (0 <= i < len(self._items)):
            return
        label, menu, x, w = self._items[i]
        self._open = i
        self._draw()
        menu.popup(self.winfo_rootx() + x, self.winfo_rooty() + self._h,
                   anchor=(self.winfo_rootx() + 4, self.winfo_rooty() + 4))

    def _closed(self):
        self._open = -1
        self._draw()

    # 测试 / 程序接口
    def labels(self):
        return [it[0] for it in self._items]

    def menu_at(self, i):
        try:
            return self._items[i][1]
        except Exception:
            return None


class DropButton(tk.Canvas):
    """胶囊按钮 + 下拉箭头：点一下弹出菜单，把同类选项收进一个入口。

    参照 Windows 资源管理器的「下拉式工具按钮」：外观与 PillButton 一致，
    右侧多一个 ▾，点击时由 build_menu() 现做一份 tk.Menu 弹出。
    """

    def __init__(self, master, text, build_menu=None, command=None, width=None,
                 height=28, bg=None, fg=None, font_size=9, radius=14,
                 swatch=None, tip=None):
        bg = bg or C["panel"]
        self._bg = bg
        self._fill = C["bg"]
        self._hover = C["hover"]
        self._build = build_menu
        self._cmd = command
        self._menu_ref = None
        self._swatch = swatch
        self._font = tkfont.Font(family=UI_FONT, size=font_size)
        self._radius = radius
        self._min_w = int(width or 0)
        self._x0 = 10 + (19 if swatch else 0)
        self._arrow = None
        w = max(self._min_w, self._natural_width(text))
        super().__init__(master, width=w, height=height, bg=bg,
                         highlightthickness=0, bd=0, cursor="hand2")
        self._cw, self._ch = w, height
        self._rect = round_rect(self, 1, 1, w - 1, height - 1, radius,
                                fill=self._fill, outline=C["border2"])
        x = 10
        self._sw = None
        if swatch:
            self._sw = self.create_rectangle(x, height / 2 - 6, x + 12,
                                             height / 2 + 6, fill=swatch,
                                             outline=C["border2"])
            x += 19
        self._label = self.create_text(x, height / 2, text=text, anchor="w",
                                       font=(UI_FONT, font_size),
                                       fill=fg or C["text"])
        self._arrow = self.create_text(w - 9, height / 2, text="▾", anchor="e",
                                       font=(UI_FONT, font_size - 1),
                                       fill=C["subtle"])
        self.bind("<Enter>", lambda e: self.itemconfigure(self._rect,
                                                          fill=self._hover))
        self.bind("<Leave>", lambda e: self.itemconfigure(self._rect,
                                                          fill=self._fill))
        self.bind("<Button-1>", lambda e: self.itemconfigure(self._rect,
                                                             fill=C["sel"]))
        self.bind("<ButtonRelease-1>", self._release)
        if tip:
            Tooltip(self, tip)

    def _natural_width(self, text):
        """左侧图标/内边距 + 文字宽 + 与箭头之间的空隙 + 箭头区，文字不再被裁。"""
        return self._x0 + self._font.measure(text) + 26

    def _resize(self, w):
        if w == self._cw:
            return
        self._cw = w
        self.configure(width=w)
        try:
            self.delete(self._rect)
            self._rect = round_rect(self, 1, 1, w - 1, self._ch - 1,
                                    self._radius, fill=self._fill,
                                    outline=C["border2"])
            self.tag_lower(self._rect)
            self.coords(self._arrow, w - 9, self._ch / 2)
        except Exception:
            pass

    def set_text(self, text, swatch=None):
        self.itemconfigure(self._label, text=text)
        if swatch and self._sw is not None:
            self.itemconfigure(self._sw, fill=swatch)
        self._resize(max(self._min_w, self._natural_width(text)))

    def _release(self, _=None):
        self.itemconfigure(self._rect, fill=self._hover)
        if self._build is None:
            if self._cmd:
                self._cmd()
            return
        try:
            m = self._build()
        except Exception:
            return
        if m is None:
            return
        self._menu_ref = m          # 必须留引用，否则菜单会被回收
        # Windows 下 tk_popup 会自己跑消息循环直到菜单被关掉；
        # 这里不要紧跟 grab_release()，否则菜单可能还没显示就被撤下。
        m.tk_popup(self.winfo_rootx(), self.winfo_rooty() + self._ch + 2)


class ToggleSwitch(tk.Canvas):
    def __init__(self, master, value=True, command=None, bg=None, width=36, height=20):
        super().__init__(master, width=width, height=height, bg=bg or C["bg"],
                         highlightthickness=0, bd=0, cursor="hand2")
        self._cw, self._ch = width, height
        self._value = bool(value)
        self._command = command
        self._track = round_rect(self, 1, 2, width - 1, height - 2, (height - 4) / 2,
                                 fill=C["accent"] if value else C["switch_off"], outline="")
        r = (height - 6) / 2
        cx = (width - r - 4) if value else (r + 4)
        self._knob = self.create_oval(cx - r, height / 2 - r, cx + r, height / 2 + r,
                                      fill=C["on_accent"], outline="")
        self.bind("<Button-1>", self._toggle)

    def _toggle(self, _=None):
        self._value = not self._value
        self._paint()
        if self._command:
            self._command(self._value)

    def _paint(self):
        r = (self._ch - 6) / 2
        cx = (self._cw - r - 4) if self._value else (r + 4)
        self.itemconfigure(self._track,
                           fill=C["accent"] if self._value else C["switch_off"])
        self.coords(self._knob, cx - r, self._ch / 2 - r, cx + r, self._ch / 2 + r)

    def get(self):
        return self._value

    def set(self, on, notify=False):
        self._value = bool(on)
        self._paint()
        if notify and self._command:
            self._command(self._value)


class ThinScrollbar(ttk.Scrollbar):
    """细窄滚动条（依赖 clam 主题下的自定义 layout）。"""

    def __init__(self, master, orient="vertical", command=None, bg=None):
        style = "Thin.Vertical.TScrollbar" if orient == "vertical" else "Thin.Horizontal.TScrollbar"
        super().__init__(master, orient=orient, style=style, command=command)


def setup_ttk(root):
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass
    style.layout("Thin.Vertical.TScrollbar", [
        ("Vertical.Scrollbar.trough", {
            "children": [("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})],
            "sticky": "ns",
        })
    ])
    style.configure("Thin.Vertical.TScrollbar",
                    troughcolor=C["panel"], background=C["scroll"],
                    bordercolor=C["panel"], lightcolor=C["scroll"],
                    darkcolor=C["scroll"], relief="flat", arrowsize=0, width=9)
    style.map("Thin.Vertical.TScrollbar",
              background=[("active", C["scroll_active"])])
    style.layout("Thin.Horizontal.TScrollbar", [
        ("Horizontal.Scrollbar.trough", {
            "children": [("Horizontal.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})],
            "sticky": "ew",
        })
    ])
    style.configure("Thin.Horizontal.TScrollbar",
                    troughcolor=C["bg"], background=C["scroll"],
                    bordercolor=C["bg"], lightcolor=C["scroll"],
                    darkcolor=C["scroll"], relief="flat", arrowsize=0)
    return style


class ScrollFrame(tk.Frame):
    """竖向滚动容器：canvas + inner frame，鼠标滚轮可用。"""

    def __init__(self, master, bg=None):
        bg = bg or C["panel"]
        super().__init__(master, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.vsb = ThinScrollbar(self, "vertical", command=self.canvas.yview, bg=bg)
        self.canvas.configure(yscrollcommand=self._on_scroll)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.vsb.pack(side="right", fill="y")
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", self._on_inner)
        self.canvas.bind("<Configure>", self._on_canvas)
        self.canvas.bind("<MouseWheel>", self._on_wheel)
        self.bind("<MouseWheel>", self._on_wheel)

    def bind_wheel_tree(self, widget=None):
        """给内部所有子控件绑定滚轮（避免用 bind_all 影响全局）。"""
        w = widget or self.inner
        try:
            w.bind("<MouseWheel>", self._on_wheel)
        except Exception:
            pass
        for ch in w.winfo_children():
            self.bind_wheel_tree(ch)

    def _on_inner(self, _=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas(self, event):
        self.canvas.itemconfigure(self._win, width=event.width)

    def _on_scroll(self, first, last):
        try:
            self.vsb.set(first, last)
        except Exception:
            return
        # 内容不足时隐藏滚动条
        if float(first) <= 0.0 and float(last) >= 1.0:
            if self.vsb.winfo_ismapped():
                self.vsb.pack_forget()
        else:
            if not self.vsb.winfo_ismapped():
                self.vsb.pack(side="right", fill="y")

    def _on_wheel(self, event):
        try:
            if self.canvas.winfo_height() >= self.inner.winfo_height():
                return "break"
            self.canvas.yview_scroll(int(-event.delta / 120), "units")
        except Exception:
            pass
        return "break"

    def clear(self):
        for w in self.inner.winfo_children():
            w.destroy()

    def scroll_top(self):
        self.canvas.yview_moveto(0)


class Toast:
    """轻量浮层提示。"""

    def __init__(self, master):
        self.master = master
        self.frame = None
        self._after = None

    def show(self, text, ms=1500):
        self._destroy()
        f = tkfont.Font(family=UI_FONT, size=10)
        w = f.measure(text) + 34
        h = 30
        c = tk.Canvas(self.master, width=w, height=h, bg=C["bg"],
                      highlightthickness=0, bd=0)
        round_rect(c, 0, 0, w - 1, h - 1, h / 2, fill=C["hud"], outline="")
        c.create_text(w / 2, h / 2, text=text, fill=C["hud_fg"], font=f)
        c.place(relx=0.5, rely=0.92, anchor="s")
        self.frame = c
        self._after = self.master.after(ms, self._destroy)

    def _destroy(self):
        if self._after:
            try:
                self.master.after_cancel(self._after)
            except Exception:
                pass
            self._after = None
        if self.frame:
            try:
                self.frame.destroy()
            except Exception:
                pass
            self.frame = None
