# -*- coding: utf-8 -*-
"""
截图标注编辑器

界面参照 Windows 资源管理器组织：
    菜单栏（文件 / 编辑 / 视图 / 工具 / 帮助）
    + 一行下拉式工具栏（工具 ▾ · 颜色 ▾ · 线宽 ▾ · 字号 ▾ · 撤销 重做 · 旋转 ▾）
    + 画布
    + 状态栏（尺寸 / 当前工具 / 标注条数 / 可撤销步数）
同类型选项（颜色、线宽、字号）都收进下拉菜单，工具栏不再平铺两行。

- 工具：选择 / 矩形 / 椭圆 / 箭头 / 直线 / 画笔 / 高亮 / 文字 / 马赛克（按 1–9 切换）
- 撤销 / 重做：栈式多步（默认 30 步），Ctrl+Z / Ctrl+Y，菜单里实时显示剩余步数
- 整图旋转：左转 90° / 右转 90° / 180°，旋转本身也可撤销
- 右键菜单：复制、粘贴图片、保存、另存为、旋转、贴图、撤销 / 重做
- 另存为支持 PNG / JPEG / WEBP / BMP / GIF，尺寸可选（默认 1024×1024）
- 粘贴的图片可拖动摆放，方便两张图拼一起

画布上画的是「预览」，导出时用同一份模型在 PIL 上重画一遍，
所以预览与成品一致，且导出永远是原图分辨率。
"""
from i18n import tr as _T
import math
import os
import tkinter as tk
from tkinter import colorchooser

from PIL import Image, ImageDraw, ImageFont

import screenshot as S
import winapi

import about
import meta
from saveas import SaveAsDialog
from widgets import C, UI_FONT, DropButton, MacMenu, MenuBar, PillButton

TOOLS = [
    ("select", "选择"),
    ("rect", "矩形"),
    ("ellipse", "椭圆"),
    ("arrow", "箭头"),
    ("line", "直线"),
    ("pen", "画笔"),
    ("highlight", "高亮"),
    ("text", "文字"),
    ("mosaic", "马赛克"),
]
TOOL_NAME = dict(TOOLS)
TOOL_KEYS = {k: str(i) for i, (k, _n) in enumerate(TOOLS, 1)}
KEY_TOOL = {v: k for k, v in TOOL_KEYS.items()}

COLORS = ["#FF3B30", "#FF9500", "#FFCC00", "#34C759", "#007AFF",
          "#AF52DE", "#000000", "#FFFFFF"]
COLOR_NAMES = ["红色", "橙色", "黄色", "绿色", "蓝色", "紫色", "黑色", "白色"]
WIDTHS = [2, 4, 8, 12]
FONT_SIZES = [12, 16, 20, 28, 36, 48]

UNDO_DEPTH = 30          # 撤销栈深度，需求要求「至少能回撤 10 步」

_FONT_CACHE = {}


def _pil_font(size):
    key = max(8, int(size))
    f = _FONT_CACHE.get(key)
    if f is None:
        f = None
        for p in ("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/msyhbd.ttc",
                  "C:/Windows/Fonts/simhei.ttf", "C:/Windows/Fonts/arial.ttf"):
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


def _hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


