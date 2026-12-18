# -*- coding: utf-8 -*-
"""
白板

进入时主窗口自动隐藏，当前桌面被截下来当白板底图，
然后在整屏上随便板书：画笔 / 直线 / 箭头 / 矩形 / 椭圆 / 五角星 /
三角形 / 对勾 / 叉号 / 文字 / 白板擦。

- 顶部浮动工具栏，全屏也够用；Esc 退出
- 白板擦沿路径把原始桌面贴回来，擦掉的是笔迹、露出的是桌面
- 撤销 / 重做不限步数，Ctrl+Z / Ctrl+Y
- 保存 / 另存为（PNG / JPEG / WEBP / BMP / GIF）/ 复制 / 贴图
"""
from i18n import tr as _T
import os
import tkinter as tk

from PIL import Image, ImageDraw

import screenshot as S
import shapes as SH
import winapi
from saveas import SaveAsDialog
from widgets import C, MacMenu, UI_FONT, PillButton, no_taskbar

TOOLS = [
    ("pen", "画笔"),
    ("line", "直线"),
    ("arrow", "箭头"),
    ("rect", "矩形"),
    ("ellipse", "椭圆"),
    ("star", "五角星"),
    ("triangle", "三角"),
    ("check", "对勾"),
    ("cross", "叉号"),
    ("text", "文字"),
    ("eraser", "白板擦"),
]

COLORS = ["#FF3B30", "#FF9500", "#FFCC00", "#34C759", "#007AFF",
          "#AF52DE", "#000000", "#FFFFFF"]
WIDTHS = [2, 4, 8, 16, 28]
FONT_SIZES = [16, 24, 32, 48, 64]


