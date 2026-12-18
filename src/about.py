# -*- coding: utf-8 -*-
"""关于 / 帮助窗口（自绘，macOS 风格，替代 Windows 原生对话框）。"""
from i18n import tr as _T
import os
import sys

import tkinter as tk
import tkinter.font as tkfont

import winapi
from widgets import C, UI_FONT, PillButton, no_taskbar, round_corners

ABOUT_W = 560
ABOUT_H = 660


def _icon_photo(size=64, master=None):
    """把 assets/icon.ico 转成 Tk 能用的图片；失败就返回 None。"""
    try:
        from PIL import Image, ImageTk
        path = winapi.resource_path("assets", "icon.ico")
        im = Image.open(path)
        im = im.resize((size, size), Image.LANCZOS)
        return ImageTk.PhotoImage(im, master=master)
    except Exception:
        return None


def _short_path(p, n=44):
    """路径太长就中间省略，免得把底部按钮顶出窗口。"""
    p = str(p or "")
    if len(p) <= n:
        return p
    head = p[:max(0, n // 3)]
    return head + "…" + p[-(n - len(head) - 1):]


class _Panel(tk.Frame):
    """浅灰圆角卡片。"""

    def __init__(self, master, bg=None):
        super().__init__(master, bg=C["panel"])
        self._bg = bg or C["bg"]

    def finish(self):
        round_corners(self, 12, fill=C["panel"], bg=self._bg)


def show_about(master, version, changelog, modules, data_path="",
               developer="LeoPeng", app_name="Desk Toolbelt"):
    """关于窗口：功能概述 + 开发者 + 版本说明。"""
    win = tk.Toplevel(master)
    win.title(_T("关于 %s") % app_name)
    win.configure(bg=C["bg"])
    win.resizable(False, False)
    try:
        win.transient(master)
    except Exception:
        pass
    try:
        win.iconbitmap(winapi.resource_path("assets", "icon.ico"))
    except Exception:
        pass
    no_taskbar(win)          # 对话框不占任务栏

    sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
    x = max(0, (sw - ABOUT_W) // 2)
    y = max(0, (sh - ABOUT_H) // 3)
    win.geometry("%dx%d+%d+%d" % (ABOUT_W, ABOUT_H, x, y))

    # ---- 头部 ----
    head = tk.Frame(win, bg=C["bg"])
    head.pack(side="top", fill="x", padx=26, pady=(22, 6))
    photo = _icon_photo(64, win)
    if photo is not None:
        lbl = tk.Label(head, image=photo, bg=C["bg"], bd=0)
        lbl.image = photo
        lbl.pack(side="left", padx=(0, 16))
    col = tk.Frame(head, bg=C["bg"])
    col.pack(side="left", anchor="w")
    tk.Label(col, text=app_name, bg=C["bg"], fg=C["text"],
             font=(UI_FONT, 22, "bold")).pack(anchor="w")
    tk.Label(col, text=_T("桌面小工具集 · 绿色便携版"), bg=C["bg"], fg=C["subtle"],
             font=(UI_FONT, 10)).pack(anchor="w", pady=(2, 0))
    tk.Label(col, text=_T("版本 %s") % version, bg=C["bg"], fg=C["accent"],
             font=(UI_FONT, 10, "bold")).pack(anchor="w", pady=(4, 0))

    # ---- 底部（先 pack，才不会被上面可伸缩的卡片挤掉）----
    foot = tk.Frame(win, bg=C["bg"])
    foot.pack(side="bottom", fill="x", padx=26, pady=(0, 18))

    # 按钮先占右边，剩下的宽度才给文字，长路径不会把按钮顶出窗口
    btns = tk.Frame(foot, bg=C["bg"])
    btns.pack(side="right", anchor="e")
    if data_path:
        PillButton(btns, _T("打开数据目录"),
                   lambda: winapi.open_folder(data_path), bg=C["bg"],
                   width=112, height=30, radius=15,
                   font_size=9).pack(side="left", padx=(0, 8))
    PillButton(btns, _T("关闭"), win.destroy, bg=C["bg"], width=76, height=30,
               radius=15, font_size=9, fill=C["accent"], fg=C["white"],
               border=C["accent"],
               hover_fill=C["accent_dark"]).pack(side="left")

    info = tk.Frame(foot, bg=C["bg"])
    info.pack(side="left", anchor="w", fill="x", expand=True)
    tk.Label(info, text=_T("开发者：%s") % developer, bg=C["bg"], fg=C["text"],
             font=(UI_FONT, 9, "bold")).pack(anchor="w")
    tk.Label(info, text=_T("Python 3 + tkinter · 单文件绿色版 · 不联网"),
             bg=C["bg"], fg=C["faint"], font=(UI_FONT, 8)).pack(anchor="w",
                                                                pady=(2, 0))
    if data_path:
        tk.Label(info, text=_T("数据目录：") + _short_path(data_path),
                 bg=C["bg"], fg=C["faint"], font=(UI_FONT, 8),
                 anchor="w").pack(anchor="w")

    # ---- 功能概述 ----
    p1 = _Panel(win)
    p1.pack(side="top", fill="x", padx=26, pady=(10, 8))
    inner = tk.Frame(p1, bg=C["panel"])
    inner.pack(fill="x", padx=16, pady=12)
    tk.Label(inner, text=_T("功能概述"), bg=C["panel"], fg=C["text"],
             font=(UI_FONT, 10, "bold")).pack(anchor="w")
    for _name, _desc in modules:
        name, desc = _T(_name), _T(_desc)
        row = tk.Frame(inner, bg=C["panel"])
        row.pack(fill="x", pady=(5, 0))
        tk.Label(row, text="·", bg=C["panel"], fg=C["accent"],
                 font=(UI_FONT, 10, "bold")).pack(side="left", anchor="n")
        tk.Label(row, text=name, bg=C["panel"], fg=C["text"],
                 font=(UI_FONT, 9, "bold"), width=8,
                 anchor="w").pack(side="left", anchor="n")
        tk.Label(row, text=desc, bg=C["panel"], fg=C["subtle"],
                 font=(UI_FONT, 9), anchor="w", justify="left",
                 wraplength=380).pack(side="left", fill="x", expand=True)
    p1.finish()

    # ---- 版本说明 ----
    p2 = _Panel(win)
    p2.pack(side="top", fill="both", expand=True, padx=26, pady=(0, 8))
    inner2 = tk.Frame(p2, bg=C["panel"])
    inner2.pack(fill="both", expand=True, padx=16, pady=12)
    tk.Label(inner2, text=_T("版本说明"), bg=C["panel"], fg=C["text"],
             font=(UI_FONT, 10, "bold")).pack(anchor="w")

    holder = tk.Frame(inner2, bg=C["panel"])
    holder.pack(fill="both", expand=True, pady=(6, 0))
    canvas = tk.Canvas(holder, bg=C["panel"], highlightthickness=0, bd=0,
                       height=150)
    vsb = tk.Scrollbar(holder, orient="vertical", command=canvas.yview,
                       width=10, bd=0, highlightthickness=0,
                       troughcolor=C["panel"], bg=C["scroll"], relief="flat")
    canvas.configure(yscrollcommand=vsb.set)
    canvas.pack(side="left", fill="both", expand=True)
    vsb.pack(side="right", fill="y")
    body = tk.Frame(canvas, bg=C["panel"])
    win_id = canvas.create_window((0, 0), window=body, anchor="nw")

    def _fit(_=None):
        canvas.configure(scrollregion=canvas.bbox("all"))
        canvas.itemconfigure(win_id, width=canvas.winfo_width())

    body.bind("<Configure>", _fit)
    canvas.bind("<Configure>", _fit)

    for i, (ver, date, notes) in enumerate(changelog):
        line = tk.Frame(body, bg=C["panel"])
        line.pack(fill="x", pady=(8 if i else 2, 0))
        tk.Label(line, text="v%s" % ver, bg=C["panel"],
                 fg=C["accent"] if i == 0 else C["text"],
                 font=(UI_FONT, 9, "bold")).pack(side="left")
        tk.Label(line, text=date, bg=C["panel"], fg=C["faint"],
                 font=(UI_FONT, 8)).pack(side="left", padx=(8, 0))
        if i == 0:
            tk.Label(line, text=_T("当前版本"), bg=C["accent_soft"], fg=C["accent"],
                     font=(UI_FONT, 8), padx=6).pack(side="left", padx=(8, 0))
        for n in notes:
            tk.Label(body, text="· " + n, bg=C["panel"], fg=C["subtle"],
                     font=(UI_FONT, 9), anchor="w", justify="left",
                     wraplength=440).pack(fill="x", padx=(10, 0))
    p2.finish()

    win.bind("<Escape>", lambda e: win.destroy())
    try:
        win.grab_set()
    except Exception:
        pass
    win.focus_force()
    return win


def show_help(master, title, rows, note=""):
    """快捷键 / 使用说明窗口：左键名右说明，两列对齐。"""
    rows = [(_T(k), _T(d)) for k, d in rows]
    title = _T(title)
    note = _T(note) if note else note
    win = tk.Toplevel(master)
    win.title(title)
    win.configure(bg=C["bg"])
    win.resizable(False, False)
    try:
        win.transient(master)
    except Exception:
        pass
    try:
        win.iconbitmap(winapi.resource_path("assets", "icon.ico"))
    except Exception:
        pass
    no_taskbar(win)          # 对话框不占任务栏

    f_key = tkfont.Font(family=UI_FONT, size=9)
    f_doc = tkfont.Font(family=UI_FONT, size=9)
    key_w = max([f_key.measure(k) for k, _d in rows] + [90]) + 26
    doc_w = min(360, max([f_doc.measure(d) for _k, d in rows] + [200]) + 20)
    w, h = key_w + doc_w + 60, 78 + len(rows) * 26 + (30 if note else 0)

    sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
    win.geometry("%dx%d+%d+%d" % (w, h, max(0, (sw - w) // 2),
                                  max(0, (sh - h) // 3)))

    tk.Label(win, text=title, bg=C["bg"], fg=C["text"],
             font=(UI_FONT, 13, "bold")).pack(anchor="w", padx=24, pady=(18, 2))
    tk.Frame(win, bg=C["border"], height=1).pack(fill="x", padx=24, pady=(6, 10))

    grid = tk.Frame(win, bg=C["bg"])
    grid.pack(fill="both", expand=True, padx=24)
    grid.columnconfigure(0, minsize=key_w)
    for i, (k, d) in enumerate(rows):
        tk.Label(grid, text=k, bg=C["bg"], fg=C["accent"],
                 font=(UI_FONT, 9, "bold"), anchor="w").grid(
            row=i, column=0, sticky="w", pady=3)
        tk.Label(grid, text=d, bg=C["bg"], fg=C["text"],
                 font=(UI_FONT, 9), anchor="w").grid(
            row=i, column=1, sticky="w", padx=(12, 0), pady=3)

    if note:
        tk.Label(win, text=note, bg=C["bg"], fg=C["faint"],
                 font=(UI_FONT, 8), anchor="w", justify="left",
                 wraplength=w - 48).pack(fill="x", padx=24, pady=(8, 0))

    foot = tk.Frame(win, bg=C["bg"])
    foot.pack(side="bottom", fill="x", padx=24, pady=14)
    PillButton(foot, _T("知道了"), win.destroy, bg=C["bg"], width=88, height=30,
               radius=15, font_size=9, fill=C["accent"], fg=C["white"],
               border=C["accent"],
               hover_fill=C["accent_dark"]).pack(side="right")
    win.bind("<Escape>", lambda e: win.destroy())
    win.focus_force()
    return win


if __name__ == "__main__":
    root = tk.Tk()
    root.withdraw()
    show_about(root, "2.4",
               [("2.4", "2026-12-02", [_T("演示条目一"), _T("演示条目二")])],
               [(_T("计算稿纸"), _T("逐行算式实时求值"))],
               data_path=os.path.dirname(os.path.abspath(sys.argv[0])))
    root.mainloop()
