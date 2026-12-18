# -*- coding: utf-8 -*-
"""剪贴板虚拟列表（ClipList）。

为什么不用「每条记录一组 Frame/Label」：
- 几百条记录 = 几千个 Tk 子窗口，每次刷新全部重建，Tk 布局要跑很久，
  期间窗口无法重绘（黑框/白块），复制长文本后尤其明显；
- 每条都要重新解码缩略图、重新 measure 文本，越用越卡。

现在改成单个 Canvas 自绘 + 虚拟滚动：
- 只绘制视口内的行（约 10 行），几百上千条也是常数开销；
- 缩略图按需加载 + LRU 缓存（最多 60 张）；
- 每行右侧独立三个按钮：置顶 / 定位文件 / 删除；
- 整行点击回调 on_pick，右键回调 on_menu。
"""
from i18n import tr as _T
import json
import os
from collections import OrderedDict
from datetime import datetime

import tkinter as tk
import tkinter.font as tkfont

from PIL import Image, ImageTk

import widgets as W
from widgets import C, round_pts

ROW_H = 62
IMG_H = 96
BTN = 28
BTN_GAP = 30
THUMB_W, THUMB_H = 72, 54
THUMB_CACHE = 60

# 颜色一律在绘制时从 C 读取（C 会被 apply_theme 原地更新，切换主题后重建即生效）


def _fmt_time(s):
    try:
        dt = datetime.strptime(s, "%Y-%m-%d %H:%M:%S")
    except Exception:
        return s or ""
    today = datetime.now().date()
    if dt.date() == today:
        return _T("今天 ") + dt.strftime("%H:%M")
    if dt.year == today.year:
        return dt.strftime("%m/%d %H:%M")
    return dt.strftime("%Y/%m/%d")


def file_names(extra):
    """文件记录：JSON 路径数组 → 「a、b、c 等 N 个」。"""
    try:
        paths = json.loads(extra)
    except Exception:
        return extra or ""
    if not isinstance(paths, list):
        return extra or ""
    names = [os.path.basename(p) or p for p in paths[:4]]
    more = "" if len(paths) <= 4 else _T(" 等 %d 个") % len(paths)
    return "、".join(names) + more