class Board(tk.Toplevel):
    """单屏白板。base 为进入时那块屏的桌面截图。

    region = (左, 上, 宽, 高) 是这块屏在虚拟桌面里的位置；不传则只按 base 尺寸铺。
    """

    def __init__(self, master, base, folder, on_save=None, toast=None,
                 region=None):
        super().__init__(master)
        self.base = base.convert("RGB")
        self.folder = folder
        self.on_save_cb = on_save
        self.toast = toast

        self.shapes = []
        self._items = []
        self._redo = []
        self.tool = "pen"
        self.color = COLORS[0]
        self.width = WIDTHS[1]
        self.font_size = FONT_SIZES[2]
        self._drag = None
        self._preview = None
        self._pen_pts = []
        self._entry = None
        self._dirty = False

        self.overrideredirect(True)
        self.configure(bg="#000000")
        try:
            self.attributes("-topmost", True)
        except Exception:
            pass
        no_taskbar(self)          # 白板是全屏浮层，不进任务栏
        # 只铺一块屏：双屏时另一块屏上没有板书，存进去纯属浪费半张图。
        # 窗口尺寸跟着底图走，导出自然就是这块屏的尺寸。
        self.vw, self.vh = self.base.size
        if region:
            self.vx, self.vy = int(region[0]), int(region[1])
        else:
            self.vx, self.vy = S.virtual_screen()[:2]
        self.geometry("%dx%d+%d+%d" % (self.vw, self.vh, self.vx, self.vy))

        self.cv = tk.Canvas(self, width=self.vw, height=self.vh, bg="#2B3038",
                            highlightthickness=0, bd=0, cursor="pencil")
        self.cv.pack(fill="both", expand=True)
        self._photo = S.pil_to_photo(self.base)
        self.cv.create_image(0, 0, image=self._photo, anchor="nw")

        self._build_bar()
        self._bind_keys()
        self._select_tool("pen")
        self._select_color(COLORS[0])
        self._select_width(WIDTHS[1])
        self._select_font(FONT_SIZES[2])

        self.cv.bind("<Button-1>", self._press)
        self.cv.bind("<B1-Motion>", self._motion)
        self.cv.bind("<ButtonRelease-1>", self._release)
        self.cv.bind("<Button-3>", self._menu)
        self.after(60, self._raise_bar)

    # ---------------- 工具栏 ----------------
    def _build_bar(self):
        self.bar = tk.Frame(self, bg=C["panel"], highlightbackground=C["border2"],
                            highlightthickness=1)
        # 窗口已经只覆盖一块屏，居中就是这块屏的中间
        self.bar.place(x=self.vw // 2, y=14, anchor="n")

        r1 = tk.Frame(self.bar, bg=C["panel"])
        r1.pack(padx=10, pady=(8, 4))
        self.tool_btns = {}
        for key, label in TOOLS:
            b = PillButton(r1, _T(label), lambda k=key: self._select_tool(k),
                           bg=C["panel"], width=54, height=28, radius=14,
                           font_size=9)
            b.pack(side="left", padx=(0, 3))
            self.tool_btns[key] = b

        self._sep(r1)
        for label, cmd in ((_T("撤销"), self.undo), (_T("重做"), self.redo)):
            PillButton(r1, label, cmd, bg=C["panel"], width=50, height=28,
                       radius=14, font_size=9).pack(side="left", padx=(0, 3))
        self._sep(r1)
        for label, cmd in ((_T("复制"), self.copy), (_T("保存"), self.save),
                           (_T("另存为"), self.save_as)):
            PillButton(r1, label, cmd, bg=C["panel"], width=54, height=28,
                       radius=14, font_size=9).pack(side="left", padx=(0, 3))
        PillButton(r1, _T("退出"), self._close, bg=C["panel"], width=50,
                   height=28, radius=14, font_size=9).pack(side="left")

        r2 = tk.Frame(self.bar, bg=C["panel"])
        r2.pack(padx=10, pady=(0, 8))
        self.swatches = []
        for c in COLORS:
            sw = tk.Canvas(r2, width=18, height=18, bg=C["panel"],
                           highlightthickness=0, bd=0, cursor="hand2")
            sw.create_oval(2, 2, 16, 16, fill=c, outline=C["border2"])
            sw._ring = sw.create_oval(0, 0, 18, 18, outline=C["accent"],
                                      width=2, state="hidden")
            sw.pack(side="left", padx=(0, 3), pady=6)
            sw.bind("<Button-1>", lambda e, cc=c: self._select_color(cc))
            self.swatches.append(sw)
        PillButton(r2, _T("更多…"), self._pick_color, bg=C["panel"], width=52,
                   height=26, radius=13, font_size=9).pack(side="left",
                                                           padx=(3, 0), pady=6)

        self._sep(r2)
        tk.Label(r2, text=_T("粗细"), bg=C["panel"], fg=C["subtle"],
                 font=(UI_FONT, 8)).pack(side="left", padx=(0, 4))
        self.width_btns = []
        for w in WIDTHS:
            b = PillButton(r2, str(w), lambda ww=w: self._select_width(ww),
                           bg=C["panel"], width=34, height=26, radius=13,
                           font_size=9)
            b.pack(side="left", padx=(0, 3), pady=6)
            self.width_btns.append((w, b))

        self._sep(r2)
        tk.Label(r2, text=_T("字号"), bg=C["panel"], fg=C["subtle"],
                 font=(UI_FONT, 8)).pack(side="left", padx=(0, 4))
        self.font_btns = []
        for n in FONT_SIZES:
            b = PillButton(r2, str(n), lambda nn=n: self._select_font(nn),
                           bg=C["panel"], width=34, height=26, radius=13,
                           font_size=9)
            b.pack(side="left", padx=(0, 3), pady=6)
            self.font_btns.append((n, b))

        self.lbl_tip = tk.Label(r2, text="", bg=C["panel"], fg=C["faint"],
                                font=(UI_FONT, 8))
        self.lbl_tip.pack(side="left", padx=(10, 0))

    def _raise_bar(self):
        try:
            self.bar.lift()
        except Exception:
            pass

    def _sep(self, parent):
        tk.Frame(parent, bg=C["border2"], width=1).pack(side="left", fill="y",
                                                        padx=8, pady=8)

    def _bind_keys(self):
        self.bind("<Escape>", self._on_escape)
        self.bind("<Control-z>", lambda e: self.undo())
        self.bind("<Control-y>", lambda e: self.redo())
        self.bind("<Control-s>", lambda e: self.save())
        self.bind("<Control-S>", lambda e: self.save_as())
        self.bind("<Control-c>", lambda e: self.copy())
        self.bind("<Delete>", lambda e: self.undo())

    # ---------------- 选项 ----------------
    def _mark(self, btns, active):
        for val, b in btns:
            on = (val == active)
            b._fill = C["accent_soft"] if on else C["bg"]
            b._border = C["accent"] if on else C["border2"]
            b.itemconfigure(b._rect, fill=b._fill, outline=b._border)

    def _select_tool(self, key):
        self.tool = key
        self._mark(list(self.tool_btns.items()), key)
        cursor = {"text": "xterm", "eraser": "dotbox"}.get(key, "pencil")
        self.cv.configure(cursor=cursor)
        self.lbl_tip.configure(
            text=_T("白板擦：擦掉笔迹，露出桌面") if key == "eraser" else "")

    def _select_color(self, c):
        self.color = c
        for sw, cc in zip(self.swatches, COLORS):
            sw.itemconfigure(sw._ring, state="normal" if cc == c else "hidden")

    def _pick_color(self):
        from tkinter import colorchooser
        try:
            _rgb, hx = colorchooser.askcolor(color=self.color, parent=self,
                                             title=_T("选择颜色"))
        except Exception:
            return
        if hx:
            self.color = hx.upper()
            for sw in self.swatches:
                sw.itemconfigure(sw._ring, state="hidden")

    def _select_width(self, w):
        self.width = w
        self._mark(self.width_btns, w)

    def _select_font(self, n):
        self.font_size = n
        self._mark(self.font_btns, n)

    # ---------------- 鼠标 ----------------
    def _press(self, e):
        if self._entry is not None:
            self._commit_text()
        if self.tool == "text":
            self._start_text(e.x, e.y)
            return
        self._drag = (e.x, e.y)
        self._pen_pts = [(e.x, e.y)]
        self._preview = None

    def _motion(self, e):
        if self._drag is None:
            return
        x1, y1 = self._drag
        x2, y2 = e.x, e.y
        if self._preview:
            self.cv.delete(self._preview)
            self._preview = None
        col = self.color
        wd = max(1, self.width)
        if self.tool in ("rect", "ellipse"):
            if self.tool == "rect":
                self._preview = self.cv.create_rectangle(
                    x1, y1, x2, y2, outline=col, width=wd)
            else:
                self._preview = self.cv.create_oval(x1, y1, x2, y2,
                                                    outline=col, width=wd)
        elif self.tool in ("line", "arrow"):
            self._preview = self.cv.create_line(
                x1, y1, x2, y2, fill=col, width=wd,
                arrow="last" if self.tool == "arrow" else "none",
                arrowshape=(14, 16, 6))
        elif self.tool == "pen":
            self._pen_pts.append((x2, y2))
            flat = [v for p in self._pen_pts for v in p]
            self._preview = self.cv.create_line(
                flat, fill=col, width=wd, smooth=True,
                capstyle="round", joinstyle="round")
        elif self.tool == "eraser":
            self._pen_pts.append((x2, y2))
            flat = [v for p in self._pen_pts for v in p]
            self._preview = self.cv.create_line(
                flat, fill="#FFFFFF", width=wd * 2, capstyle="round",
                joinstyle="round", stipple="gray50")
        elif self.tool in ("star", "triangle"):
            pts = (SH.star_points([x1, y1, x2, y2])
                   if self.tool == "star" else SH.tri_points([x1, y1, x2, y2]))
            flat = [v for p in pts for v in p]
            self._preview = self.cv.create_polygon(
                flat, outline=col, fill="", width=wd)
        elif self.tool == "check":
            pts = SH.check_points([x1, y1, x2, y2])
            self._preview = self.cv.create_line(
                [v for p in pts for v in p], fill=col,
                width=max(3, wd + 2), capstyle="round", joinstyle="round")
        elif self.tool == "cross":
            segs = SH.cross_points([x1, y1, x2, y2])
            self._preview = self.cv.create_line(
                [v for s in segs for p in s for v in p], fill=col,
                width=max(3, wd + 2), capstyle="round")

    def _release(self, e):
        if self._drag is None:
            return
        x1, y1 = self._drag
        x2, y2 = e.x, e.y
        self._drag = None
        if self._preview:
            self.cv.delete(self._preview)
            self._preview = None

        if self.tool == "pen":
            pts = list(self._pen_pts)
            self._pen_pts = []
            if len(pts) >= 2:
                self._add(dict(kind="pen", color=self.color,
                               width=self.width, pts=pts))
            return
        if self.tool == "eraser":
            pts = list(self._pen_pts)
            self._pen_pts = []
            if len(pts) >= 2:
                self._add(dict(kind="erase", width=self.width, pts=pts))
            return

        if abs(x2 - x1) < 3 and abs(y2 - y1) < 3:
            return
        if self.tool in ("rect", "ellipse", "star", "triangle",
                         "check", "cross"):
            self._add(dict(kind=self.tool, color=self.color,
                           width=self.width, pts=[(x1, y1), (x2, y2)]))
        elif self.tool in ("line", "arrow"):
            self._add(dict(kind=self.tool, color=self.color,
                           width=self.width, pts=[(x1, y1), (x2, y2)]))

    # ---------------- 画模型 ----------------
    def _paint(self, sh):
        ids = []
        k = sh["kind"]
        col = sh.get("color", self.color)
        wd = max(1, int(sh.get("width", self.width)))
        if k in ("rect", "ellipse"):
            (x1, y1), (x2, y2) = sh["pts"]
            fn = self.cv.create_rectangle if k == "rect" else self.cv.create_oval
            ids.append(fn(x1, y1, x2, y2, outline=col, width=wd))
        elif k in ("line", "arrow"):
            (x1, y1), (x2, y2) = sh["pts"]
            ids.append(self.cv.create_line(
                x1, y1, x2, y2, fill=col, width=wd,
                arrow="last" if k == "arrow" else "none",
                arrowshape=(14, 16, 6)))
        elif k == "pen":
            ids.append(self.cv.create_line(
                [v for p in sh["pts"] for v in p], fill=col, width=wd,
                smooth=True, capstyle="round", joinstyle="round"))
        elif k in ("star", "triangle"):
            (x1, y1), (x2, y2) = sh["pts"]
            pts = (SH.star_points([x1, y1, x2, y2]) if k == "star"
                   else SH.tri_points([x1, y1, x2, y2]))
            ids.append(self.cv.create_polygon(
                [v for p in pts for v in p], outline=col, fill="", width=wd))
        elif k == "check":
            (x1, y1), (x2, y2) = sh["pts"]
            ids.append(self.cv.create_line(
                [v for p in SH.check_points([x1, y1, x2, y2]) for v in p],
                fill=col, width=max(3, wd + 2), capstyle="round",
                joinstyle="round"))
        elif k == "cross":
            (x1, y1), (x2, y2) = sh["pts"]
            ids.append(self.cv.create_line(
                [v for s in SH.cross_points([x1, y1, x2, y2])
                 for p in s for v in p],
                fill=col, width=max(3, wd + 2), capstyle="round"))
        elif k == "erase":
            photo, pos = self._erase_patch(sh)
            if photo is not None:
                sh["_photo"] = photo
                ids.append(self.cv.create_image(pos[0], pos[1],
                                                image=photo, anchor="nw"))
        elif k == "text":
            x, y = sh["pts"][0]
            ids.append(self.cv.create_text(
                x, y, text=sh["text"], fill=col, anchor="nw",
                font=(UI_FONT, max(9, int(sh["size"])))))
        return ids

    def _erase_patch(self, sh):
        """把橡皮路径覆盖的底图裁出来做遮罩，贴回画布就是「擦掉笔迹」。"""
        wd = max(4, int(sh.get("width", self.width)) * 2)
        pts = sh["pts"]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        l = max(0, int(min(xs)) - wd - 2)
        t = max(0, int(min(ys)) - wd - 2)
        r = min(self.base.width, int(max(xs)) + wd + 2)
        b = min(self.base.height, int(max(ys)) + wd + 2)
        if r - l < 2 or b - t < 2:
            return None, (0, 0)
        patch = self.base.crop((l, t, r, b)).convert("RGBA")
        mask = Image.new("L", patch.size, 0)
        md = ImageDraw.Draw(mask)
        local = [(p[0] - l, p[1] - t) for p in pts]
        if len(local) == 1:
            x, y = local[0]
            md.ellipse([x - wd, y - wd, x + wd, y + wd], fill=255)
        else:
            md.line(local, fill=255, width=wd, joint="curve")
        patch.putalpha(mask)
        return S.pil_to_photo(patch), (l, t)

    def _add(self, sh):
        self._items.append(self._paint(sh))
        self.shapes.append(sh)
        self._redo.clear()
        self._dirty = True

    # ---------------- 文字 ----------------
    def _start_text(self, x, y):
        self._entry = tk.Entry(self.cv, bd=1, relief="solid", bg="#FFFFFF",
                               fg=self.color, font=(UI_FONT, self.font_size),
                               insertbackground=self.color)
        self._text_pos = (x, y)
        self.cv.create_window(x, y, window=self._entry, anchor="nw")
        self._entry.focus_set()
        self._entry.bind("<Return>", lambda e: self._commit_text())
        self._entry.bind("<Escape>", lambda e: self._cancel_text())

    def _cancel_text(self):
        if self._entry is not None:
            try:
                self._entry.destroy()
            except Exception:
                pass
            self._entry = None

    def _commit_text(self):
        if self._entry is None:
            return
        txt = self._entry.get().strip()
        self._cancel_text()
        if not txt:
            return
        x, y = self._text_pos
        self._add(dict(kind="text", color=self.color, width=self.width,
                       pts=[(x, y)], text=txt, size=self.font_size))

    # ---------------- 撤销 / 重做 ----------------
    def undo(self):
        if not self.shapes:
            return
        for i in self._items.pop():
            try:
                self.cv.delete(i)
            except Exception:
                pass
        self._redo.append(self.shapes.pop())
        self._dirty = True

    def redo(self):
        if not self._redo:
            return
        sh = self._redo.pop()
        self._items.append(self._paint(sh))
        self.shapes.append(sh)
        self._dirty = True

    # ---------------- 导出 ----------------
    def render(self):
        return SH.render(self.shapes, self.base)

    def copy(self):
        if winapi.set_clipboard_image(self.render()):
            self._toast(_T("已复制到剪贴板"))
        else:
            self._toast(_T("复制失败"))

    def save(self):
        path = S.save_shot(self.render(), self.folder, prefix=_T("白板"))
        if self.on_save_cb:
            self.on_save_cb(path)
        self._dirty = False
        self._toast(_T("已保存 ") + os.path.basename(path))
        return path

    def save_as(self):
        SaveAsDialog(self, self.render(), self.folder,
                     on_done=self.on_save_cb, toast=self.toast)
        self._dirty = False

    def _toast(self, msg):
        if self.toast:
            self.toast.show(msg)
        try:
            self.lbl_tip.configure(text=msg, fg=C["accent_dark"])
            self.after(2600, lambda: self.lbl_tip.configure(text="",
                                                            fg=C["faint"]))
        except Exception:
            pass

    # ---------------- 菜单 / 退出 ----------------
    def _menu(self, e):
        m = MacMenu(self, tearoff=0, font=(UI_FONT, 9))
        m.add_command(label=_T("复制到剪贴板"), command=self.copy)
        m.add_command(label=_T("保存到截图文件夹"), command=self.save)
        m.add_command(label=_T("另存为…"), command=self.save_as)
        m.add_separator()
        m.add_command(label=_T("撤销"), command=self.undo)
        m.add_command(label=_T("重做"), command=self.redo)
        m.add_separator()
        m.add_command(label=_T("退出白板"), command=self._close)
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()

    def _on_escape(self, _=None):
        """菜单开着时 Esc 只收菜单，不关整扇窗。"""
        if MacMenu.any_open():
            MacMenu.close_all()
            return "break"
        self._close()

    def _close(self):
        if self._dirty:
            from tkinter import messagebox
            try:
                ans = messagebox.askyesnocancel(
                    _T("Desk Toolbelt · 白板"), _T("白板上有没保存的板书，要保存吗？"),
                    parent=self)
            except Exception:
                ans = False
            if ans is None:
                return
            if ans:
                self.save()
        self._cancel_text()
        try:
            self.destroy()
        except Exception:
            pass
