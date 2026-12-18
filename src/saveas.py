# -*- coding: utf-8 -*-
"""
另存为对话框

- 格式：PNG / JPEG / BMP / WEBP / GIF
- 尺寸：原始尺寸 / 1024×1024（默认，电商主图规格） / 自定义
- 非原始尺寸时按等比缩放放入目标画布，空白补白边，不裁剪内容
- JPEG / WEBP 可调质量
"""
from i18n import tr as _T
import os
import tkinter as tk
from tkinter import filedialog

from PIL import Image

from widgets import C, UI_FONT, PillButton

# (显示名, 扩展名, PIL 保存格式)
FORMATS = [
    (_T("PNG（无损·推荐）"), "png", "PNG"),
    (_T("JPEG（体积小）"), "jpg", "JPEG"),
    (_T("WEBP（体积最小）"), "webp", "WEBP"),
    (_T("BMP（无压缩）"), "bmp", "BMP"),
    (_T("GIF（256 色）"), "gif", "GIF"),
]

DEFAULT_SIZE = (1024, 1024)
QUALITIES = [60, 75, 90, 100]


def fit_into(img, size, bg=(255, 255, 255)):
    """等比缩放放入 size，居中，空白补 bg。"""
    tw, th = max(1, int(size[0])), max(1, int(size[1]))
    w, h = img.size
    if (w, h) == (tw, th):
        return img.convert("RGB")
    scale = min(tw / float(w), th / float(h))
    nw = max(1, int(round(w * scale)))
    nh = max(1, int(round(h * scale)))
    out = Image.new("RGB", (tw, th), bg)
    out.paste(img.convert("RGB").resize((nw, nh), Image.LANCZOS),
              ((tw - nw) // 2, (th - nh) // 2))
    return out


def export(img, path, fmt, quality=90):
    """按 fmt 把 img 存到 path。GIF 会转调色板。"""
    im = img.convert("RGB")
    if fmt == "JPEG":
        im.save(path, format="JPEG", quality=int(quality), optimize=True)
    elif fmt == "WEBP":
        im.save(path, format="WEBP", quality=int(quality), method=4)
    elif fmt == "GIF":
        im.convert("P", palette=Image.ADAPTIVE, colors=256).save(
            path, format="GIF", optimize=True)
    elif fmt == "BMP":
        im.save(path, format="BMP")
    else:
        im.save(path, format="PNG", optimize=True)
    return path


class SaveAsDialog(tk.Toplevel):
    """img 为 PIL.Image；on_done(path) 在保存成功后回调。"""

    def __init__(self, master, img, folder, on_done=None, toast=None):
        super().__init__(master)
        self.img = img
        self.folder = folder
        self.on_done = on_done
        self.toast = toast
        self.result = None

        self.title(_T("另存为"))
        self.configure(bg=C["bg"])
        self.resizable(False, False)
        self.transient(master)
        try:
            self.attributes("-topmost", True)
        except Exception:
            pass

        body = tk.Frame(self, bg=C["bg"])
        body.pack(padx=22, pady=18)

        tk.Label(body, text=_T("另存为"), bg=C["bg"], fg=C["text"],
                 font=(UI_FONT, 12, "bold")).pack(anchor="w")
        tk.Label(body, text=_T("原图 %d × %d") % img.size, bg=C["bg"],
                 fg=C["subtle"], font=(UI_FONT, 9)).pack(anchor="w",
                                                         pady=(2, 12))

        # ---------- 格式 ----------
        row1 = tk.Frame(body, bg=C["bg"])
        row1.pack(fill="x", pady=(0, 10))
        tk.Label(row1, text=_T("格式"), bg=C["bg"], fg=C["text"],
                 font=(UI_FONT, 9), width=6, anchor="w").pack(side="left")
        self.v_fmt = tk.StringVar(value=FORMATS[0][0])
        self._fmt_row = tk.Frame(row1, bg=C["bg"])
        self._fmt_row.pack(side="left", fill="x", expand=True)
        self._fmt_btns = []
        for i, (label, _ext, _f) in enumerate(FORMATS):
            short = label.split("（")[0]
            b = PillButton(self._fmt_row, short,
                           lambda l=label: self._set_fmt(l),
                           bg=C["bg"], width=58, height=28, radius=14,
                           font_size=9)
            b.pack(side="left", padx=(0, 4))
            self._fmt_btns.append((label, b))

        # ---------- 尺寸 ----------
        row2 = tk.Frame(body, bg=C["bg"])
        row2.pack(fill="x", pady=(0, 6))
        tk.Label(row2, text=_T("尺寸"), bg=C["bg"], fg=C["text"],
                 font=(UI_FONT, 9), width=6, anchor="w").pack(side="left")
        self.v_size = tk.StringVar(value="1024×1024")
        self._size_btns = []
        for label, val in ((_T("原始尺寸"), "origin"),
                           ("1024×1024", "1024"),
                           (_T("自定义"), "custom")):
            b = PillButton(row2, label, lambda v=val: self._set_size(v),
                           bg=C["bg"], width=88, height=28, radius=14,
                           font_size=9)
            b.pack(side="left", padx=(0, 4))
            self._size_btns.append((val, b))

        # ---------- 自定义尺寸输入 ----------
        row3 = tk.Frame(body, bg=C["bg"])
        row3.pack(fill="x", pady=(0, 4))
        self.f_w = self._num_entry(row3, _T("宽"), 1024)
        self.f_h = self._num_entry(row3, _T("高"), 1024)
        tk.Label(row3, text=_T("留空按原图比例补白"), bg=C["bg"], fg=C["faint"],
                 font=(UI_FONT, 8)).pack(side="left", padx=(8, 0))

        # ---------- 质量 ----------
        row4 = tk.Frame(body, bg=C["bg"])
        row4.pack(fill="x", pady=(2, 10))
        tk.Label(row4, text=_T("质量"), bg=C["bg"], fg=C["text"],
                 font=(UI_FONT, 9), width=6, anchor="w").pack(side="left")
        self.v_q = tk.IntVar(value=90)
        self._q_enabled = True
        self._q_btns = []
        for q in QUALITIES:
            b = PillButton(row4, str(q), lambda qq=q: self._set_quality(qq),
                           bg=C["bg"], width=40, height=26, radius=13,
                           font_size=9)
            b.pack(side="left", padx=(0, 4))
            self._q_btns.append((q, b))
        tk.Label(row4, text=_T("仅 JPEG / WEBP 有效"), bg=C["bg"], fg=C["faint"],
                 font=(UI_FONT, 8)).pack(side="left", padx=(6, 0))

        # ---------- 底部 ----------
        foot = tk.Frame(body, bg=C["bg"])
        foot.pack(fill="x", pady=(14, 0))
        PillButton(foot, _T("存到截图文件夹"), self._quick_save, bg=C["bg"],
                   width=120, height=30, radius=15, font_size=9).pack(side="left")
        PillButton(foot, _T("取消"), self._close, bg=C["bg"], width=64,
                   height=30, radius=15, font_size=9).pack(side="right")
        PillButton(foot, _T("保存…"), self._save, bg=C["bg"], width=72,
                   height=30, radius=15, font_size=9).pack(side="right",
                                                           padx=(0, 6))

        self._set_fmt(FORMATS[0][0])
        self._set_size("1024")
        self.bind("<Escape>", lambda e: self._close())
        self.bind("<Return>", lambda e: self._save())
        self._center(master)

    # ---------- 小控件 ----------
    def _num_entry(self, parent, label, default):
        tk.Label(parent, text=label, bg=C["bg"], fg=C["subtle"],
                 font=(UI_FONT, 9)).pack(side="left", padx=(6, 2))
        v = tk.StringVar(value=str(default))
        e = tk.Entry(parent, textvariable=v, width=6, bd=1, relief="solid",
                     bg=C["panel"], fg=C["text"], font=(UI_FONT, 9),
                     justify="center", highlightthickness=0)
        e.pack(side="left", ipady=2)
        return v

    def _center(self, master):
        try:
            self.update_idletasks()
            w, h = self.winfo_width(), self.winfo_height()
            x = master.winfo_rootx() + (master.winfo_width() - w) // 2
            y = master.winfo_rooty() + (master.winfo_height() - h) // 3
            self.geometry("+%d+%d" % (max(0, x), max(0, y)))
        except Exception:
            pass

    # ---------- 状态 ----------
    def _paint_btns(self, btns, active):
        for val, b in btns:
            on = (val == active)
            b._fill = C["accent_soft"] if on else C["bg"]
            b._border = C["accent"] if on else C["border2"]
            b.itemconfigure(b._rect, fill=b._fill, outline=b._border)

    def _set_fmt(self, label):
        self.v_fmt.set(label)
        self._paint_btns(self._fmt_btns, label)
        self._q_enabled = label.split("（")[0] in ("JPEG", "WEBP")
        self._paint_quality()

    def _set_size(self, val):
        self.v_size.set(val)
        self._paint_btns(self._size_btns, val)

    def _set_quality(self, q):
        if not self._q_enabled:
            return
        self.v_q.set(q)
        self._paint_quality()

    def _paint_quality(self):
        for q, b in self._q_btns:
            on = self._q_enabled and q == self.v_q.get()
            b._fill = C["accent_soft"] if on else C["bg"]
            b._border = C["accent"] if on else C["border2"]
            b.itemconfigure(b._rect, fill=b._fill, outline=b._border)
            b.set_enabled(self._q_enabled)

    # ---------- 输出 ----------
    def _fmt_tuple(self):
        for label, ext, f in FORMATS:
            if label == self.v_fmt.get():
                return ext, f
        return "png", "PNG"

    def _target_size(self):
        v = self.v_size.get()
        if v == "origin":
            return self.img.size
        if v == "1024":
            return DEFAULT_SIZE
        try:
            w = int((self.f_w.get() or "").strip() or 1024)
            h = int((self.f_h.get() or "").strip() or 1024)
        except ValueError:
            return DEFAULT_SIZE
        return (max(1, min(w, 20000)), max(1, min(h, 20000)))

    def _output_image(self):
        return fit_into(self.img, self._target_size())

    def _quick_save(self):
        """直接存到截图文件夹，不弹文件对话框。"""
        from screenshot import save_shot
        ext, fmt = self._fmt_tuple()
        im = self._output_image()
        path = save_shot(im, self.folder, prefix=_T("截图"))
        if ext != "png":                       # save_shot 固定存 png，转成目标格式
            base = os.path.splitext(path)[0] + "." + ext
            export(im, base, fmt, self.v_q.get())
            try:
                os.remove(path)
            except OSError:
                pass
            path = base
        self._done(path)

    def _save(self):
        ext, fmt = self._fmt_tuple()
        size = self._target_size()
        name = "%s_%dx%d.%s" % (_T("截图"), size[0], size[1], ext)
        try:
            path = filedialog.asksaveasfilename(
                parent=self, title=_T("另存为"),
                initialdir=self.folder, initialfile=name,
                defaultextension="." + ext,
                filetypes=[(fmt, "*." + ext), (_T("所有文件"), "*.*")])
        except Exception:
            path = ""
        if not path:
            return
        if not path.lower().endswith("." + ext):
            path = os.path.splitext(path)[0] + "." + ext
        try:
            export(self._output_image(), path, fmt, self.v_q.get())
        except Exception as e:
            if self.toast:
                self.toast.show(_T("保存失败：%s") % e)
            return
        self._done(path)

    def _done(self, path):
        self.result = path
        if self.on_done:
            self.on_done(path)
        if self.toast:
            self.toast.show(_T("已保存 ") + os.path.basename(path))
        self._close()

    def _close(self):
        try:
            self.destroy()
        except Exception:
            pass
