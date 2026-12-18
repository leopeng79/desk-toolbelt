# -*- coding: utf-8 -*-
"""
单位换算面板

交互：任意一个输入框里输入数字，同类目其余单位立刻同步显示。
- 左侧：类目列表（长度 / 重量 / 面积 / 体积 / 压力 / 功率 / 温度 / 时间 / 角度 / 电容 / 速度 / 数据存储）
- 右侧：单位网格，分「常用 / 其他」两组，每行两个
- 正在编辑的输入框不会被回写，避免光标跳动
"""
from i18n import tr as _T
import tkinter as tk

import units
from widgets import C, ICONS, UI_FONT, PillButton


class _CatItem(tk.Frame):
    """左侧类目条目。"""

    def __init__(self, master, cat, command):
        super().__init__(master, bg=C["bg"], cursor="hand2")
        self.cat = cat
        self.command = command
        self._active = False

        self.bar = tk.Frame(self, bg=C["bg"], width=3)
        self.bar.pack(side="left", fill="y")
        self.lbl = tk.Label(self, text=_T(cat.name), bg=C["bg"], fg=C["subtle"],
                            font=(UI_FONT, 10), anchor="w", padx=11, pady=7)
        self.lbl.pack(side="left", fill="x", expand=True)

        for w in (self, self.lbl):
            w.bind("<Button-1>", self._click)
            w.bind("<Enter>", self._enter)
            w.bind("<Leave>", self._leave)

    def _click(self, _=None):
        self.command(self.cat)

    def _enter(self, _=None):
        if not self._active:
            self.configure(bg=C["hover"])
            self.lbl.configure(bg=C["hover"])

    def _leave(self, _=None):
        self._paint()

    def set_active(self, on):
        self._active = bool(on)
        self._paint()

    def _paint(self):
        if self._active:
            bg, fg, bar = C["accent_soft"], C["accent_dark"], C["accent"]
            font = (UI_FONT, 10, "bold")
        else:
            bg, fg, bar = C["bg"], C["subtle"], C["bg"]
            font = (UI_FONT, 10)
        self.configure(bg=bg)
        self.lbl.configure(bg=bg, fg=fg, font=font)
        self.bar.configure(bg=bar)