class ClipList(tk.Canvas):
    def __init__(self, master, base_dir, on_pick=None, on_pin=None,
                 on_locate=None, on_delete=None, on_menu=None, bg=None):
        bg = bg or C["bg"]
        super().__init__(master, bg=bg, highlightthickness=0, bd=0,
                         yscrollincrement=20, takefocus=0)
        self._bg = bg
        self._base_dir = base_dir
        self._on_pick = on_pick
        self._on_pin = on_pin
        self._on_locate = on_locate
        self._on_delete = on_delete
        self._on_menu = on_menu

        self._items = []
        self._layout = []
        self._total_h = 0
        self._btn_rects = []
        self._hover_row = -1
        self._hover_btn = None
        self._redraw_job = None
        self._sb = None
        self._thumbs = OrderedDict()
        self._fit_cache = {}

        self._f_body = tkfont.Font(family=W.UI_FONT, size=10)
        self._f_small = tkfont.Font(family=W.UI_FONT, size=8)
        self._f_icon = tkfont.Font(family=W.ICON_FONT, size=10)
        self._f_icon8 = tkfont.Font(family=W.ICON_FONT, size=8)

        self.bind("<Configure>", self._on_configure)
        self.bind("<Motion>", self._on_motion)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Button-1>", self._on_click)
        self.bind("<Button-3>", self._on_rclick)
        self.bind("<MouseWheel>", self._on_wheel)

    # ---------- 外部接口 ----------
    def attach_scrollbar(self, sb):
        self._sb = sb
        self.configure(yscrollcommand=self._on_yscroll)

    def set_items(self, items, keep_scroll=False):
        self._items = list(items or [])
        self._layout = []
        y = 6
        for it in self._items:
            h = IMG_H if (it.get("kind") or "text") == "image" else ROW_H
            self._layout.append((y, h))
            y += h
        self._total_h = y + 8
        self._hover_row = -1
        self._hover_btn = None
        w = max(1, self.winfo_width())
        h = max(1, self.winfo_height())
        self.configure(scrollregion=(0, 0, w, max(self._total_h, h)))
        if not keep_scroll:
            self.yview_moveto(0)
        self._redraw()

    def items(self):
        return self._items

    # ---------- 滚动 ----------
    def _on_yscroll(self, first, last):
        if self._sb is not None:
            try:
                self._sb.set(first, last)
            except Exception:
                pass
        self._schedule_redraw()

    def _schedule_redraw(self):
        if self._redraw_job is None:
            try:
                self._redraw_job = self.after_idle(self._redraw)
            except Exception:
                self._redraw_job = None

    def _on_configure(self, e):
        self.configure(scrollregion=(0, 0, max(1, e.width),
                                     max(self._total_h, e.height)))
        self._schedule_redraw()

    def _on_wheel(self, e):
        d = int(-e.delta / 120) if e.delta else 0
        if d == 0:
            d = -1 if e.delta > 0 else 1
        self.yview_scroll(d * 3, "units")
        return "break"

    # ---------- 绘制 ----------
    def _redraw(self):
        self._redraw_job = None
        if not self.winfo_exists():
            return
        self.delete("row")
        self._btn_rects = []
        w = max(1, self.winfo_width())
        h = max(1, self.winfo_height())
        if not self._items:
            self.create_text(w // 2, h // 2 - 12, text=_T("还没有记录"),
                             font=self._f_body, fill=C["faint"], tags="row")
            self.create_text(w // 2, h // 2 + 14,
                             text=_T("复制的文字、图片、文件都会自动出现在这里"),
                             font=self._f_small, fill=C["faint"], tags="row")
            return
        top = self.canvasy(0)
        bot = top + h
        for i, (y, rh) in enumerate(self._layout):
            if y + rh < top:
                continue
            if y > bot:
                break
            self._draw_row(i, y, rh, w)

    def _fit(self, text, px, font):
        text = text or ""
        px = int(px)
        if px <= 12:
            return ""
        key = (text, px, font is self._f_body)
        hit = self._fit_cache.get(key)
        if hit is not None:
            return hit
        if font.measure(text) <= px:
            res = text
        else:
            lo, hi = 0, len(text)
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if font.measure(text[:mid] + "…") <= px:
                    lo = mid
                else:
                    hi = mid - 1
            res = text[:lo] + "…"
        if len(self._fit_cache) > 600:
            self._fit_cache.clear()
        self._fit_cache[key] = res
        return res

    def _draw_head(self, it, kind, x, cy, limit):
        hx = x
        if it.get("pinned"):
            self.create_text(hx, cy, text=W.ICONS["pin"], font=self._f_icon8,
                             fill=C["accent"], anchor="w", tags="row")
            hx += 15
        tstr = _fmt_time(it.get("created_at"))
        self.create_text(hx, cy, text=tstr, font=self._f_small, fill=C["faint"],
                         anchor="w", tags="row")
        hx += self._f_small.measure(tstr) + 8
        badge = {"image": _T("图片"), "files": _T("文件")}.get(kind)
        if badge:
            self.create_text(hx, cy, text=badge, font=self._f_small, fill=C["accent"],
                             anchor="w", tags="row")
            hx += self._f_small.measure(badge) + 8
        meta = it.get("meta") or ""
        left = limit - (hx - x)
        if meta and left > 30:
            self.create_text(hx, cy, text=self._fit(meta, left, self._f_small),
                             font=self._f_small, fill=C["faint"], anchor="w", tags="row")

    def _draw_row(self, i, y, rh, w):
        it = self._items[i]
        kind = it.get("kind") or "text"
        hover = (i == self._hover_row)
        if hover:
            self.create_polygon(round_pts(8, y + 2, w - 8, y + rh - 2, 10),
                                smooth=True, fill=C["hover"], outline="", tags="row")
        x0 = 18
        btn_left = w - 12 - (3 * BTN_GAP) - 4
        max_w = max(80, btn_left - 12 - x0)
        if kind == "image":
            self._draw_image(it, x0, y, w, max_w)
        else:
            self._draw_head(it, kind, x0, y + 16, max_w)
            if kind == "files":
                body = file_names(it.get("extra") or "")
            else:
                body = it.get("preview") or ""
            if body:
                self.create_text(x0, y + 38, text=self._fit(body, max_w, self._f_body),
                                 font=self._f_body, fill=C["text"], anchor="w", tags="row")
        self._draw_buttons(i, it, y, rh, w)
        if i < len(self._items) - 1:
            self.create_line(16, y + rh - 1, w - 16, y + rh - 1, fill=C["border"], tags="row")

    def _draw_image(self, it, x0, y, w, max_w):
        th = self._thumb(it)
        tx = x0
        if th is not None:
            self.create_image(x0, y + 10, image=th, anchor="nw", tags="row")
            self.create_rectangle(x0, y + 10, x0 + th.width() - 1,
                                  y + 10 + th.height() - 1,
                                  outline=C["border"], tags="row")
            tx = x0 + th.width() + 14
        else:
            self.create_text(x0, y + 34, text=_T("[图片]"), font=self._f_body,
                             fill=C["faint"], anchor="w", tags="row")
            tx = x0 + 54
        lim = max(60, w - 112 - tx)
        self._draw_head(it, "image", tx, y + 22, lim)
        meta = it.get("meta") or _T("图片")
        self.create_text(tx, y + 46, text=self._fit(meta, lim, self._f_body),
                         font=self._f_body, fill=C["text"], anchor="w", tags="row")
        self.create_text(tx, y + 68, text=_T("点击粘贴到输入窗口"), font=self._f_small,
                         fill=C["faint"], anchor="w", tags="row")

    def _draw_buttons(self, i, it, y, rh, w):
        cy = y + rh // 2
        pinned = bool(it.get("pinned"))
        specs = (("pin", W.ICONS["pin"], C["accent"] if pinned else C["faint"]),
                 ("locate", W.ICONS["folder"], C["faint"]),
                 ("delete", W.ICONS["delete"], C["faint"]))
        for j, (key, glyph, col) in enumerate(specs):
            cx = w - 12 - BTN // 2 - (2 - j) * BTN_GAP
            hot = (i == self._hover_row and self._hover_btn == key)
            if hot:
                fill = C["danger_soft"] if key == "delete" else C["accent_soft"]
                self.create_oval(cx - 13, cy - 13, cx + 13, cy + 13,
                                 fill=fill, outline="", tags="row")
                col = C["error"] if key == "delete" else C["accent"]
            self.create_text(cx, cy, text=glyph, font=self._f_icon, fill=col,
                             anchor="center", tags="row")
            self._btn_rects.append((i, key, cx - 14, cy - 14, cx + 14, cy + 14))

    def _thumb(self, it):
        cid = it.get("id")
        th = self._thumbs.get(cid)
        if th is not None:
            self._thumbs.move_to_end(cid)
            return th
        rel = it.get("extra") or ""
        if not rel:
            return None
        full = os.path.join(self._base_dir, rel.replace("/", os.sep))
        thumb = full.rsplit(".", 1)[0] + "_t.png"
        path = thumb if os.path.isfile(thumb) else full
        if not os.path.isfile(path):
            return None
        try:
            im = Image.open(path)
            im.load()
            im.thumbnail((THUMB_W, THUMB_H), Image.LANCZOS)
            ph = ImageTk.PhotoImage(im, master=self)
        except Exception:
            return None
        self._thumbs[cid] = ph
        while len(self._thumbs) > THUMB_CACHE:
            self._thumbs.popitem(last=False)
        return ph

    # ---------- 命中 ----------
    def _hit_row(self, y):
        for i, (ly, lh) in enumerate(self._layout):
            if ly <= y < ly + lh:
                return i
            if ly > y:
                break
        return -1

    def _hit_btn(self, x, y):
        for i, key, x0, y0, x1, y1 in self._btn_rects:
            if x0 <= x <= x1 and y0 <= y <= y1:
                return i, key
        return None

    # ---------- 事件 ----------
    def _on_motion(self, e):
        x, y = self.canvasx(e.x), self.canvasy(e.y)
        hit = self._hit_btn(x, y)
        if hit is not None:
            row, btn = hit
        else:
            row, btn = self._hit_row(y), None
        if row == self._hover_row and btn == self._hover_btn:
            return
        self._hover_row = row
        self._hover_btn = btn
        self.configure(cursor="hand2" if row >= 0 else "")
        self._schedule_redraw()

    def _on_leave(self, _=None):
        if self._hover_row == -1 and self._hover_btn is None:
            return
        self._hover_row = -1
        self._hover_btn = None
        self._schedule_redraw()

    def _on_click(self, e):
        x, y = self.canvasx(e.x), self.canvasy(e.y)
        hit = self._hit_btn(x, y)
        if hit is not None:
            i, key = hit
            it = self._items[i]
            cb = {"pin": self._on_pin, "locate": self._on_locate,
                  "delete": self._on_delete}.get(key)
            if cb:
                cb(it)
            return
        i = self._hit_row(y)
        if i >= 0 and self._on_pick:
            self._on_pick(self._items[i])

    def _on_rclick(self, e):
        i = self._hit_row(self.canvasy(e.y))
        if i >= 0 and self._on_menu:
            self._on_menu(self._items[i], e.x_root, e.y_root)
