# -*- coding: utf-8 -*-
"""贴图窗口：把截图钉在屏幕最上层，可拖动、可缩放。"""
from i18n import tr as _T
import os
import tkinter as tk

from PIL import Image

import screenshot as S
from widgets import C, MacMenu, UI_FONT, no_taskbar

# 所有贴图窗口，方便统一关闭
PINS = []


class PinWindow(tk.Toplevel):
    def __init__(self, master, img, folder=None, toast=None):
        super().__init__(master)
        self.base = img.convert("RGB")
        self.folder = folder
        self.toast = toast
        self._zoom = 1.0
        self._drag = None

        self.overrideredirect(True)
        try:
            self.attributes("-topmost", True)
        except Exception:
            pass
        no_taskbar(self)          # 贴图窗口不进任务栏

        w, h = self.base.size
        # 太大的图先缩到屏幕的 60%
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        if w > sw * 0.6 or h > sh * 0.6:
            self._zoom = min(sw * 0.6 / w, sh * 0.6 / h)
        self._disp_w = max(24, int(w * self._zoom))
        self._disp_h = max(24, int(h * self._zoom))

        self.cv = tk.Canvas(self, width=self._disp_w, height=self._disp_h,
                            highlightthickness=1, highlightbackground=C["accent"],
                            bd=0, bg=C["white"], cursor="fleur")
        self.cv.pack()
        self._photo = None
        self._paint()

        # 放在鼠标所在位置附近（按虚拟屏坐标，多显示器也对）
        vx, vy, vw, vh = S.virtual_screen()
        px, py = self.winfo_pointerx(), self.winfo_pointery()
        x = max(vx, min(px - self._disp_w // 2, vx + vw - self._disp_w))
        y = max(vy, min(py - self._disp_h // 2, vy + vh - self._disp_h))
        self.geometry("%dx%d+%d+%d" % (self._disp_w + 2, self._disp_h + 2, x, y))

        self.cv.bind("<Button-1>", self._press)
        self.cv.bind("<B1-Motion>", self._drag_move)
        self.cv.bind("<ButtonRelease-1>", self._release)
        self.cv.bind("<Double-Button-1>", lambda e: self.close())
        self.cv.bind("<MouseWheel>", self._wheel)
        self.cv.bind("<Button-3>", self._menu)
        self.bind("<Escape>", self._on_escape)
        self.bind("<Control-c>", lambda e: self.copy())
        PINS.append(self)

    # ---------- 绘制 ----------
    def _paint(self):
        im = self.base
        if abs(self._zoom - 1.0) > 0.001:
            im = self.base.resize((self._disp_w, self._disp_h), Image.LANCZOS)
        self._photo = S.pil_to_photo(im)
        self.cv.delete("all")
        self.cv.create_image(0, 0, image=self._photo, anchor="nw")
        self.cv.configure(width=self._disp_w, height=self._disp_h)
        self.geometry("%dx%d" % (self._disp_w + 2, self._disp_h + 2))

    # ---------- 交互 ----------
    def _press(self, e):
        self._drag = (e.x_root, e.y_root, self.winfo_x(), self.winfo_y())

    def _drag_move(self, e):
        if not self._drag:
            return
        sx, sy, wx, wy = self._drag
        self.geometry("+%d+%d" % (wx + e.x_root - sx, wy + e.y_root - sy))

    def _release(self, e):
        if not self._drag:
            return
        self._drag = None
        self._keep_visible()

    def _keep_visible(self):
        """拖到屏幕外时拉回，保证至少留一条边能抓回来。"""
        try:
            vx, vy, vw, vh = S.virtual_screen()
            x, y = self.winfo_x(), self.winfo_y()
            w, h = self.winfo_width(), self.winfo_height()
            nx = min(max(x, vx - w + 40), vx + vw - 40)
            ny = min(max(y, vy - h + 40), vy + vh - 40)
            if (nx, ny) != (x, y):
                self.geometry("+%d+%d" % (nx, ny))
        except Exception:
            pass

    def _wheel(self, e):
        step = 0.1 if e.delta > 0 else -0.1
        z = max(0.1, min(6.0, self._zoom + step))
        if abs(z - self._zoom) < 1e-6:
            return
        self._zoom = z
        self._disp_w = max(16, int(self.base.width * z))
        self._disp_h = max(16, int(self.base.height * z))
        self._paint()

    def _menu(self, e):
        m = MacMenu(self, tearoff=0, font=(UI_FONT, 9))
        m.add_command(label=_T("复制图片"), command=self.copy)
        if self.folder:
            m.add_command(label=_T("保存到截图文件夹"), command=self.save)
            m.add_command(label=_T("另存为…"), command=self.save_as)
        m.add_separator()
        m.add_command(label=_T("左转 90°"), command=lambda: self.rotate(270))
        m.add_command(label=_T("右转 90°"), command=lambda: self.rotate(90))
        m.add_separator()
        m.add_command(label=_T("原始大小"), command=self._reset_zoom)
        m.add_command(label=_T("关闭贴图"), command=self.close)
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()

    def rotate(self, deg):
        """顺时针旋转贴图（deg = 90 / 180 / 270）。"""
        if deg not in (90, 180, 270):
            return
        self.base = self.base.rotate(-deg, expand=True)
        self._disp_w = max(16, int(self.base.width * self._zoom))
        self._disp_h = max(16, int(self.base.height * self._zoom))
        self._paint()
        self._keep_visible()

    def _reset_zoom(self):
        self._zoom = 1.0
        self._disp_w, self._disp_h = self.base.size
        self._paint()

    # ---------- 动作 ----------
    def copy(self):
        import winapi
        if winapi.set_clipboard_image(self.base):
            if self.toast:
                self.toast.show(_T("已复制贴图"))
        elif self.toast:
            self.toast.show(_T("复制失败"))

    def save(self):
        if not self.folder:
            return
        p = S.save_shot(self.base, self.folder)
        if self.toast:
            self.toast.show(_T("已保存 ") + os.path.basename(p))

    def save_as(self):
        from saveas import SaveAsDialog
        SaveAsDialog(self, self.base, self.folder or os.getcwd(),
                     toast=self.toast)

    def _on_escape(self, _=None):
        """菜单开着时 Esc 只收菜单，不关整扇窗。"""
        if MacMenu.any_open():
            MacMenu.close_all()
            return "break"
        self.close()

    def close(self):
        try:
            PINS.remove(self)
        except ValueError:
            pass
        try:
            self.destroy()
        except Exception:
            pass