class UnitPanel(tk.Frame):
    """单位换算主面板。"""

    CAT_W = 126

    def __init__(self, master, copy_fn=None, toast=None, on_record=None):
        super().__init__(master, bg=C["bg"])
        self.copy_fn = copy_fn
        self.toast = toast
        self.on_record = on_record

        self._cat = units.CATEGORIES[0]
        self._items = {}
        self._vars = {}        # 原始单位下标 -> StringVar
        self._cells = {}       # 原始单位下标 -> 外框 Frame
        self._entries = {}     # 原始单位下标 -> Entry
        self._order = []       # 显示顺序（原始下标）
        self._busy = False
        self._cache = {}       # 类目 key -> (原始下标, 输入原文)
        self._err = set()      # 当前输入非法的单位下标
        self._focus_idx = None

        self._build()
        self.select(self._cat, restore=False)

    # ---------------- 界面 ----------------
    def _build(self):
        head = tk.Frame(self, bg=C["bg"], height=46)
        head.pack(side="top", fill="x")
        head.pack_propagate(False)

        tk.Label(head, text=_T("单位换算"), bg=C["bg"], fg=C["text"],
                 font=(UI_FONT, 11, "bold")).pack(side="left", padx=(20, 8))
        self.lbl_note = tk.Label(head, text="", bg=C["bg"], fg=C["faint"],
                                 font=(UI_FONT, 9))
        self.lbl_note.pack(side="left")

        PillButton(head, _T("复制全部"), self._copy_all, glyph=ICONS["copy"],
                   bg=C["bg"], width=96, height=28, radius=14,
                   font_size=9).pack(side="right", padx=(0, 14), pady=9)
        PillButton(head, _T("清空"), self._clear_all, bg=C["bg"], width=64,
                   height=28, radius=14, font_size=9).pack(side="right",
                                                          padx=(0, 8), pady=9)

        tk.Frame(self, bg=C["border"], height=1).pack(side="top", fill="x")

        body = tk.Frame(self, bg=C["bg"])
        body.pack(side="top", fill="both", expand=True)

        side = tk.Frame(body, bg=C["bg"], width=self.CAT_W)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        tk.Frame(body, bg=C["border"], width=1).pack(side="left", fill="y")

        side_inner = tk.Frame(side, bg=C["bg"])
        side_inner.pack(side="top", fill="x", pady=(8, 0))
        for cat in units.CATEGORIES:
            it = _CatItem(side_inner, cat, self.select)
            it.pack(fill="x")
            self._items[cat.key] = it

        self.scroll = _GridScroll(body, bg=C["bg"])
        self.scroll.pack(side="left", fill="both", expand=True)

    def _render(self):
        """按当前类目重建单位网格。"""
        self.scroll.clear()
        self._vars.clear()
        self._cells.clear()
        self._entries.clear()
        self._err.clear()
        self._focus_idx = None

        inner = self.scroll.inner
        inner.grid_columnconfigure(0, weight=1, uniform="col")
        inner.grid_columnconfigure(1, weight=1, uniform="col")

        cat = self._cat
        self._order = [cat.units.index(u) for u in cat.sorted_units()]

        row = 0
        col = 0
        done_common = False
        done_other = False
        for idx in self._order:
            u = cat.units[idx]
            if u.common and not done_common and cat.has_common():
                self._section(inner, row, _T("常用"))
                row += 1
                col = 0
                done_common = True
            elif (not u.common) and not done_other and cat.has_other():
                self._section(inner, row, _T("其他"))
                row += 1
                col = 0
                done_other = True
            cell = self._make_cell(inner, idx, u)
            cell.grid(row=row, column=col, sticky="nsew", padx=5, pady=4)
            col += 1
            if col >= 2:
                col = 0
                row += 1

        self.scroll.bind_wheel_tree()
        self.scroll.scroll_top()

    def _section(self, parent, row, text):
        wrap = tk.Frame(parent, bg=C["bg"])
        wrap.grid(row=row, column=0, columnspan=2, sticky="ew",
                  padx=7, pady=(9, 1))
        tk.Label(wrap, text=text, bg=C["bg"], fg=C["faint"],
                 font=(UI_FONT, 8)).pack(side="left")
        tk.Frame(wrap, bg=C["border"], height=1).pack(side="left", fill="x",
                                                       expand=True, padx=(8, 0))

    def _make_cell(self, parent, idx, unit):
        box = tk.Frame(parent, bg=C["white"], highlightbackground=C["border2"],
                       highlightthickness=1)

        top = tk.Frame(box, bg=C["white"])
        top.pack(fill="x", padx=9, pady=(5, 0))
        tk.Label(top, text=unit.title, bg=C["white"], fg=C["subtle"],
                 font=(UI_FONT, 8), anchor="w").pack(side="left")
        if unit.symbol:
            tk.Label(top, text=unit.symbol, bg=C["white"], fg=C["faint"],
                     font=(UI_FONT, 8), anchor="e").pack(side="right")

        var = tk.StringVar()
        ent = tk.Entry(box, textvariable=var, bd=0, relief="flat", bg=C["white"],
                       fg=C["text"], font=(UI_FONT, 12), insertbackground=C["text"],
                       highlightthickness=0, exportselection=False)
        ent.pack(fill="x", padx=9, pady=(0, 6))

        var.trace_add("write", lambda *a, i=idx: self._on_change(i))
        ent.bind("<FocusIn>", lambda e, i=idx: self._focus(i, True))
        ent.bind("<FocusOut>", lambda e, i=idx: self._focus(i, False))
        ent.bind("<Return>", lambda e, i=idx: self._next(i))
        ent.bind("<Control-a>", self._select_all)
        ent.bind("<Escape>", lambda e: self._clear_all())

        self._vars[idx] = var
        self._cells[idx] = box
        self._entries[idx] = ent
        return box

    # ---------------- 交互 ----------------
    def _select_all(self, event):
        event.widget.select_range(0, "end")
        event.widget.icursor("end")
        return "break"

    def _focus(self, idx, on):
        if not on:
            self._record()          # 离开输入框时记一笔换算历史
        self._focus_idx = idx if on else None
        self._paint_border(idx)

    def _paint_border(self, idx):
        """边框只表达两件事：非法=红、聚焦=橙，其余为常态灰。"""
        box = self._cells.get(idx)
        if box is None:
            return
        if idx in self._err:
            color = C["error"]
        elif idx == self._focus_idx:
            color = C["accent"]
        else:
            color = C["border2"]
        try:
            box.configure(highlightbackground=color, highlightcolor=color)
        except Exception:
            pass

    def _next(self, idx):
        """回车跳到下一个输入框。"""
        try:
            pos = self._order.index(idx)
        except ValueError:
            return
        if pos + 1 < len(self._order):
            nxt = self._order[pos + 1]
            ent = self._entries.get(nxt)
            if ent is not None:
                ent.focus_set()
                ent.select_range(0, "end")

    def _on_change(self, idx):
        if self._busy:
            return
        var = self._vars.get(idx)
        if var is None:
            return
        text = var.get()

        if not text.strip():
            self._busy = True
            try:
                for j, v in self._vars.items():
                    if j != idx:
                        v.set("")
            finally:
                self._busy = False
            self._cache.pop(self._cat.key, None)
            self._err.discard(idx)
            self._paint_border(idx)
            return

        val, err = units.parse_number(text)
        if err is not None:
            self._err.add(idx)
            self._paint_border(idx)
            return

        self._err.discard(idx)
        self._paint_border(idx)
        cat = self._cat
        base = cat.units[idx].to_base(val)
        self._busy = True
        try:
            for j, u in enumerate(cat.units):
                if j == idx:
                    continue
                v = self._vars.get(j)
                if v is None:
                    continue
                v.set(units.fmt_value(u.from_base(base)))
        finally:
            self._busy = False
        self._cache[cat.key] = (idx, text)

    # ---------------- 类目切换 ----------------
    def _record(self):
        """把当前这次换算交给外部记录（历史栏用）。"""
        if not self.on_record:
            return
        saved = self._cache.get(self._cat.key)
        if not saved:
            return
        idx, text = saved
        if not (text or "").strip():
            return
        lines = self._current_lines()
        if lines:
            self.on_record(self._cat, idx, text, lines)

    def set_value(self, idx, text):
        """外部恢复一次换算。"""
        var = self._vars.get(idx)
        if var is not None:
            var.set(text or "")

    def select(self, cat, restore=True):
        if not isinstance(cat, units.Category):
            return
        if cat.key != self._cat.key:
            self._record()
        self._cat = cat
        for key, it in self._items.items():
            it.set_active(key == cat.key)

        note = _T(cat.note) if cat.note else (_T("基准 %s") % _T(cat.base_label))
        self.lbl_note.configure(text=_T("任意一栏输入，其余自动换算　·　") + note)

        self._render()

        if restore:
            saved = self._cache.get(cat.key)
            if saved:
                idx, text = saved
                var = self._vars.get(idx)
                if var is not None:
                    var.set(text)

    def focus_first(self):
        for idx in self._order:
            ent = self._entries.get(idx)
            if ent is not None:
                ent.focus_set()
                ent.select_range(0, "end")
                return

    # ---------------- 动作 ----------------
    def _clear_all(self):
        self._busy = True
        try:
            for v in self._vars.values():
                v.set("")
        finally:
            self._busy = False
        self._cache.pop(self._cat.key, None)
        self._err.clear()
        for idx in list(self._cells):
            self._paint_border(idx)

    def _current_lines(self):
        cat = self._cat
        out = []
        for idx in self._order:
            var = self._vars.get(idx)
            if var is None:
                continue
            text = var.get().strip()
            if not text:
                continue
            out.append("%s\t%s" % (_T(cat.units[idx].title), text))
        return out

    def _copy_all(self):
        lines = self._current_lines()
        if not lines:
            if self.toast:
                self.toast.show(_T("先输入一个数值"))
            return
        self._record()
        if self.copy_fn:
            self.copy_fn("\n".join(lines), len(lines))