class Annotator(tk.Toplevel):
    """标注窗口。img 为 PIL.Image；on_save(path) / on_pin(img) 由外部提供。"""

    def __init__(self, master, img, folder, on_save=None, on_pin=None, toast=None):
        super().__init__(master)
        self.base = img.convert("RGB")
        self.folder = folder
        self.on_save_cb = on_save
        self.on_pin_cb = on_pin
        self.toast = toast

        self.shapes = []          # [{kind, ...}]
        self._items = []          # 与 shapes 一一对应的画布元素 id 列表
        self._undo = []           # 撤销栈：[(shapes 快照, base 引用)]
        self._redo = []
        self.tool = "rect"
        self.color = COLORS[0]
        self.width = WIDTHS[1]
        self.font_size = FONT_SIZES[2]
        self._drag_start = None
        self._preview = None
        self._text_entry = None
        self._pen_pts = []
        self._sel = None          # 选中的 shape 下标
        self._drag_shape = None
        self._drag_off = (0, 0)
        self._sel_box = None
        self._chips = {}          # 颜色菜单用的色块图标

        self.title(_T("标注 · Desk Toolbelt"))
        self.configure(bg=C["bg"])
        self.attributes("-topmost", True)
        # 可缩放：标题栏自带最大化/最小化，四边四角都能拖着改大小
        self.resizable(True, True)
        self.minsize(880, 520)
        self._resize_job = None
        try:
            self.iconbitmap(winapi.resource_path("assets", "icon.ico"))
        except Exception:
            pass

        self._calc_scale()
        self._build()
        self._place_window()
        self._render_base()
        self._select_tool("rect")
        self._select_color(COLORS[0])
        self._select_width(WIDTHS[1])
        self._select_font(FONT_SIZES[2])
        self._bind_keys()

    # ---------------- 布局计算 ----------------
    def _calc_scale(self):
        """按画布可用区域算缩放；还没布局时先按屏幕估一个。"""
        aw = ah = 0
        try:
            if self.wrap.winfo_exists():
                aw = self.wrap.winfo_width() - 24
                ah = self.wrap.winfo_height() - 24
        except Exception:
            aw = ah = 0
        if aw < 160 or ah < 120:                 # 首次构建，窗口还没尺寸
            sw = self.winfo_screenwidth()
            sh = self.winfo_screenheight()
            aw, ah = int(sw * 0.82), int(sh * 0.68)
        self.scale = min(aw / float(self.base.width),
                         ah / float(self.base.height), 1.0)
        self.scale = max(0.05, self.scale)
        self.disp_w = max(1, int(self.base.width * self.scale))
        self.disp_h = max(1, int(self.base.height * self.scale))

    def _place_window(self):
        """给窗口一个舒服的初始尺寸并居中；之后交给用户自己拖。"""
        self.update_idletasks()
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        need_w = self.disp_w + 24
        need_h = self.disp_h + 48 + 30 + 24
        w = max(980, min(need_w, int(sw * 0.9)))
        h = max(620, min(need_h, int(sh * 0.86)))
        x = max(0, (sw - w) // 2)
        y = max(0, (sh - h) // 3)
        self.geometry("%dx%d+%d+%d" % (w, h, x, y))

    # ---------------- 窗口缩放 ----------------
    def _on_configure(self, event):
        """窗口被拖动改大改小 / 最大化时，让图跟着缩放（防抖，别每像素重绘）。"""
        if event.widget is not self:
            return
        if self._resize_job:
            try:
                self.after_cancel(self._resize_job)
            except Exception:
                pass
        self._resize_job = self.after(110, self._fit_window)

    def _fit_window(self):
        self._resize_job = None
        try:
            aw = max(160, self.wrap.winfo_width() - 24)
            ah = max(120, self.wrap.winfo_height() - 24)
        except Exception:
            return
        scale = min(aw / float(self.base.width), ah / float(self.base.height), 1.0)
        scale = max(0.05, scale)
        if abs(scale - self.scale) < 0.004:
            return
        self.scale = scale
        self.disp_w = max(1, int(self.base.width * scale))
        self.disp_h = max(1, int(self.base.height * scale))
        try:
            self.cv.configure(width=self.disp_w, height=self.disp_h)
        except Exception:
            return
        self._sel = None
        self._sel_box = None
        self._render_base()
        self._items = [self._paint_shape(sh) for sh in self.shapes]
        self._update_lbl()

    def _toggle_max(self):
        try:
            self.state("zoomed" if self.state() != "zoomed" else "normal")
        except Exception:
            pass

    def _bind_keys(self):
        self.bind("<Configure>", self._on_configure)
        self.bind("<F11>", lambda e: self._toggle_max())
        self.bind("<Escape>", self._on_escape)
        self.bind("<Control-z>", lambda e: self.undo())
        self.bind("<Control-Z>", lambda e: self.redo())
        self.bind("<Control-y>", lambda e: self.redo())
        self.bind("<Control-s>", lambda e: self.save())
        self.bind("<Control-S>", lambda e: self.save_as())
        self.bind("<Control-c>", lambda e: self.copy())
        self.bind("<Control-v>", lambda e: self.paste())
        self.bind("<Delete>", lambda e: self._delete_sel())
        self.bind("<Left>", lambda e: self.rotate(270))
        self.bind("<Right>", lambda e: self.rotate(90))
        for key, _label in TOOLS:               # 1–9 直接切工具
            n = TOOL_KEYS[key]
            self.bind("<Key-%s>" % n,
                      lambda e, d=n: self._digit_tool(d))

    def _digit_tool(self, digit):
        """按数字键切工具；正在输文字时把数字让给输入框。"""
        if self._text_entry is not None:
            return
        key = KEY_TOOL.get(str(digit))
        if key:
            self._select_tool(key)

    # ---------------- 界面 ----------------
    def _build(self):
        self.tool_btns = {k: label for k, label in TOOLS}   # 工具清单（键 → 中文名）
        self.v_tool = tk.StringVar(value=self.tool)
        self.v_color = tk.StringVar(value=self.color)
        self.v_width = tk.IntVar(value=self.width)
        self.v_font = tk.IntVar(value=self.font_size)

        self._build_menubar()

        bar = tk.Frame(self, bg=C["panel"], height=48)
        bar.pack(side="top", fill="x")
        bar.pack_propagate(False)

        self.btn_tool = DropButton(bar, _T(TOOL_NAME[self.tool]), self._menu_tools,
                                   width=108, bg=C["panel"],
                                   tip=_T("标注工具（按 1–9 快速切换）"))
        self.btn_tool.pack(side="left", padx=(8, 0), pady=10)

        self._sep(bar)

        self.btn_color = DropButton(bar, _T(COLOR_NAMES[0]), self._menu_colors,
                                    width=88, bg=C["panel"],
                                    swatch=COLORS[0], tip=_T("颜色（含取色器）"))
        self.btn_color.pack(side="left", pady=10)
        self.btn_width = DropButton(bar, "%d px" % self.width,
                                    self._menu_widths, width=72,
                                    bg=C["panel"], tip=_T("线宽"))
        self.btn_width.pack(side="left", padx=(6, 0), pady=10)
        self.btn_font = DropButton(bar, _T("%d 号") % self.font_size,
                                   self._menu_fonts, width=72,
                                   bg=C["panel"], tip=_T("文字字号"))
        self.btn_font.pack(side="left", padx=(6, 0), pady=10)

        self._sep(bar)

        self.btn_undo = PillButton(bar, _T("撤销"), self.undo, bg=C["panel"],
                                   width=52, height=28, radius=14, font_size=9)
        self.btn_undo.pack(side="left", pady=10)
        self.btn_redo = PillButton(bar, _T("重做"), self.redo, bg=C["panel"],
                                   width=52, height=28, radius=14, font_size=9)
        self.btn_redo.pack(side="left", padx=(4, 0), pady=10)

        self._sep(bar)

        self.btn_rot = DropButton(bar, _T("旋转"), self._menu_rotate, width=74,
                                  bg=C["panel"], tip=_T("整图旋转"))
        self.btn_rot.pack(side="left", pady=10)

        # side="right" 是「后 pack 的更靠左」，所以按「从右到左」的顺序给
        for label, cmd, w in ((_T("另存为"), self.save_as, 62),
                              (_T("保存"), self.save, 50),
                              (_T("复制"), self.copy, 50),
                              (_T("贴图"), self.pin, 50)):
            PillButton(bar, label, cmd, bg=C["panel"], width=w, height=28,
                       radius=14, font_size=9).pack(
                side="right", padx=(0, 8 if w == 62 else 5), pady=10)

        # 状态栏先占底部，画布再吃掉剩下的空间
        status = tk.Frame(self, bg=C["panel2"])
        status.pack(side="bottom", fill="x")
        self.lbl = tk.Label(status, text="", bg=C["panel2"], fg=C["subtle"],
                            font=(UI_FONT, 9), anchor="w")
        self.lbl.pack(side="left", padx=10, pady=4)
        self.lbl_state = tk.Label(status, text="", bg=C["panel2"],
                                  fg=C["faint"], font=(UI_FONT, 9), anchor="e")
        self.lbl_state.pack(side="right", padx=10, pady=4)

        self.wrap = tk.Frame(self, bg=C["panel2"])
        self.wrap.pack(side="top", fill="both", expand=True)
        self.cv = tk.Canvas(self.wrap, width=self.disp_w, height=self.disp_h,
                            bg=C["panel2"], highlightthickness=0, bd=0,
                            cursor="crosshair")
        # 居中放置：窗口拉大时图不跟着变形，只按缩放比重新渲染
        self.cv.place(relx=0.5, rely=0.5, anchor="center")
        self.cv.bind("<Button-1>", self._press)
        self.cv.bind("<B1-Motion>", self._motion)
        self.cv.bind("<ButtonRelease-1>", self._release)
        self.cv.bind("<Button-3>", self._menu)
        self.cv.bind("<Button-2>", self._menu)

        self._update_lbl()

    def _build_menubar(self):
        """自绘菜单栏（macOS 那种一排小字），挂在窗口最上面。"""
        mb = MenuBar(self, bg=C["bg"], height=30, font_size=10)
        mb.pack(side="top", fill="x")
        self.menubar = mb

        m_file = MacMenu(self, font=(UI_FONT, 10))
        m_file.add_command(label=_T("保存到截图文件夹"), accelerator="Ctrl+S",
                           command=self.save)
        m_file.add_command(label=_T("另存为…"), accelerator="Ctrl+Shift+S",
                           command=self.save_as)
        m_file.add_separator()
        m_file.add_command(label=_T("复制到剪贴板"), accelerator="Ctrl+C",
                           command=self.copy)
        m_file.add_command(label=_T("贴到屏幕上"), command=self.pin)
        m_file.add_separator()
        m_file.add_command(label=_T("关闭"), accelerator="Esc", command=self._close)
        mb.add_menu(_T("文件"), m_file)

        m_edit = MacMenu(self, font=(UI_FONT, 10))
        m_edit.configure(postcommand=lambda: self._fill_edit_menu(m_edit))
        mb.add_menu(_T("编辑"), m_edit)

        m_view = MacMenu(self, font=(UI_FONT, 10))
        m_view.add_command(label=_T("左转 90°"), accelerator="←",
                           command=lambda: self.rotate(270))
        m_view.add_command(label=_T("右转 90°"), accelerator="→",
                           command=lambda: self.rotate(90))
        m_view.add_command(label=_T("旋转 180°"), command=lambda: self.rotate(180))
        mb.add_menu(_T("视图"), m_view)

        m_tool = MacMenu(self, font=(UI_FONT, 10))
        for key, label in TOOLS:
            m_tool.add_radiobutton(label=_T(label), variable=self.v_tool,
                                   value=key, accelerator=TOOL_KEYS[key],
                                   command=lambda k=key: self._select_tool(k))
        m_tool.add_separator()
        m_tool.add_command(label=_T("取色器…"), command=self._pick_color)
        mb.add_menu(_T("工具"), m_tool)

        m_help = MacMenu(self, font=(UI_FONT, 10))
        m_help.add_command(label=_T("快捷键说明"), command=self._show_help)
        m_help.add_command(label=_T("关于 Desk Toolbelt"), command=self._show_about)
        mb.add_menu(_T("帮助"), m_help)

    def _fill_edit_menu(self, m):
        """每次展开时重建，好让「还能撤几步」是最新的。"""
        m.delete(0, "end")
        u, r = len(self._undo), len(self._redo)
        m.add_command(label=_T("撤销（还可撤 %d 步）") % u, accelerator="Ctrl+Z",
                      command=self.undo,
                      state="normal" if u else "disabled")
        m.add_command(label=_T("重做（还可重做 %d 步）") % r, accelerator="Ctrl+Y",
                      command=self.redo,
                      state="normal" if r else "disabled")
        m.add_separator()
        m.add_command(label=_T("粘贴图片"), accelerator="Ctrl+V", command=self.paste)
        m.add_command(label=_T("删除选中图片"), accelerator="Delete",
                      command=self._delete_sel,
                      state="normal" if self._sel is not None else "disabled")
        m.add_separator()
        m.add_command(label=_T("清除全部标注"), command=self.clear_all,
                      state="normal" if self.shapes else "disabled")

    # ---------------- 下拉菜单 ----------------
    def _chip(self, color):
        """菜单里用的小色块图标（纯 tkinter，不依赖 PIL）。"""
        ph = self._chips.get(color)
        if ph is None:
            ph = tk.PhotoImage(width=14, height=14)
            ph.put(color, to=(0, 0, 14, 14))
            self._chips[color] = ph
        return ph

    def _menu_tools(self):
        m = MacMenu(self, tearoff=0, font=(UI_FONT, 9))
        for key, label in TOOLS:
            m.add_radiobutton(label=_T(label), variable=self.v_tool, value=key,
                              accelerator=TOOL_KEYS[key],
                              command=lambda k=key: self._select_tool(k))
        m.add_separator()
        m.add_command(label=_T("取色器…"), command=self._pick_color)
        return m

    def _menu_colors(self):
        m = MacMenu(self, tearoff=0, font=(UI_FONT, 9))
        for c, name in zip(COLORS, COLOR_NAMES):
            m.add_radiobutton(label=_T(name), image=self._chip(c),
                              compound="left", variable=self.v_color,
                              value=c,
                              command=lambda cc=c: self._select_color(cc))
        m.add_separator()
        m.add_command(label=_T("更多颜色…"), command=self._pick_color)
        return m

    def _menu_widths(self):
        m = MacMenu(self, tearoff=0, font=(UI_FONT, 9))
        for w in WIDTHS:
            m.add_radiobutton(label="%d px" % w, variable=self.v_width,
                              value=w,
                              command=lambda ww=w: self._select_width(ww))
        return m

    def _menu_fonts(self):
        m = MacMenu(self, tearoff=0, font=(UI_FONT, 9))
        for n in FONT_SIZES:
            m.add_radiobutton(label=_T("%d 号") % n, variable=self.v_font,
                              value=n,
                              command=lambda nn=n: self._select_font(nn))
        return m

    def _menu_rotate(self):
        m = MacMenu(self, tearoff=0, font=(UI_FONT, 9))
        m.add_command(label=_T("左转 90°"), command=lambda: self.rotate(270))
        m.add_command(label=_T("右转 90°"), command=lambda: self.rotate(90))
        m.add_command(label=_T("旋转 180°"), command=lambda: self.rotate(180))
        return m

    def _sep(self, parent):
        tk.Frame(parent, bg=C["border2"], width=1).pack(side="left", fill="y",
                                                        padx=10, pady=11)

    def _update_lbl(self):
        self.lbl.configure(
            text=_T("%d × %d   ·   %s   ·   左键拖动绘制   ·   右键更多操作")
                 % (self.base.width, self.base.height,
                    _T(TOOL_NAME.get(self.tool, self.tool))))
        self.lbl_state.configure(
            text=_T("标注 %d 条   ·   可撤销 %d 步")
                 % (len(self.shapes), len(self._undo)))

    def _render_base(self):
        self.cv.delete("all")
        disp = self.base
        if self.scale < 0.999:
            disp = self.base.resize((self.disp_w, self.disp_h), Image.LANCZOS)
        self._photo = S.pil_to_photo(disp)
        self.cv.create_image(0, 0, image=self._photo, anchor="nw")

    # ---------------- 选项 ----------------
    def _select_tool(self, key):
        self.tool = key
        self.v_tool.set(key)
        self.btn_tool.set_text(_T(TOOL_NAME.get(key, key)))
        cursor = {"text": "xterm", "select": "hand2"}.get(key, "crosshair")
        self.cv.configure(cursor=cursor)
        if key != "select":
            self._sel = None
            self._paint_sel()
        self._update_lbl()

    def _select_color(self, c):
        self.color = c
        self.v_color.set(c)
        try:
            name = _T(COLOR_NAMES[COLORS.index(c.upper())])
        except ValueError:
            name = c.upper()
        self.btn_color.set_text(name, swatch=c)

    def _pick_color(self):
        try:
            _rgb, hx = colorchooser.askcolor(color=self.color, parent=self,
                                             title=_T("选择颜色"))
        except Exception:
            return
        if hx:
            self._select_color(hx.upper())

    def _select_width(self, w):
        self.width = w
        self.v_width.set(w)
        self.btn_width.set_text("%d px" % w)

    def _select_font(self, n):
        self.font_size = n
        self.v_font.set(n)
        self.btn_font.set_text(_T("%d 号") % n)

    # ---------------- 坐标 ----------------
    def _to_img(self, x, y):
        s = self.scale or 1.0
        return int(x / s), int(y / s)

    # ---------------- 鼠标 ----------------
    def _press(self, e):
        if self._text_entry is not None:
            self._commit_text()
        if self.tool == "select":
            self._press_select(e)
            return
        if self.tool == "text":
            self._start_text(e.x, e.y)
            return
        self._drag_start = (e.x, e.y)
        self._pen_pts = [(e.x, e.y)]
        self._preview = None

    def _press_select(self, e):
        self._drag_start = None
        s = self.scale or 1.0
        for i in range(len(self.shapes) - 1, -1, -1):
            if self.shapes[i]["kind"] != "image":
                continue
            x0, y0 = self.shapes[i]["pts"][0]
            im = self.shapes[i]["img"]
            z = self.shapes[i].get("zoom", 1.0) * s
            if (x0 * s <= e.x <= x0 * s + im.width * z and
                    y0 * s <= e.y <= y0 * s + im.height * z):
                self._push_undo()          # 整次拖动算一步，先存档再动
                self._sel = i
                self._drag_shape = i
                self._drag_off = (e.x - x0 * s, e.y - y0 * s)
                self._paint_sel()
                return
        self._sel = None
        self._paint_sel()

    def _motion(self, e):
        if self._drag_shape is not None:
            s = self.scale or 1.0
            ox, oy = self._drag_off
            self.shapes[self._drag_shape]["pts"][0] = ((e.x - ox) / s,
                                                      (e.y - oy) / s)
            self._redraw_shape(self._drag_shape)
            self._paint_sel()
            return
        if self._drag_start is None:
            return
        x1, y1 = self._drag_start
        x2, y2 = e.x, e.y
        if self._preview:
            self.cv.delete(self._preview)
            self._preview = None
        col, wd = self.color, max(1, int(self.width * self.scale))
        if self.tool == "rect":
            self._preview = self.cv.create_rectangle(x1, y1, x2, y2,
                                                     outline=col, width=wd)
        elif self.tool == "ellipse":
            self._preview = self.cv.create_oval(x1, y1, x2, y2,
                                                outline=col, width=wd)
        elif self.tool in ("arrow", "line"):
            self._preview = self.cv.create_line(
                x1, y1, x2, y2, fill=col, width=wd,
                arrow="last" if self.tool == "arrow" else "none",
                arrowshape=(14, 16, 6))
        elif self.tool == "pen":
            self._pen_pts.append((x2, y2))
            flat = [v for p in self._pen_pts for v in p]
            self._preview = self.cv.create_line(flat, fill=col, width=wd,
                                                smooth=True, capstyle="round",
                                                joinstyle="round")
        elif self.tool == "highlight":
            self._preview = self.cv.create_line(x1, y1, x2, y2, fill=col,
                                                width=max(8, wd * 4),
                                                stipple="gray50")
        elif self.tool == "mosaic":
            self._preview = self.cv.create_rectangle(x1, y1, x2, y2,
                                                     outline=C["accent"],
                                                     dash=(4, 3), width=1)

    def _release(self, e):
        if self._drag_shape is not None:
            self._drag_shape = None
            return
        if self._drag_start is None:
            return
        x1, y1 = self._drag_start
        x2, y2 = e.x, e.y
        self._drag_start = None
        if self._preview:
            self.cv.delete(self._preview)
            self._preview = None

        if self.tool == "pen":
            pts = [self._to_img(x, y) for x, y in self._pen_pts]
            self._pen_pts = []
            if len(pts) >= 2:
                self._add_shape(dict(kind="pen", color=self.color,
                                     width=self.width, pts=pts))
            return

        if abs(x2 - x1) < 3 and abs(y2 - y1) < 3:
            return

        if self.tool == "mosaic":
            l, t = self._to_img(min(x1, x2), min(y1, y2))
            r, b = self._to_img(max(x1, x2), max(y1, y2))
            if r - l >= 4 and b - t >= 4:
                self._add_shape(dict(kind="mosaic", box=(l, t, r, b)))
        else:
            p1 = self._to_img(x1, y1)
            p2 = self._to_img(x2, y2)
            self._add_shape(dict(kind=self.tool, color=self.color,
                                 width=self.width, pts=[p1, p2]))

    # ---------------- 画模型 ----------------
    def _paint_shape(self, shape):
        """把一条模型画到画布上，返回画布元素 id 列表。"""
        ids = []
        s = self.scale or 1.0
        col = shape.get("color", self.color)
        wd = max(1, int(shape.get("width", self.width) * s))
        k = shape["kind"]
        if k in ("rect", "ellipse"):
            (x1, y1), (x2, y2) = shape["pts"]
            box = [x1 * s, y1 * s, x2 * s, y2 * s]
            if k == "rect":
                ids.append(self.cv.create_rectangle(*box, outline=col, width=wd))
            else:
                ids.append(self.cv.create_oval(*box, outline=col, width=wd))
        elif k in ("arrow", "line"):
            (x1, y1), (x2, y2) = shape["pts"]
            ids.append(self.cv.create_line(
                x1 * s, y1 * s, x2 * s, y2 * s, fill=col, width=wd,
                arrow="last" if k == "arrow" else "none",
                arrowshape=(14, 16, 6)))
        elif k == "pen":
            flat = [v * s for p in shape["pts"] for v in p]
            ids.append(self.cv.create_line(flat, fill=col, width=wd,
                                           smooth=True, capstyle="round",
                                           joinstyle="round"))
        elif k == "highlight":
            (x1, y1), (x2, y2) = shape["pts"]
            ids.append(self.cv.create_line(x1 * s, y1 * s, x2 * s, y2 * s,
                                           fill=col, width=max(8, wd * 4),
                                           stipple="gray50"))
        elif k == "mosaic":
            l, t, r, b = shape["box"]
            px = self._pixelate(self.base.crop((l, t, r, b)))
            if self.scale < 0.999:
                px = px.resize((max(1, int((r - l) * s)),
                                max(1, int((b - t) * s))), Image.NEAREST)
            shape["_photo"] = S.pil_to_photo(px)
            ids.append(self.cv.create_image(l * s, t * s,
                                            image=shape["_photo"], anchor="nw"))
        elif k == "text":
            x, y = shape["pts"][0]
            ids.append(self.cv.create_text(
                x * s, y * s, text=shape["text"], fill=col, anchor="nw",
                font=(UI_FONT, max(9, int(shape["size"] * s)))))
        elif k == "image":
            x, y = shape["pts"][0]
            z = shape.get("zoom", 1.0) * s
            im = shape["img"]
            if abs(z - 1.0) > 0.002:
                im = im.resize((max(1, int(im.width * z)),
                                max(1, int(im.height * z))), Image.LANCZOS)
            shape["_photo"] = S.pil_to_photo(im)
            ids.append(self.cv.create_image(x * s, y * s,
                                            image=shape["_photo"], anchor="nw"))
        return ids

    def _add_shape(self, shape):
        self._push_undo()
        self._items.append(self._paint_shape(shape))
        self.shapes.append(shape)
        self._update_lbl()

    def _redraw_shape(self, i):
        for it in self._items[i]:
            try:
                self.cv.delete(it)
            except Exception:
                pass
        self._items[i] = self._paint_shape(self.shapes[i])

    def _paint_sel(self):
        if self._sel_box:
            try:
                self.cv.delete(self._sel_box)
            except Exception:
                pass
            self._sel_box = None
        if self._sel is None or self._sel >= len(self.shapes):
            return
        sh = self.shapes[self._sel]
        if sh["kind"] != "image":
            return
        s = self.scale or 1.0
        x0, y0 = sh["pts"][0]
        z = sh.get("zoom", 1.0) * s
        self._sel_box = self.cv.create_rectangle(
            x0 * s - 2, y0 * s - 2, x0 * s + sh["img"].width * z + 2,
            y0 * s + sh["img"].height * z + 2,
            outline=C["accent"], dash=(4, 3), width=1)

    def _pixelate(self, region, block=10):
        w, h = region.size
        if w < 2 or h < 2:
            return region
        small = region.resize((max(1, w // block), max(1, h // block)),
                              Image.BILINEAR)
        return small.resize((w, h), Image.NEAREST)

    # ---------------- 文字 ----------------
    def _start_text(self, x, y):
        size = max(9, int(self.font_size * (self.scale or 1.0)))
        self._text_entry = tk.Entry(self.cv, bd=1, relief="solid",
                                    bg=C["white"], fg=self.color,
                                    font=(UI_FONT, size),
                                    insertbackground=self.color)
        self._text_pos = (x, y)
        self.cv.create_window(x, y, window=self._text_entry, anchor="nw")
        self._text_entry.focus_set()
        self._text_entry.bind("<Return>", lambda e: self._commit_text())
        self._text_entry.bind("<Escape>", lambda e: self._cancel_text())

    def _cancel_text(self):
        if self._text_entry is not None:
            try:
                self._text_entry.destroy()
            except Exception:
                pass
            self._text_entry = None

    def _commit_text(self):
        if self._text_entry is None:
            return
        txt = self._text_entry.get().strip()
        self._cancel_text()
        if not txt:
            return
        x, y = self._text_pos
        ix, iy = self._to_img(x, y)
        self._add_shape(dict(kind="text", color=self.color,
                             width=self.width, pts=[(ix, iy)],
                             text=txt, size=self.font_size))

    # ---------------- 旋转 ----------------
    @staticmethod
    def _rot_pt(p, deg, w, h):
        """顺时针旋转 deg 度后点的落位（原图 w×h）。"""
        x, y = p
        if deg == 90:
            return (h - 1 - y, x)
        if deg == 180:
            return (w - 1 - x, h - 1 - y)
        if deg == 270:
            return (y, w - 1 - x)
        return (x, y)

    def rotate(self, deg):
        """顺时针旋转整张图（deg = 90 / 180 / 270），标注跟着转。"""
        if deg not in (90, 180, 270):
            return
        self._push_undo()
        w, h = self.base.size
        self.base = self.base.rotate(-deg, expand=True)
        for sh in self.shapes:
            if "pts" in sh:
                sh["pts"] = [self._rot_pt(p, deg, w, h) for p in sh["pts"]]
            if "box" in sh:
                l, t, r, b = sh["box"]
                p1 = self._rot_pt((l, t), deg, w, h)
                p2 = self._rot_pt((r, b), deg, w, h)
                sh["box"] = (min(p1[0], p2[0]), min(p1[1], p2[1]),
                             max(p1[0], p2[0]), max(p1[1], p2[1]))
        self._relayout()

    def _relayout(self):
        self._calc_scale()
        self.cv.configure(width=self.disp_w, height=self.disp_h)
        self._sel = None
        self._sel_box = None
        self._render_base()
        self._items = [self._paint_shape(sh) for sh in self.shapes]
        self._update_lbl()

    # ---------------- 撤销 / 重做 ----------------
    @staticmethod
    def _clone(sh):
        """浅拷贝一条模型：pts / box 要断开引用，img 共用即可（图不会被改）。"""
        d = dict(sh)
        d.pop("_photo", None)
        if "pts" in d:
            d["pts"] = [tuple(p) for p in d["pts"]]
        if "box" in d:
            d["box"] = tuple(d["box"])
        return d

    def _snap(self):
        # base 用引用而非拷贝：rotate() 每次都返回新图，旧图本来就在内存里
        return ([self._clone(s) for s in self.shapes], self.base)

    def _push_undo(self):
        self._undo.append(self._snap())
        if len(self._undo) > UNDO_DEPTH:
            self._undo.pop(0)
        self._redo.clear()
        self._update_lbl()

    def _repaint_all(self, relayout=False):
        self._sel = None
        self._sel_box = None
        self._preview = None
        self._drag_start = None
        self._drag_shape = None
        if relayout:
            self._relayout()
            return
        self._render_base()
        self._items = [self._paint_shape(sh) for sh in self.shapes]
        self._update_lbl()

    def undo(self):
        if not self._undo:
            if self.toast:
                self.toast.show(_T("没有可撤销的操作"))
            return
        self._redo.append(self._snap())
        if len(self._redo) > UNDO_DEPTH:
            self._redo.pop(0)
        shapes, base = self._undo.pop()
        relayout = base.size != self.base.size
        self.shapes = shapes
        self.base = base
        self._repaint_all(relayout)

    def redo(self):
        if not self._redo:
            if self.toast:
                self.toast.show(_T("没有可重做的操作"))
            return
        self._undo.append(self._snap())
        if len(self._undo) > UNDO_DEPTH:
            self._undo.pop(0)
        shapes, base = self._redo.pop()
        relayout = base.size != self.base.size
        self.shapes = shapes
        self.base = base
        self._repaint_all(relayout)

    def clear_all(self):
        if not self.shapes:
            return
        self._push_undo()
        self.shapes = []
        self._repaint_all()

    def _delete_sel(self):
        if self._sel is None or self._sel >= len(self.shapes):
            return
        self._push_undo()
        i = self._sel
        for it in self._items[i]:
            try:
                self.cv.delete(it)
            except Exception:
                pass
        self.shapes.pop(i)
        self._items.pop(i)
        self._sel = None
        self._paint_sel()
        self._update_lbl()

    # ---------------- 粘贴 ----------------
    def paste(self):
        img = winapi.get_clipboard_image()
        if img is None:
            if self.toast:
                self.toast.show(_T("剪贴板里没有图片"))
            return
        img = img.convert("RGB")
        bw, bh = self.base.size
        z = min(bw * 0.6 / float(img.width), bh * 0.6 / float(img.height), 1.0)
        x = (bw - img.width * z) / 2.0
        y = (bh - img.height * z) / 2.0
        self._add_shape(dict(kind="image", img=img, pts=[(x, y)], zoom=z))
        self._select_tool("select")
        self._sel = len(self.shapes) - 1
        self._paint_sel()
        if self.toast:
            self.toast.show(_T("已贴入图片，拖动可移动位置"))

    # ---------------- 导出 ----------------
    def render(self):
        """把模型重画到原图分辨率上，返回 PIL.Image。"""
        out = self.base.copy().convert("RGBA")
        overlay = Image.new("RGBA", out.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(out)
        od = ImageDraw.Draw(overlay)
        for sh in self.shapes:
            k = sh["kind"]
            if k == "image":
                x, y = sh["pts"][0]
                z = sh.get("zoom", 1.0)
                im = sh["img"].convert("RGBA")
                if abs(z - 1.0) > 0.002:
                    im = im.resize((max(1, int(im.width * z)),
                                    max(1, int(im.height * z))), Image.LANCZOS)
                out.paste(im, (int(x), int(y)), im)
                d = ImageDraw.Draw(out)
                continue
            col = _hex2rgb(sh.get("color", "#FF3B30"))
            wd = max(1, int(sh.get("width", 4)))
            if k == "rect":
                (x1, y1), (x2, y2) = sh["pts"]
                d.rectangle([min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)],
                            outline=col + (255,), width=wd)
            elif k == "ellipse":
                (x1, y1), (x2, y2) = sh["pts"]
                d.ellipse([min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)],
                          outline=col + (255,), width=wd)
            elif k in ("arrow", "line"):
                (x1, y1), (x2, y2) = sh["pts"]
                d.line([x1, y1, x2, y2], fill=col + (255,), width=wd)
                if k == "arrow":
                    _arrow_head(d, (x1, y1), (x2, y2), col + (255,), wd)
            elif k == "pen":
                pts = [tuple(p) for p in sh["pts"]]
                if len(pts) >= 2:
                    d.line(pts, fill=col + (255,), width=wd, joint="curve")
            elif k == "highlight":
                (x1, y1), (x2, y2) = sh["pts"]
                od.line([x1, y1, x2, y2], fill=col + (110,),
                        width=max(10, wd * 5))
            elif k == "mosaic":
                l, t, r, b = sh["box"]
                l, r = min(l, r), max(l, r)
                t, b = min(t, b), max(t, b)
                if r - l > 2 and b - t > 2:
                    out.paste(self._pixelate(out.crop((l, t, r, b))), (l, t))
                    d = ImageDraw.Draw(out)
            elif k == "text":
                x, y = sh["pts"][0]
                d.text((x, y), sh["text"], fill=col + (255,),
                       font=_pil_font(sh.get("size", 20)))
        out = Image.alpha_composite(out, overlay)
        return out.convert("RGB")

    def copy(self):
        if winapi.set_clipboard_image(self.render()):
            if self.toast:
                self.toast.show(_T("已复制到剪贴板"))
        elif self.toast:
            self.toast.show(_T("复制失败"))

    def save(self):
        path = S.save_shot(self.render(), self.folder)
        if self.on_save_cb:
            self.on_save_cb(path)
        if self.toast:
            self.toast.show(_T("已保存 ") + os.path.basename(path))
        return path

    def save_as(self):
        SaveAsDialog(self, self.render(), self.folder,
                     on_done=self.on_save_cb, toast=self.toast)

    def pin(self):
        if self.on_pin_cb:
            self.on_pin_cb(self.render())

    # ---------------- 帮助 ----------------
    def _show_help(self):
        about.show_help(self, _T("Desk Toolbelt · 快捷键"), meta.ANNO_HOTKEYS,
                        note=_T("1–9 是工具快捷键；Ctrl 系列在画布上随时可用。"))

    def _show_about(self):
        about.show_about(self, meta.VERSION, meta.CHANGELOG[:1],
                         [(_T("截图标注"), _T("画布所见即所得，导出永远是原图分辨率"))],
                         developer=meta.DEVELOPER, app_name=meta.APP_TITLE)

    # ---------------- 右键菜单 ----------------
    def _menu(self, e):
        m = MacMenu(self, tearoff=0, font=(UI_FONT, 9))
        m.add_command(label=_T("复制到剪贴板"), command=self.copy)
        m.add_command(label=_T("粘贴图片"), command=self.paste)
        m.add_separator()
        m.add_command(label=_T("保存到截图文件夹"), command=self.save)
        m.add_command(label=_T("另存为…"), command=self.save_as)
        m.add_separator()
        m.add_command(label=_T("左转 90°"), command=lambda: self.rotate(270))
        m.add_command(label=_T("右转 90°"), command=lambda: self.rotate(90))
        m.add_command(label=_T("旋转 180°"), command=lambda: self.rotate(180))
        m.add_separator()
        m.add_command(label=_T("贴到屏幕上"), command=self.pin)
        m.add_command(label=_T("撤销"), command=self.undo)
        m.add_command(label=_T("重做"), command=self.redo)
        m.add_command(label=_T("清除全部标注"), command=self.clear_all)
        if self._sel is not None:
            m.add_separator()
            m.add_command(label=_T("删除选中图片"), command=self._delete_sel)
        m.add_separator()
        m.add_command(label=_T("关闭"), command=self._close)
        # 不要紧跟 grab_release()：Windows 下 tk_popup 自己会跑消息循环，
        # 提前释放 grab 会让菜单还没显示就被撤下（表现为「右键没反应」）。
        m.tk_popup(e.x_root, e.y_root)

    def _on_escape(self, _=None):
        """菜单开着时 Esc 只收菜单，不关整扇窗。"""
        if MacMenu.any_open():
            MacMenu.close_all()
            return "break"
        self._close()

    def _close(self):
        self._cancel_text()
        try:
            self.destroy()
        except Exception:
            pass


def _arrow_head(d, p1, p2, color, width):
    """给箭头画实心三角头。"""
    x1, y1 = p1
    x2, y2 = p2
    ang = math.atan2(y2 - y1, x2 - x1)
    size = max(10, width * 4.2)
    for sign in (1, -1):
        a = ang + sign * 0.42
        d.line([x2, y2, x2 - size * math.cos(a), y2 - size * math.sin(a)],
               fill=color, width=width)