class _GridScroll(tk.Frame):
    """换算网格用的滚动容器（内容不足时隐藏滚动条）。"""

    def __init__(self, master, bg=None):
        bg = bg or C["bg"]
        super().__init__(master, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0)
        self.vsb = tk.Scrollbar(self, orient="vertical", command=self.canvas.yview,
                                width=10, bd=0, highlightthickness=0,
                                troughcolor=bg, bg=bg, relief="flat",
                                activebackground=C["border2"])
        self.canvas.configure(yscrollcommand=self._on_scroll)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self._win = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", self._on_inner)
        self.canvas.bind("<Configure>", self._on_canvas)
        self.canvas.bind("<MouseWheel>", self._on_wheel)
        self.bind("<MouseWheel>", self._on_wheel)

    def _on_inner(self, _=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas(self, event):
        self.canvas.itemconfigure(self._win, width=event.width)

    def _on_scroll(self, first, last):
        try:
            self.vsb.set(first, last)
        except Exception:
            return
        if float(first) <= 0.0 and float(last) >= 1.0:
            if self.vsb.winfo_ismapped():
                self.vsb.pack_forget()
        else:
            if not self.vsb.winfo_ismapped():
                self.vsb.pack(side="right", fill="y")

    def _on_wheel(self, event):
        try:
            if self.canvas.winfo_height() >= self.inner.winfo_height():
                return
            self.canvas.yview_scroll(int(-event.delta / 120), "units")
        except Exception:
            pass

    def bind_wheel_tree(self, widget=None):
        w = widget or self.inner
        try:
            w.bind("<MouseWheel>", self._on_wheel)
        except Exception:
            pass
        for ch in w.winfo_children():
            self.bind_wheel_tree(ch)

    def clear(self):
        for w in self.inner.winfo_children():
            w.destroy()

    def scroll_top(self):
        self.canvas.yview_moveto(0)
