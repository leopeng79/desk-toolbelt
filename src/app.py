# -*- coding: utf-8 -*-
"""
Desk Toolbelt（绿色便携版）
一个桌面小工具集，六个模块：
- 计算稿纸：逐行算式实时求值
- 单位换算：任意一栏输入，其余自动联动
- 剪贴板：文字 / 图片 / 文件的历史记录
- 截图：框选、全屏、长截图、标注、贴图
数据全部落在 exe 同级目录，不写注册表。
"""
from i18n import tr as _T
import i18n
import ctypes
import hashlib
import json
import os
import queue
import subprocess
import sys
import threading
import time
import traceback
from datetime import datetime

import tkinter as tk
from tkinter import filedialog, font as tkfont, messagebox, simpledialog

import about
import winapi
import widgets as W
from annotate import Annotator
from cliplist import ClipList, file_names
from board import Board
from calc_engine import (decode_picked, encode_picked, fmt_num,
                         process_lines, remap_picked)
from converter import UnitPanel
from magnifier import LensMagnifier
from meta import (ABOUT_MODULES, APP_TITLE, CHANGELOG, DEVELOPER,  # noqa: F401
                  VERSION)
from pinwin import PinWindow
import screenshot as shot
from store import IMG_DIR, Store, app_dir, data_dir, fmt_size, now_str
from toolbelt import ToolBelt
from widgets import (C, ICON_FONT, ICONS, UI_FONT, IconButton, MacMenu,
                     PillButton, ScrollFrame, Toast, ToggleSwitch, no_taskbar)

RIGHT_W = 296
SHOT_DIR = "Screenshots"          # 默认截图文件夹（程序目录旁，英文名）

# 顶部模块：(key, 名称)
PAGES = [("calc", "计算稿纸"), ("unit", "单位换算"),
         ("clips", "剪贴板"), ("shot", "截图"),
         ("board", "白板"), ("zoom", "放大镜")]

# 可自定义的全局快捷键：(key, 模块, 名称)
HK_ACTIONS = [
    ("show", "窗口", "显示 / 隐藏窗口"),
    ("clip", "剪贴板", "打开剪贴板"),
    ("newsheet", "计算稿纸", "新建稿纸"),
    ("region", "截图", "矩形截图"),
    ("long", "截图", "长截图"),
    ("pin", "截图", "贴图"),
    ("full", "截图", "全屏截图"),
    ("board", "白板", "开始板书"),
    ("zoom", "放大镜", "召唤实体镜"),
]

HK_MODULE_ORDER = ["窗口", "截图", "白板", "放大镜", "剪贴板", "计算稿纸"]


def fmt_dt(s):
    try:
        return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").strftime("%Y/%m/%d %H:%M")
    except Exception:
        return s or ""


def one_line(text, limit=40):
    t = " ".join((text or "").split())
    return t if len(t) <= limit else t[:limit] + "…"


def _pickable(line):
    """这一行能不能勾选：空行和注释行勾了也不参与合计，不给框。"""
    s = (line or "").strip()
    return bool(s) and not s.startswith(("//", "#"))


_font_cache = {}


def fit_text(text, px, font_spec):
    """按像素宽度截断，超出加省略号（比按字数截断更准）。"""
    import tkinter.font as tkfont
    key = tuple(font_spec)
    f = _font_cache.get(key)
    if f is None:
        f = tkfont.Font(family=font_spec[0], size=font_spec[1])
        _font_cache[key] = f
    try:
        if f.measure(text) <= px:
            return text
    except Exception:
        # 字体对象绑定在旧的 Tk 解释器上（测试里换过根窗口）→ 重建
        f = tkfont.Font(family=font_spec[0], size=font_spec[1])
        _font_cache[key] = f
        if f.measure(text) <= px:
            return text
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if f.measure(text[:mid] + "…") <= px:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo] + "…"


class App:
    FS_IN = 15          # 算式字号
    FS_RES = 18         # 结果字号
    RESULT_W = 252      # 结果栏像素宽

    def __init__(self, root):
        self.root = root
        self.store = Store()
        self._clip_base_seq = winapi.clipboard_seq()
        self.toast = Toast(root)

        self.current_sheet = None
        self._dirty = False
        self._save_job = None
        self._compute_job = None
        self._clip_job = None
        self._last_self_copy = None
        self._self_copy_ts = 0.0
        self._last_results = []
        self._stat_text = ""
        self._clip_stop = False
        self._clip_thread = None
        self._tray = None
        self._tray_hinted = False
        self._tray_q = queue.Queue()
        self._show_ev = None
        self._lens = None             # 正在用的实体放大镜
        self._hotkeys = None
        self._hk_queue = queue.Queue()
        self._hk_failed = set()
        self._hk_warned = False
        self._sheet_rows = {}
        self._sheet_title = ""
        self._page = "calc"
        self._last_foreign = 0        # 切到本程序之前正在编辑的外部窗口
        self._root_hwnd = 0
        self._fg_job = None
        self._daily_job = None
        self._notice_muted = False
        self._archive_note = 0
        self._clip_span = 30
        self._clip_menu_ref = None
        self.page_widgets = {}
        self._clip_query = ""
        self._locked = False
        self._picked = set()          # 勾选的行号（1 起始），只影响合计
        self._prev_lines = None       # 上一版逐行快照，用来平移勾选行号
        self._pick_dirty = False
        self._quitting = False

        # 语言：默认跟随系统；再按保存的界面风格装好配色（配色 + 皮带款式）
        _lang = self.store.get("lang", "auto") or "auto"
        i18n.set_preference(_lang)
        _theme = self.store.get("theme", "light") or "light"
        W.apply_theme(_theme if _theme in W.THEMES else "light")
        W.resolve_ui_font(root)
        W.resolve_icon_font(root)
        W.setup_ttk(root)

        self._build()
        self._apply_settings()
        self._restore_geometry()
        self._boot()

    # ================= 界面搭建 =================
    def _build(self):
        r = self.root
        r.title(APP_TITLE)
        r.configure(bg=C["bg"])
        r.geometry("1120x730")
        r.minsize(900, 560)
        try:
            ico = winapi.resource_path("assets", "icon.ico")
            r.iconbitmap(ico)
            # Tk 只设了窗口图标，类图标还是 Tk 的羽毛；任务栏读的是类图标
            winapi.set_window_icon(winapi.root_hwnd(r), ico)
        except Exception:
            pass

        # ---- 顶部条：徽标 + 名称 + 白色皮带工具栏 + 置顶/菜单 ----
        top = tk.Frame(r, bg=C["panel"], height=84)
        top.pack(side="top", fill="x")
        top.pack_propagate(False)
        tk.Frame(r, bg=C["border"], height=1).pack(side="top", fill="x")

        self._logo_img = self._load_logo(30)
        if self._logo_img is not None:
            tk.Label(top, image=self._logo_img, bg=C["panel"], bd=0).pack(
                side="left", padx=(16, 9))
        brand = tk.Frame(top, bg=C["panel"])
        brand.pack(side="left")
        self.lbl_brand = tk.Label(brand, text=APP_TITLE, bg=C["panel"], fg=C["text"],
                                  font=(UI_FONT, 11, "bold"))
        self.lbl_brand.pack(anchor="w")
        self.lbl_state = tk.Label(brand, text=_T("已保存"), bg=C["panel"], fg=C["subtle"],
                                  font=(UI_FONT, 8))
        self.lbl_state.pack(anchor="w", pady=(2, 0))

        # 皮带工具栏：6 个工具卡片挂在皮带上，款式与颜色随界面风格切换
        self.belt = ToolBelt(top, [(k, _T(t)) for k, t in PAGES],
                             command=self._switch_page, bg=C["panel"],
                             style=C.get("belt", "white"))
        self.belt.pack(side="left", padx=(12, 0))
        self.page_widgets = {key: i for i, (key, _t) in enumerate(PAGES)}

        self.btn_menu = IconButton(top, ICONS["menu"], self._show_menu, tip=_T("菜单"),
                                   bg=C["panel"], size=30)
        self.btn_menu.pack(side="right", padx=(0, 14))
        self.btn_pin = IconButton(top, ICONS["pin"], self._toggle_topmost,
                                  tip=_T("窗口置顶"), bg=C["panel"], size=30)
        self.btn_pin.pack(side="right", padx=(0, 2))

        # ---- 主体：左 = 当前模块工作区，右 = 历史记录 ----
        body = tk.Frame(r, bg=C["bg"])
        body.pack(side="top", fill="both", expand=True)

        self.right_panel = tk.Frame(body, bg=C["panel"], width=RIGHT_W)
        self.right_panel.pack(side="right", fill="y")
        self.right_panel.pack_propagate(False)
        tk.Frame(body, bg=C["border"], width=1).pack(side="right", fill="y")

        left = tk.Frame(body, bg=C["bg"])
        left.pack(side="left", fill="both", expand=True)

        # 六个模块页面，按需切换
        self.page_calc = tk.Frame(left, bg=C["bg"])
        self.page_unit = tk.Frame(left, bg=C["bg"])
        self.page_clips = tk.Frame(left, bg=C["bg"])
        self.page_shot = tk.Frame(left, bg=C["bg"])
        self.page_board = tk.Frame(left, bg=C["bg"])
        self.page_zoom = tk.Frame(left, bg=C["bg"])
        self.pages = {"calc": self.page_calc, "unit": self.page_unit,
                      "clips": self.page_clips, "shot": self.page_shot,
                      "board": self.page_board, "zoom": self.page_zoom}

        self._build_left(self.page_calc)
        self.unit_panel = UnitPanel(self.page_unit, copy_fn=self._copy_from_unit,
                                    toast=self.toast, on_record=self._record_unit)
        self.unit_panel.pack(fill="both", expand=True)
        self._build_clips_page(self.page_clips)
        self._build_shot_page(self.page_shot)
        self._build_board_page(self.page_board)
        self._build_zoom_page(self.page_zoom)
        self.page_calc.pack(fill="both", expand=True)

        self._build_history(self.right_panel)
        self._paint_pages()

        r.protocol("WM_DELETE_WINDOW", self._on_close)
        # 主窗口一收起来（最小化 / 隐藏到托盘），弹着的菜单必须立刻收掉，
        # 否则会孤零零留在桌面上，残留的 grab 还会把界面拖成「卡死」。
        # 切换风格会整页重建（_rebuild_ui），这里用覆盖式绑定，避免重复叠加
        r.bind("<Unmap>", self._on_unmap)
        r.bind("<Escape>", self._on_escape)
        r.bind("<Control-s>", lambda e: self._save_now())
        r.bind("<Control-n>", lambda e: self._new_sheet())
        r.bind("<Control-Shift-C>", lambda e: self._copy_results())
        r.bind("<Control-f>", lambda e: self._focus_search())
        for i in range(1, 10):
            r.bind("<Control-Key-%d>" % i,
                   lambda e, n=i: self._quick_copy(n))
        for i, (key, _) in enumerate(PAGES, start=1):
            r.bind("<Alt-Key-%d>" % i, lambda e, k=key: self._switch_page(k))

    # ---------- 左侧：计算稿纸 ----------
    def _build_left(self, parent):
        f_in = tkfont.Font(family=UI_FONT, size=self.FS_IN)
        f_res = tkfont.Font(family=UI_FONT, size=self.FS_RES)
        f_ick = tkfont.Font(family=W.ICON_FONT, size=11)
        ls_in = f_in.metrics("linespace")
        ls_res = f_res.metrics("linespace")
        ls_ick = f_ick.metrics("linespace")
        row_h = max(ls_in, ls_res) + 26          # 每行高度（两栏必须一致才能对齐）
        sp_in = max(0, (row_h - ls_in) // 2)
        sp_in3 = max(0, row_h - ls_in - sp_in)
        sp_res = max(0, (row_h - ls_res) // 2)
        sp_res3 = max(0, row_h - ls_res - sp_res)
        # 勾选栏用图标字体，行高要单独补齐，否则和左右两栏逐行错位
        sp_ick = max(0, (row_h - ls_ick) // 2)
        sp_ick3 = max(0, row_h - ls_ick - sp_ick)
        self.PICK_W = max(26, f_ick.measure(ICONS["boxon"]) + 16)

        # 底部工具栏
        bottom = tk.Frame(parent, bg=C["bg"], height=48)
        bottom.pack(side="bottom", fill="x")
        bottom.pack_propagate(False)
        tk.Frame(parent, bg=C["border"], height=1).pack(side="bottom", fill="x")

        left_box = tk.Frame(bottom, bg=C["bg"])
        left_box.pack(side="left")
        tk.Label(left_box, text=_T("合计"), bg=C["bg"], fg=C["subtle"],
                 font=(UI_FONT, 9)).pack(side="left", padx=(18, 0))
        self.lbl_total = tk.Label(left_box, text="0", bg=C["bg"], fg=C["accent"],
                                  font=(UI_FONT, 15, "bold"))
        self.lbl_total.pack(side="left", padx=(7, 0))
        self.lbl_stat = tk.Label(left_box, text="", bg=C["bg"], fg=C["faint"],
                                 font=(UI_FONT, 9))
        self.lbl_stat.pack(side="left", padx=(12, 0))
        # 勾选状态提示：只在有勾选时出现，明确告诉用户「合计是筛过的」
        self.lbl_pick = tk.Label(left_box, text="", bg=C["bg"], fg=C["accent"],
                                 font=(UI_FONT, 9))
        self.lbl_pick.pack(side="left", padx=(8, 0))

        # 居中的 5 个工具按钮（对齐参考软件）
        tools = tk.Frame(bottom, bg=C["bg"])
        tools.place(relx=0.5, rely=0.5, anchor="center")
        self.btn_date = IconButton(tools, ICONS["calendar"], self._insert_date,
                                   tip=_T("插入当前日期"), bg=C["bg"], size=34, icon_size=12)
        self.btn_date.pack(side="left", padx=3)
        self.btn_lock = IconButton(tools, ICONS["lock"], self._toggle_lock,
                                   tip=_T("锁定（防误改）"), bg=C["bg"], size=34, icon_size=12)
        self.btn_lock.pack(side="left", padx=3)
        self.btn_clear = IconButton(tools, ICONS["clear"], self._clear_sheet,
                                    tip=_T("清空本稿纸"), bg=C["bg"], size=34, icon_size=12)
        self.btn_clear.pack(side="left", padx=3)
        self.btn_rename = IconButton(tools, ICONS["edit"], self._rename_sheet,
                                     tip=_T("重命名稿纸"), bg=C["bg"], size=34, icon_size=12)
        self.btn_rename.pack(side="left", padx=3)
        self.btn_export = IconButton(tools, ICONS["save"], self._export_sheet,
                                     tip=_T("导出为 txt"), bg=C["bg"], size=34, icon_size=12)
        self.btn_export.pack(side="left", padx=3)
        self.btn_pickall = IconButton(tools, ICONS["boxon"], self._toggle_pick_all,
                                      tip=_T("全选 / 全不选（只合计勾选的行）"),
                                      bg=C["bg"], size=34, icon_size=12)
        self.btn_pickall.pack(side="left", padx=3)

        # 编辑区
        area = tk.Frame(parent, bg=C["bg"])
        area.pack(side="top", fill="both", expand=True)

        # 两栏的左右留白都放在 Text 之外，这样「当前行」底纹能连成一整条
        self.vsb = W.ThinScrollbar(area, "vertical", command=self._on_vscroll, bg=C["bg"])
        self.vsb.pack(side="right", fill="y")
        tk.Frame(area, bg=C["bg"], width=10).pack(side="right", fill="y")

        res_wrap = tk.Frame(area, bg=C["bg"], width=self.RESULT_W)
        res_wrap.pack(side="right", fill="y")
        res_wrap.pack_propagate(False)
        self.txt_res = tk.Text(res_wrap, font=(UI_FONT, self.FS_RES), bd=0,
                               highlightthickness=0, wrap="none", state="disabled",
                               bg=C["bg"], fg=C["text"], cursor="arrow",
                               takefocus=0, exportselection=False,
                               padx=0, pady=14,
                               spacing1=sp_res, spacing3=sp_res3)
        self.txt_res.pack(fill="both", expand=True)

        # 勾选栏：勾上的行才计入合计。行距和 txt_in 严格对齐，否则勾错行。
        pick_wrap = tk.Frame(area, bg=C["bg"], width=self.PICK_W)
        pick_wrap.pack(side="left", fill="y", padx=(12, 0))
        pick_wrap.pack_propagate(False)
        self.txt_pick = tk.Text(pick_wrap, font=(W.ICON_FONT, 11), bd=0,
                                highlightthickness=0, wrap="none", state="disabled",
                                bg=C["bg"], fg=C["faint"], cursor="hand2",
                                takefocus=0, exportselection=False,
                                padx=0, pady=14,
                                spacing1=sp_ick, spacing3=sp_ick3)
        self.txt_pick.pack(fill="both", expand=True)

        tk.Frame(area, bg=C["bg"], width=8).pack(side="left", fill="y")
        self.txt_in = tk.Text(area, font=(UI_FONT, self.FS_IN), bd=0, highlightthickness=0,
                              wrap="none", undo=True, bg=C["bg"], fg=C["text"],
                              insertbackground=C["text"], insertwidth=2,
                              selectbackground=C["select"], selectforeground=C["text"],
                              padx=0, pady=14, tabs="2c",
                              spacing1=sp_in, spacing3=sp_in3)
        self.txt_in.pack(side="left", fill="both", expand=True)
        self.txt_in.configure(yscrollcommand=self._on_vscroll)

        self.txt_pick.tag_configure("on", foreground=C["accent"])
        self.txt_pick.tag_configure("off", foreground=C["faint"])
        self.txt_pick.tag_configure("cur", background=C["cur"])
        self.txt_pick.bind("<Button-1>", self._pick_click)
        self.txt_pick.bind("<MouseWheel>", self._wheel_forward)

        # 结果栏标签
        self.txt_res.tag_configure("eq", foreground=C["faint"], justify="right")
        self.txt_res.tag_configure("val", foreground=C["text"], justify="right")
        self.txt_res.tag_configure("err", foreground=C["error"], justify="right",
                                   font=(UI_FONT, 13))
        self.txt_res.tag_configure("dim", foreground=C["faint"], justify="right")
        for t in (self.txt_in, self.txt_res):
            t.tag_configure("cur", background=C["cur"])

        # 占位提示
        self._ph_hidden = False
        self.ph = tk.Label(self.txt_in, text=_T("计算公式"), bg=C["bg"], fg=C["faint"],
                           font=(UI_FONT, self.FS_IN), cursor="xterm")
        self.ph.bind("<Button-1>", lambda e: self.txt_in.focus_set())
        self.txt_in.bind("<Configure>", lambda e: self._on_txt_configure())

        self.txt_in.bind("<<Modified>>", self._on_modified)
        self.txt_in.bind("<KeyRelease>", self._update_caret_line)
        self.txt_in.bind("<ButtonRelease-1>", self._update_caret_line)
        self.txt_in.bind("<MouseWheel>", self._wheel_forward)
        self.txt_res.bind("<MouseWheel>", self._wheel_forward)
        self.txt_res.bind("<Button-1>", lambda e: self.txt_in.focus_set())

    # ---------- 左侧：剪贴板（主工作区） ----------
    def _build_clips_page(self, parent):
        head = tk.Frame(parent, bg=C["bg"], height=46)
        head.pack(side="top", fill="x")
        head.pack_propagate(False)

        self.sw_monitor = ToggleSwitch(head, True, self._on_monitor_toggle, bg=C["bg"])
        self.sw_monitor.pack(side="right", padx=(0, 14), pady=13)
        self.lbl_monitor = tk.Label(head, text=_T("监控"), bg=C["bg"], fg=C["text"],
                                    font=(UI_FONT, 9), cursor="hand2")
        self.lbl_monitor.pack(side="right")
        self.lbl_monitor.bind("<Button-1>", lambda e: self.sw_monitor._toggle())

        box = tk.Frame(head, bg=C["white"], highlightbackground=C["border2"],
                       highlightthickness=1)
        box.pack(side="left", fill="x", expand=True, padx=(20, 14), pady=9)
        self.ent_search = tk.Entry(box, bd=0, bg=C["white"], fg=C["text"],
                                   font=(UI_FONT, 10), insertbackground=C["text"],
                                   relief="flat")
        self.ent_search.pack(fill="x", padx=9, pady=6)
        self._search_ph = True
        self.ent_search.insert(0, _T("搜索剪贴板内容…"))
        self.ent_search.configure(fg=C["faint"])
        self.ent_search.bind("<FocusIn>", self._search_focus_in)
        self.ent_search.bind("<FocusOut>", self._search_focus_out)
        self.ent_search.bind("<KeyRelease>", self._on_search_key)
        self.ent_search.bind("<Escape>", lambda e: self._clear_search())

        # 筛选行：类型胶囊 + 时间范围 + 清理 / 文件夹 / 计数
        filt = tk.Frame(parent, bg=C["bg"])
        filt.pack(side="top", fill="x", padx=20, pady=(0, 6))
        self._clip_kind = None
        self.kind_btns = {}
        for key, label in ((None, _T("全部")), ("text", _T("文字")),
                           ("image", _T("图片")), ("files", _T("文件"))):
            b = PillButton(filt, label, lambda k=key: self._filter_kind(k),
                           bg=C["bg"], width=52, height=26, radius=13, font_size=9)
            b.pack(side="left", padx=(0, 6))
            self.kind_btns[key] = b

        self._clip_span = 30 if self.store.get_int("clip_span", 30) != 7 else 7
        self.span_btns = {}
        for n, label in ((7, _T("近 7 天")), (30, _T("近 30 天"))):
            b = PillButton(filt, label, lambda k=n: self._set_clip_span(k),
                           bg=C["bg"], width=66, height=26, radius=13, font_size=9)
            b.pack(side="left", padx=(0, 6))
            self.span_btns[n] = b
        self.lbl_clips = tk.Label(filt, text="", bg=C["bg"], fg=C["faint"],
                                  font=(UI_FONT, 9))
        self.lbl_clips.pack(side="right", padx=(8, 0))
        IconButton(filt, ICONS["folder"], self._open_clip_folder,
                   tip=_T("打开剪贴板文件夹（归档记录在这里）"), bg=C["bg"], size=26,
                   icon_size=10).pack(side="right", padx=(0, 2))
        IconButton(filt, ICONS["delete"], self._show_clean_menu,
                   tip=_T("清理历史记录"), bg=C["bg"], size=26,
                   icon_size=10).pack(side="right")

        # 提示横幅（归档 / 建议清理），按需显示
        self.clip_banner = tk.Frame(parent, bg=C["banner_bg"])
        self.lbl_banner = tk.Label(self.clip_banner, text="", bg=C["banner_bg"],
                                   fg=C["banner_fg"], font=(UI_FONT, 9), anchor="w",
                                   justify="left")
        self.lbl_banner.pack(side="left", padx=(12, 6), pady=6)
        IconButton(self.clip_banner, ICONS["close"], self._mute_notice,
                   tip=_T("关闭提醒"), bg=C["banner_bg"], fg=C["banner_sub"], size=24,
                   icon_size=9).pack(side="right", padx=(0, 6))
        self._banner_packed = False

        holder = tk.Frame(parent, bg=C["bg"])
        holder.pack(side="top", fill="both", expand=True, padx=(0, 2), pady=(0, 4))
        self.clip_list = ClipList(
            holder, base_dir=self.store.dir,
            on_pick=self._paste_clip, on_pin=self._toggle_pin,
            on_locate=self._locate_clip, on_delete=self._delete_clip,
            on_menu=self._clip_menu)
        self.clip_list.pack(side="left", fill="both", expand=True)
        self.clip_sb = W.ThinScrollbar(holder, "vertical",
                                       command=self.clip_list.yview, bg=C["bg"])
        self.clip_sb.pack(side="right", fill="y", padx=(0, 6))
        self.clip_list.attach_scrollbar(self.clip_sb)

        self._clip_bg = C["bg"]
        self._paint_kind()

    def _filter_kind(self, key):
        self._clip_kind = key
        self._paint_kind()
        self._refresh_clips()

    def _set_clip_span(self, n):
        self._clip_span = 7 if n == 7 else 30
        self.store.set("clip_span", self._clip_span)
        self._paint_kind()
        self._refresh_clips()

    def _paint_kind(self):
        for k, b in self.kind_btns.items():
            on = (k == self._clip_kind)
            # 选中：浅蓝底 + 蓝字（macOS 胶囊筛选的样子），未选：白底细边
            b._fill = C["accent_soft"] if on else C["bg"]
            b._border = C["accent_soft"] if on else C["border2"]
            try:
                b.itemconfigure(b._rect, fill=b._fill, outline=b._border)
                b.itemconfigure(b._label, fill=C["accent"] if on else C["subtle"])
            except Exception:
                pass
        for n, b in self.span_btns.items():
            on = (n == self._clip_span)
            b._fill = C["accent_soft"] if on else C["bg"]
            b._border = C["accent_soft"] if on else C["border2"]
            try:
                b.itemconfigure(b._rect, fill=b._fill, outline=b._border)
                b.itemconfigure(b._label, fill=C["accent"] if on else C["subtle"])
            except Exception:
                pass

    # ---------- 左侧：截图（主工作区） ----------
    def _build_shot_page(self, parent):
        head = tk.Frame(parent, bg=C["bg"], height=48)
        head.pack(side="top", fill="x")
        head.pack_propagate(False)
        tk.Label(head, text=_T("截图"), bg=C["bg"], fg=C["text"],
                 font=(UI_FONT, 11, "bold")).pack(side="left", padx=(20, 10))
        self.lbl_shot_hint = tk.Label(head, text="", bg=C["bg"], fg=C["faint"],
                                      font=(UI_FONT, 9))
        self.lbl_shot_hint.pack(side="left")

        body = tk.Frame(parent, bg=C["bg"])
        body.pack(side="top", fill="both", expand=True, padx=20)

        cards = tk.Frame(body, bg=C["bg"])
        cards.pack(side="top", fill="x", pady=(0, 14))
        actions = [
            ("region", _T("矩形截图"), _T("拖动框选任意区域\n双击直接截窗口"), ICONS["image"]),
            ("long", _T("长截图"), _T("框选后逐屏拼接\n适合网页和聊天记录"), ICONS["save"]),
            ("pin", _T("贴图"), _T("把剪贴板图片\n钉在屏幕最上层"), ICONS["pin"]),
            ("full", _T("全屏截图"), _T("整个屏幕\n多显示器一起截"), ICONS["doc"]),
        ]
        self.shot_cards = {}
        for i, (key, title, desc, glyph) in enumerate(actions):
            card = tk.Frame(cards, bg=C["panel"], cursor="hand2")
            card.grid(row=0, column=i, sticky="nsew",
                      padx=(0 if i == 0 else 8, 0))
            W.round_corners(card, 12, fill=C["panel"], bg=C["bg"])
            cards.grid_columnconfigure(i, weight=1, uniform="card")
            icon = tk.Label(card, text=glyph, bg=C["panel"], fg=C["accent"],
                            font=(ICON_FONT, 17))
            icon.pack(pady=(12, 2))
            t = tk.Label(card, text=title, bg=C["panel"], fg=C["text"],
                         font=(UI_FONT, 10, "bold"))
            t.pack()
            d = tk.Label(card, text=desc, bg=C["panel"], fg=C["faint"],
                         font=(UI_FONT, 8), justify="center")
            d.pack(pady=(2, 4))
            hk = tk.Label(card, text="", bg=C["panel"], fg=C["accent_dark"],
                          font=(UI_FONT, 8))
            hk.pack(pady=(0, 10))
            for w in (card, icon, t, d, hk):
                w.bind("<Button-1>", lambda e, k=key: self._shot_action(k))
            self.shot_cards[key] = dict(frame=card, icon=icon, title=t,
                                        desc=d, hint=hk)

        tk.Frame(body, bg=C["border"], height=1).pack(side="top", fill="x")

        self.shot_preview = tk.Frame(body, bg=C["bg"])
        self.shot_preview.pack(side="top", fill="both", expand=True, pady=(10, 12))
        self._shot_preview_path = None

    def _shot_card_hints(self):
        """把当前快捷键显示在卡片上。"""
        for key in ("region", "full", "long", "pin"):
            card = self.shot_cards.get(key)
            if card:
                card["hint"].configure(text=self._hk_text(key))
        for key, lbl in (("board", getattr(self, "lbl_board_hint", None)),
                         ("zoom", getattr(self, "lbl_zoom_hint", None))):
            if lbl is not None:
                try:
                    lbl.configure(text=self._hk_text(key))
                except Exception:
                    pass
        try:
            self.lbl_shot_hint.configure(
                text=_T("截图自动保存在  %s") % os.path.basename(self._shot_dir()))
        except Exception:
            pass

    # ---------- 白板 / 放大镜页 ----------
    def _build_tool_page(self, parent, key, title, subtitle, steps, btn_text,
                         glyph, attr_hint, details=None):
        head = tk.Frame(parent, bg=C["bg"], height=48)
        head.pack(side="top", fill="x")
        head.pack_propagate(False)
        tk.Label(head, text=title, bg=C["bg"], fg=C["text"],
                 font=(UI_FONT, 11, "bold")).pack(side="left", padx=(20, 10))
        tk.Label(head, text=subtitle, bg=C["bg"], fg=C["faint"],
                 font=(UI_FONT, 9)).pack(side="left")

        body = tk.Frame(parent, bg=C["bg"])
        body.pack(side="top", fill="both", expand=True, padx=20)

        card = tk.Frame(body, bg=C["panel"])
        card.pack(side="top", fill="x", pady=(0, 14))
        W.round_corners(card, 12, fill=C["panel"], bg=C["bg"])
        inner = tk.Frame(card, bg=C["panel"])
        inner.pack(fill="x", padx=18, pady=16)

        tk.Label(inner, text=glyph, bg=C["panel"], fg=C["accent"],
                 font=(ICON_FONT, 22)).pack(side="left", padx=(0, 16))
        col = tk.Frame(inner, bg=C["panel"])
        col.pack(side="left", fill="x", expand=True)
        tk.Label(col, text=_T("怎么用"), bg=C["panel"], fg=C["text"],
                 font=(UI_FONT, 10, "bold"), anchor="w").pack(fill="x")
        for s in steps:
            tk.Label(col, text=s, bg=C["panel"], fg=C["subtle"],
                     font=(UI_FONT, 9), anchor="w", justify="left").pack(
                fill="x", pady=(2, 0))
        right = tk.Frame(inner, bg=C["panel"])
        right.pack(side="right", padx=(16, 0))
        PillButton(right, btn_text, lambda: self._shot_action(key),
                   bg=C["panel"], width=132, height=34, radius=17,
                   font_size=10).pack()
        hkl = tk.Label(right, text="", bg=C["panel"], fg=C["accent_dark"],
                       font=(UI_FONT, 9))
        hkl.pack(pady=(6, 0))
        setattr(self, attr_hint, hkl)

        tip = tk.Frame(body, bg=C["bg"])
        tip.pack(side="top", fill="x")
        tk.Label(tip, text=_T("产出会自动存到  %s  文件夹，右栏可回看")
                           % os.path.basename(self._shot_dir()),
                 bg=C["bg"], fg=C["faint"], font=(UI_FONT, 9),
                 anchor="w").pack(fill="x", pady=(2, 0))

        # 下半页：把工具栏里有什么一次列清楚，别让页面下半截空着
        if details:
            card2 = tk.Frame(body, bg=C["panel"],
                             highlightbackground=C["border"],
                             highlightthickness=1)
            card2.pack(side="top", fill="x", pady=(14, 0))
            grid = tk.Frame(card2, bg=C["panel"])
            grid.pack(fill="x", padx=18, pady=14)
            grid.columnconfigure(1, weight=1)
            tk.Label(grid, text=_T("工具栏一览"), bg=C["panel"], fg=C["text"],
                     font=(UI_FONT, 10, "bold"), anchor="w").grid(
                row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))
            # Label 的 width 单位是「平均字符宽」，中文会被算窄导致串列，
            # 所以按最长标签的像素宽定第一列
            f9 = tkfont.Font(family=UI_FONT, size=9)
            grid.columnconfigure(0, minsize=max(f9.measure(n)
                                                for n, _v in details) + 18)
            for i, (name, value) in enumerate(details, start=1):
                tk.Label(grid, text=name, bg=C["panel"], fg=C["subtle"],
                         font=(UI_FONT, 9), anchor="w").grid(
                    row=i, column=0, sticky="w", pady=3)
                tk.Label(grid, text=value, bg=C["panel"], fg=C["text"],
                         font=(UI_FONT, 9), anchor="w", justify="left",
                         wraplength=560).grid(
                    row=i, column=1, sticky="w", pady=3)
        return body

    def _build_board_page(self, parent):
        self._build_tool_page(
            parent, "board", _T("白板"), _T("整屏板书，随时擦改"),
            [_T("点下面按钮，主窗口会立刻隐藏，当前桌面成为白板底图"),
             _T("顶部工具栏选画笔 / 形状 / 文字 / 白板擦，可调颜色、粗细、字号"),
             _T("Ctrl+Z 撤销、Ctrl+Y 重做，Esc 退出（有未保存板书会提醒）")],
            _T("开始板书"), ICONS["edit"], "lbl_board_hint",
            details=[
                (_T("工具"), _T("画笔 / 直线 / 箭头 / 矩形 / 椭圆 / 五角星 / "
                         "三角 / 对勾 / 叉号 / 文字 / 白板擦")),
                (_T("颜色"), _T("红 · 橙 · 黄 · 绿 · 蓝 · 紫 · 黑 · 白")),
                (_T("粗细"), _T("2 / 4 / 8 / 16 / 28 像素")),
                (_T("字号"), _T("16 / 24 / 32 / 48 / 64 号（只影响文字）")),
                (_T("白板擦"), _T("沿路径把原始桌面贴回来——擦掉的是笔迹，露出的是桌面")),
                (_T("撤销"), _T("不限步数，Ctrl+Z / Ctrl+Y")),
                (_T("导出"), _T("PNG / JPEG / WEBP / BMP / GIF，另存为可选尺寸与质量")),
                (_T("工具栏"), _T("浮在鼠标所在那块屏幕的顶部中间，双屏也不会跑偏")),
            ])

    def _build_zoom_page(self, parent):
        self._build_tool_page(
            parent, "zoom", _T("放大镜"), _T("跟着鼠标走的实体镜"),
            [_T("点下面按钮，屏幕上就多一把放大镜，镜片跟着鼠标走"),
             _T("镜片里的内容实时放大，滚轮切 2x / 4x / 8x"),
             _T("Ctrl + 滚轮改整把镜子的大小；右键或 Esc 收起")],
            _T("召唤放大镜"), ICONS["search"], "lbl_zoom_hint",
            details=[
                (_T("倍数"), _T("2x / 4x / 8x，鼠标滚轮循环切换")),
                (_T("镜片大小"), _T("180 / 240 / 300 / 380 px，Ctrl + 滚轮循环切换")),
                (_T("跟随"), _T("镜片中心始终对着鼠标，划过哪里放大哪里")),
                (_T("画质"), _T("LANCZOS 重采样 + 轻度锐化，文字边缘不发虚")),
                (_T("不拍自己"), _T("窗口从抓屏里排除，不会出现镜中镜")),
                (_T("操作"), _T("右键 / Esc 收起；再按一次快捷键也能收起")),
            ])

    # ---------- 右侧：历史记录 ----------
    def _build_history(self, parent):
        head = tk.Frame(parent, bg=C["panel"], height=44)
        head.pack(side="top", fill="x")
        head.pack_propagate(False)
        tk.Label(head, text=_T("历史记录"), bg=C["panel"], fg=C["text"],
                 font=(UI_FONT, 10, "bold")).pack(side="left", padx=(14, 0))
        self.lbl_hist = tk.Label(head, text="", bg=C["panel"], fg=C["faint"],
                                 font=(UI_FONT, 9))
        self.lbl_hist.pack(side="right", padx=(0, 14))
        tk.Frame(parent, bg=C["border"], height=1).pack(side="top", fill="x")

        self.hist_holder = tk.Frame(parent, bg=C["panel"])
        self.hist_holder.pack(side="top", fill="both", expand=True)

        # --- 稿纸列表 ---
        self.hist_sheets = tk.Frame(self.hist_holder, bg=C["panel"])
        s_bottom = tk.Frame(self.hist_sheets, bg=C["panel"], height=48)
        s_bottom.pack(side="bottom", fill="x")
        s_bottom.pack_propagate(False)
        self.lbl_sheets = tk.Label(s_bottom, text="", bg=C["panel"], fg=C["faint"],
                                   font=(UI_FONT, 9))
        self.lbl_sheets.pack(side="left", padx=(14, 0))
        PillButton(s_bottom, _T("新稿纸"), self._new_sheet, glyph=ICONS["add"],
                   bg=C["panel"], width=104, height=30, radius=15).pack(
            side="right", padx=(0, 12), pady=9)
        self.scroll_sheets = ScrollFrame(self.hist_sheets, bg=C["panel"])
        self.scroll_sheets.pack(side="top", fill="both", expand=True, pady=(2, 0))

        # --- 换算历史 ---
        self.hist_unit = tk.Frame(self.hist_holder, bg=C["panel"])
        u_bottom = tk.Frame(self.hist_unit, bg=C["panel"], height=44)
        u_bottom.pack(side="bottom", fill="x")
        u_bottom.pack_propagate(False)
        tk.Label(u_bottom, text=_T("点一条可恢复那次换算"), bg=C["panel"],
                 fg=C["faint"], font=(UI_FONT, 8)).pack(side="left", padx=(14, 0))
        IconButton(u_bottom, ICONS["delete"], self._clear_unit_hist,
                   tip=_T("清空换算历史"), bg=C["panel"]).pack(side="right",
                                                          padx=(0, 12))
        self.scroll_unit = ScrollFrame(self.hist_unit, bg=C["panel"])
        self.scroll_unit.pack(side="top", fill="both", expand=True, pady=(4, 0))

        # --- 剪贴板：置顶 + 统计 ---
        self.hist_clips = tk.Frame(self.hist_holder, bg=C["panel"])
        stat = tk.Frame(self.hist_clips, bg=C["panel"])
        stat.pack(side="top", fill="x", padx=14, pady=(12, 6))
        self.lbl_stat = tk.Label(stat, text="", bg=C["panel"], fg=C["subtle"],
                                 font=(UI_FONT, 9), justify="left", anchor="w")
        self.lbl_stat.pack(fill="x")
        tk.Frame(self.hist_clips, bg=C["border"], height=1).pack(
            side="top", fill="x", padx=14, pady=(4, 0))
        tk.Label(self.hist_clips, text=_T("置顶"), bg=C["panel"], fg=C["faint"],
                 font=(UI_FONT, 8), anchor="w").pack(side="top", fill="x",
                                                     padx=14, pady=(8, 2))
        self.scroll_pinned = ScrollFrame(self.hist_clips, bg=C["panel"])
        self.scroll_pinned.pack(side="top", fill="both", expand=True)

        # --- 截图文件 ---
        self.hist_shot = tk.Frame(self.hist_holder, bg=C["panel"])
        p_bottom = tk.Frame(self.hist_shot, bg=C["panel"], height=44)
        p_bottom.pack(side="bottom", fill="x")
        p_bottom.pack_propagate(False)
        PillButton(p_bottom, _T("打开文件夹"), self._open_shot_dir, glyph=ICONS["folder"],
                   bg=C["panel"], width=110, height=30, radius=15,
                   font_size=9).pack(side="right", padx=(0, 12), pady=7)
        self.scroll_shots = ScrollFrame(self.hist_shot, bg=C["panel"])
        self.scroll_shots.pack(side="top", fill="both", expand=True, pady=(4, 0))

        self.hist_panels = {"calc": self.hist_sheets, "unit": self.hist_unit,
                            "clips": self.hist_clips, "shot": self.hist_shot,
                            "board": self._build_media_hist(self.hist_holder,
                                                            "board"),
                            "zoom": self._build_media_hist(self.hist_holder,
                                                           "zoom")}
        self.hist_sheets.pack(fill="both", expand=True)

    def _build_media_hist(self, parent, key):
        """白板 / 放大镜的产出列表（复用截图目录，按文件名前缀筛）。"""
        fr = tk.Frame(parent, bg=C["panel"])
        bottom = tk.Frame(fr, bg=C["panel"], height=44)
        bottom.pack(side="bottom", fill="x")
        bottom.pack_propagate(False)
        PillButton(bottom, _T("打开文件夹"), self._open_shot_dir,
                   glyph=ICONS["folder"], bg=C["panel"], width=110,
                   height=30, radius=15, font_size=9).pack(side="right",
                                                           padx=(0, 12), pady=7)
        sc = ScrollFrame(fr, bg=C["panel"])
        sc.pack(side="top", fill="both", expand=True, pady=(4, 0))
        setattr(self, "scroll_" + key, sc)
        return fr

    # ================= 启动与设置 =================
    def _apply_settings(self):
        topmost = self.store.get_int("topmost", 0) == 1
        winapi.set_topmost(self.root.winfo_id(), topmost)
        self._topmost = topmost
        self.btn_pin.set_color(C["accent"] if topmost else C["subtle"])

        monitor = self.store.get_int("monitor", 1) == 1
        self.sw_monitor.set(monitor)
        self._monitor = monitor

        # 设置菜单整棵树只建一次（见 _build_menu_tree）
        self._menu_root = None
        self._menu_ref = None
        self._menu_save = None
        # 重建界面（换风格/换语言）会再次走到这里：旧的预热定时器先撤掉，避免叠加
        _pj = getattr(self, "_prewarm_job", None)
        if _pj is not None:
            try:
                self.root.after_cancel(_pj)
            except Exception:
                pass
        self._prewarm_job = self.root.after(1200, self._prewarm_menu)

        page = self.store.get("page", "calc") or "calc"
        if page in self.pages:
            self._switch_page(page, save=False)
        self._shot_card_hints()

    # ---------- 界面风格（含皮带款式）切换 ----------
    def _set_theme(self, name):
        """切换界面风格：整套配色 + 皮带款式一起换，立即重建界面。"""
        if name not in W.THEMES or name == W.current_theme():
            return
        self.store.set("theme", name)
        W.apply_theme(name)
        try:
            W.setup_ttk(self.root)
        except Exception:
            pass
        self._rebuild_ui()
        self.toast.show(_T("界面风格：%s") % _T(W.THEMES[name]["name"]))

    def _set_language(self, code):
        """切换界面语言：立即重建界面并记住选择（'auto' = 跟随系统）。"""
        if code not in i18n.CODES:
            code = i18n.AUTO
        if code == i18n.preference():
            return
        self.store.set("lang", code)
        cur = i18n.set_preference(code)
        W.resolve_ui_font(self.root)
        try:
            W.setup_ttk(self.root)
        except Exception:
            pass
        self._rebuild_ui()
        # 托盘菜单文案也要跟着换：重建托盘图标
        if self._tray:
            try:
                self._tray.stop()
            except Exception:
                pass
            self._tray = None
            self._tray_hinted = False
            self._setup_tray()
            self._tray_sync()
        self.toast.show(_T("已切换语言：%s") % i18n.NAMES.get(cur, cur))

    def _rebuild_ui(self):
        """按当前主题配色原地重建全部控件。

        主题色在控件创建时就写死了，换风格必须重建；这里尽量把「用户看到哪」
        原样接回去：当前页、当前稿纸、搜索词、类型筛选、窗口大小/最大化状态。
        """
        page = self._page
        kind = getattr(self, "_clip_kind", None)
        try:
            self._save_now()
        except Exception:
            pass
        geo = self.root.geometry()
        try:
            zoomed = self.root.state() == "zoomed"
        except Exception:
            zoomed = False
        try:
            MacMenu.close_all()
        except Exception:
            pass
        self._clip_menu_ref = None
        try:
            self.toast._destroy()
        except Exception:
            pass
        # 重建期间 <Configure> 可能从正在销毁的 Text 上触发：期间不碰占位提示
        self._rebuilding = True
        try:
            for w in list(self.root.winfo_children()):
                try:
                    w.destroy()
                except Exception:
                    pass
            self.root.configure(bg=C["bg"])
            self._build()
            try:
                self.root.geometry(geo)
                if zoomed:
                    self.root.state("zoomed")
            except Exception:
                pass
            self._clip_kind = kind
            self._apply_settings()
            # 搜索框：有搜索词就恢复成已输入状态（占位符被顶掉）
            if self._clip_query:
                self._search_ph = False
                self.ent_search.delete(0, "end")
                self.ent_search.insert(0, self._clip_query)
                self.ent_search.configure(fg=C["text"])
            self._paint_kind()
            if self._page != page:
                self._switch_page(page, save=False)
            self._refresh_sheets()
            self._load_sheet(self.current_sheet)
            self._refresh_clips()
            self._refresh_unit_hist()
            self._shot_card_hints()
            self._update_counts()
        finally:
            self._rebuilding = False

    def _restore_geometry(self):
        geo = self.store.get("geometry", "")
        if not geo:
            return
        try:
            size, xs, ys = geo.replace("+-", "+-").split("+")
            w, h = [int(v) for v in size.split("x")]
            x, y = int(xs), int(ys)
        except Exception:
            return
        try:
            vx = winapi.user32.GetSystemMetrics(76)
            vy = winapi.user32.GetSystemMetrics(77)
            vw = winapi.user32.GetSystemMetrics(78)
            vh = winapi.user32.GetSystemMetrics(79)
        except Exception:
            return
        if w < 700 or h < 420:
            return
        if x + 80 < vx or y + 40 < vy or x > vx + vw - 100 or y > vy + vh - 60:
            return
        try:
            self.root.geometry("%dx%d+%d+%d" % (w, h, x, y))
        except Exception:
            pass

    def _save_geometry(self):
        try:
            self.store.set("geometry", self.root.geometry())
        except Exception:
            pass

    def _boot(self):
        sheets = self.store.sheets()
        if not sheets:
            sid = self.store.create_sheet("")
            sheets = self.store.sheets()
            self.current_sheet = sid
        else:
            self.current_sheet = sheets[0]["id"]
        self._refresh_sheets()
        self._load_sheet(self.current_sheet)
        self._auto_clean()            # 按「自动清理」设置清一次旧记录
        self._archive_old_clips()     # 超过 30 天的记录归档到剪贴板文件夹
        self._refresh_clips()
        self._update_counts()
        self._start_clip_monitor()
        self._start_fg_watch()
        self._start_daily()
        self._start_hotkeys()
        self._poll_hotkeys()
        self._setup_tray()
        self._poll_tray()
        self._start_show_watch()

    # ================= 编辑器逻辑 =================
    def _on_txt_configure(self):
        """Text 尺寸变化时重排占位提示；重建界面（销毁控件）途中不碰它。"""
        if getattr(self, "_rebuilding", False):
            return
        self._place_placeholder()

    def _place_placeholder(self):
        """让「计算公式」提示与第一行文字严格对齐（Text 的 place 会被 padx/pady 偏移）。

        有内容时必须藏起来：窗口缩放 / 重建界面都会触发 <Configure>，不判断的话
        占位提示会重新贴到第一行文字上，出现重影。这里只看 _compute 缓存的标志，
        不在 <Configure> 回调里读 Text 全文——既省开销，也避免在控件销毁/重建途中
        重入 Tcl（打包版实测会在这种重入里崩在 tcl86t.dll）。
        """
        if getattr(self, "_ph_hidden", False):
            try:
                self.ph.place_forget()
            except Exception:
                pass
            return
        try:
            if not self.ph.winfo_exists():
                return
            self.txt_in.update_idletasks()
            box = self.txt_in.bbox("1.0")
            lh = self.ph.winfo_reqheight()
            pady = int(self.txt_in.cget("pady"))
            if box:
                bx, by, bw, bh = box
                self.ph.place(x=bx, y=by - pady + (bh - lh) // 2)
            else:
                self.ph.place(x=0, y=14)
        except Exception:
            try:
                self.ph.place(x=0, y=14)
            except Exception:
                pass

    def _on_vscroll(self, *args):
        try:
            self.vsb.set(*args)
        except Exception:
            return
        try:
            self.txt_res.yview_moveto(args[0])
            self.txt_pick.yview_moveto(args[0])
        except Exception:
            pass

    def _wheel_forward(self, event):
        first, last = self.txt_in.yview()
        self.txt_res.yview_moveto(first)
        self.txt_pick.yview_moveto(first)
        self.txt_in.yview_scroll(int(-event.delta / 120), "units")
        first, last = self.txt_in.yview()
        self.txt_res.yview_moveto(first)
        self.txt_pick.yview_moveto(first)
        return "break"

    def _on_modified(self, _=None):
        if not self.txt_in.edit_modified():
            return
        self.txt_in.edit_modified(False)
        if self._locked:
            return
        self._set_dirty(True)
        self._schedule_compute()
        self._schedule_save()

    def _schedule_compute(self):
        if self._compute_job:
            try:
                self.root.after_cancel(self._compute_job)
            except Exception:
                pass
        self._compute_job = self.root.after(45, self._compute)

    def _compute(self):
        self._compute_job = None
        content = self.txt_in.get("1.0", "end-1c")
        lines = content.split("\n")
        self._sync_picked(lines)
        eff = self._effective_picked(lines)
        try:
            results, total, names, cnt = process_lines(lines, picked=eff or None)
        except Exception:
            results, total, cnt = [], 0.0, 0
        self._last_results = results
        self._render_results(results)
        self._render_picks(lines)
        self.lbl_total.configure(text=fmt_num(total) if cnt else "0")
        nlines = sum(1 for l in lines if l.strip())
        self._stat_text = (_T("%d 行 · %d 个结果") % (nlines, cnt)) if nlines else ""
        self.lbl_stat.configure(text=self._stat_text)
        if eff:
            self.lbl_pick.configure(text=_T("仅勾选 %d 行") % len(eff))
        else:
            self.lbl_pick.configure(text="")
        self._ph_hidden = bool(content.strip())
        if self._ph_hidden:
            self.ph.place_forget()
        else:
            self._place_placeholder()
        self._update_caret_line()

    def _effective_picked(self, lines):
        """只留真正能算出结果的行，避免「勾了注释行 → 合计变 0」这种迷惑现象。"""
        return {i for i in self._picked
                if 1 <= i <= len(lines) and _pickable(lines[i - 1])}

    # ---------- 勾选行 ----------
    def _sync_picked(self, lines):
        """行数变了就把勾选行号平移过去，别让勾选跳到别的算式上。"""
        old = self._prev_lines
        self._prev_lines = list(lines)
        if old is None or not self._picked or len(old) == len(lines):
            return
        new = remap_picked(self._picked, old, lines)
        if new != self._picked:
            self._picked = new
            self._pick_dirty = True
            self._schedule_save()

    def _render_picks(self, lines):
        """左侧勾选栏：一行一个方框，勾上的用强调色。

        空行和注释行不画框——它们本来就不参与合计，画个框只会让人白点。
        """
        w = self.txt_pick
        w.configure(state="normal")
        w.delete("1.0", "end")
        for i, line in enumerate(lines, start=1):
            if i > 1:
                w.insert("end", "\n")
            if not _pickable(line):
                continue
            on = i in self._picked
            w.insert("end", ICONS["boxon"] if on else ICONS["box"],
                     "on" if on else "off")
        w.configure(state="disabled")
        try:
            w.yview_moveto(self.txt_in.yview()[0])
        except Exception:
            pass

    def _pick_click(self, event):
        """点方框切换这一行的勾选；空行、注释行不响应。"""
        try:
            idx = int(self.txt_pick.index("@%d,%d" % (event.x, event.y)).split(".")[0])
        except Exception:
            return "break"
        try:
            text = self.txt_in.get("%d.0" % idx, "%d.0 lineend" % idx)
        except Exception:
            text = ""
        if not _pickable(text):
            return "break"
        if idx in self._picked:
            self._picked.discard(idx)
        else:
            self._picked.add(idx)
        self._pick_dirty = True
        self._schedule_save()
        self._compute()
        try:
            self.txt_in.mark_set("insert", "%d.0" % idx)
        except Exception:
            pass
        self._update_caret_line()
        return "break"

    def _toggle_pick_all(self):
        """全选 / 全不选：只对能算出结果的行生效。"""
        lines = self.txt_in.get("1.0", "end-1c").split("\n")
        usable = {i for i, l in enumerate(lines, start=1) if _pickable(l)}
        if usable and usable <= self._picked:
            self._picked = set()
            self.toast.show(_T("已全不选，合计恢复为全部"))
        else:
            self._picked = usable
            self.toast.show(_T("已全选 %d 行") % len(usable))
        self._pick_dirty = True
        self._schedule_save()
        self._compute()

    def _render_results(self, results):
        """右侧结果栏：每行「= 结果」，与左侧逐行对齐。"""
        res = self.txt_res
        res.configure(state="normal")
        res.delete("1.0", "end")
        only_empty = (len(results) == 1 and results[0].kind == "empty")
        for i, r in enumerate(results):
            if i:
                res.insert("end", "\n")
            if r.kind == "comment":
                continue
            show = r.kind in ("value", "assign", "date", "error") or only_empty
            if not show:
                continue
            res.insert("end", "= ", "eq")
            if not r.text:
                continue
            if r.kind == "error":
                res.insert("end", r.text, "err")
            else:
                res.insert("end", r.text + "  ", "val")
        res.configure(state="disabled")

    def _update_caret_line(self, _=None):
        try:
            idx = int(self.txt_in.index("insert").split(".")[0])
        except Exception:
            return
        try:
            line_text = self.txt_in.get("%d.0" % idx, "%d.0 lineend" % idx)
        except Exception:
            line_text = ""
        for t in (self.txt_in, self.txt_res, self.txt_pick):
            t.tag_remove("cur", "1.0", "end")
            if not line_text.strip() and idx > 1:
                continue                      # 空行不画色带，免得出现一条灰杠
            try:
                t.tag_add("cur", "%d.0" % idx, "%d.0" % (idx + 1))
            except Exception:
                try:
                    t.tag_add("cur", "%d.0" % idx, "end")
                except Exception:
                    pass
        self._update_selection_sum()

    def _update_selection_sum(self):
        """选中多行时，状态栏显示这几行的合计（对账时好用）。"""
        try:
            sel = self.txt_in.tag_ranges("sel")
            results = getattr(self, "_last_results", None)
            if not sel or not results:
                if getattr(self, "_stat_text", "") is not None:
                    self.lbl_stat.configure(text=self._stat_text)
                return
            a = int(str(sel[0]).split(".")[0])
            b = int(str(sel[1]).split(".")[0])
            chunk = results[a - 1:b]
            vals = [r.value for r in chunk if r.value is not None]
            if not vals:
                self.lbl_stat.configure(text=_T("选中 %d 行") % (b - a + 1))
                return
            self.lbl_stat.configure(
                text=_T("选中 %d 行 · 小计 %s") % (b - a + 1, fmt_num(sum(vals))))
        except Exception:
            pass

    def _set_dirty(self, dirty):
        self._dirty = dirty
        self._paint_brand_state()

    def _paint_brand_state(self):
        """品牌名旁边的小字：当前稿纸名 · 保存状态。"""
        st = _T("编辑中…") if self._dirty else _T("已保存")
        name = getattr(self, "_sheet_title", "") or ""
        txt = ("%s · %s" % (name, st)) if name else st
        self.lbl_state.configure(text=txt,
                                 fg=C["accent"] if self._dirty else C["subtle"])

    def _schedule_save(self):
        if self._save_job:
            try:
                self.root.after_cancel(self._save_job)
            except Exception:
                pass
        self._save_job = self.root.after(700, self._save_now)

    def _save_now(self):
        self._save_job = None
        if not self.current_sheet or not (self._dirty or self._pick_dirty):
            return
        content = self.txt_in.get("1.0", "end-1c")
        try:
            self.store.update_sheet(self.current_sheet, content=content,
                                    picked=encode_picked(self._picked))
        except Exception:
            return
        self._pick_dirty = False
        self._set_dirty(False)
        row = self._sheet_rows.get(self.current_sheet)
        if row:
            s = self.store.get_sheet(self.current_sheet)
            if s:
                row["t1"].configure(text=fmt_dt(s["updated_at"]))
                row["t2"].configure(
                    text=fit_text(one_line(s["content"], 200), 216, (UI_FONT, 9)) or _T("空白稿纸"))

    # ================= 稿纸 =================
    def _refresh_sheets(self):
        self.scroll_sheets.clear()
        self._sheet_rows = {}
        for s in self.store.sheets():
            self._add_sheet_row(s)
        self.scroll_sheets.bind_wheel_tree()
        self.lbl_sheets.configure(text=_T("共 %d 张") % len(self._sheet_rows))

    def _add_sheet_row(self, s):
        sid = s["id"]
        sel = (sid == self.current_sheet)
        bg = C["sel"] if sel else C["panel"]
        row = tk.Frame(self.scroll_sheets.inner, bg=bg, cursor="hand2")
        row.pack(fill="x")
        bar = tk.Frame(row, width=3, bg=C["accent"] if sel else bg)
        bar.pack(side="left", fill="y")
        inner = tk.Frame(row, bg=bg)
        inner.pack(side="left", fill="x", expand=True, padx=(9, 8), pady=6)
        title = s.get("title") or s["created_at"]
        if title.count("-") == 2 and ":" in title:
            title = fmt_dt(title)
        t1 = tk.Label(inner, text=title, bg=bg, fg=C["text"],
                      font=(UI_FONT, 10), anchor="w")
        t1.pack(fill="x")
        prev = fit_text(one_line(s.get("content", ""), 200), 216, (UI_FONT, 9)) or _T("空白稿纸")
        t2 = tk.Label(inner, text=prev, bg=bg, fg=C["faint"],
                      font=(UI_FONT, 9), anchor="w")
        t2.pack(fill="x", pady=(1, 0))

        widgets_map = dict(frame=row, inner=inner, bar=bar, t1=t1, t2=t2, data=s)
        for w in (row, inner, t1, t2):
            w.bind("<Button-1>", lambda e, i=sid: self._select_sheet(i))
            w.bind("<Button-3>", lambda e, i=sid: self._sheet_menu(e, i))
            w.bind("<Enter>", lambda e, m=widgets_map: self._hover_row(m, True))
            w.bind("<Leave>", lambda e, m=widgets_map: self._hover_row(m, False))
        self._sheet_rows[sid] = widgets_map

    def _hover_row(self, m, on):
        sid = m["data"]["id"]
        if sid == self.current_sheet:
            return
        color = C["panel2"] if on else C["panel"]
        for w in (m["frame"], m["inner"], m["t1"], m["t2"]):
            w.configure(bg=color)

    def _paint_selection(self):
        for sid, m in self._sheet_rows.items():
            sel = (sid == self.current_sheet)
            bg = C["accent_soft"] if sel else C["panel"]
            for w in (m["frame"], m["inner"], m["t1"], m["t2"]):
                w.configure(bg=bg)
            m["bar"].configure(bg=C["accent"] if sel else bg)

    def _select_sheet(self, sid):
        if sid == self.current_sheet:
            return
        self._save_now()
        self._load_sheet(sid)

    def _load_sheet(self, sid):
        s = self.store.get_sheet(sid)
        if not s:
            return
        self.current_sheet = sid
        self._locked = bool(s["locked"])
        self._picked = decode_picked(s.get("picked"))
        self._prev_lines = (s["content"] or "").split("\n")
        self._pick_dirty = False
        self.txt_in.configure(state="normal")
        self.txt_in.delete("1.0", "end")
        self.txt_in.insert("1.0", s["content"] or "")
        self.txt_in.edit_modified(False)
        if self._locked:
            self.txt_in.configure(state="disabled")
        title = s.get("title") or s["created_at"]
        if title.count("-") == 2 and ":" in title:
            title = fmt_dt(title)
        self._sheet_title = title
        self.btn_lock.set_glyph(ICONS["lock"] if self._locked else ICONS["unlock"],
                                C["accent"] if self._locked else C["subtle"])
        self._set_dirty(False)
        self._paint_selection()
        self._compute()
        self.txt_in.focus_set()
        self.txt_in.mark_set("insert", "end-1c")

    def _new_sheet(self):
        self._save_now()
        sid = self.store.create_sheet("")
        self._refresh_sheets()
        self._load_sheet(sid)
        self._update_counts()
        self.toast.show(_T("已新建稿纸"))
        self.txt_in.focus_set()

    def _sheet_menu(self, event, sid):
        m = MacMenu(self.root, tearoff=0, font=(UI_FONT, 9))
        m.add_command(label=_T("重命名"), command=lambda: self._rename_sheet(sid))
        m.add_command(label=_T("复制全文"), command=lambda: self._copy_sheet(sid))
        m.add_command(label=_T("导出为 txt"), command=lambda: self._export_sheet(sid))
        m.add_separator()
        m.add_command(label=_T("删除"), command=lambda: self._delete_sheet(sid))
        try:
            m.tk_popup(event.x_root, event.y_root)
        finally:
            m.grab_release()

    def _rename_sheet(self, sid=None):
        sid = sid or self.current_sheet
        s = self.store.get_sheet(sid)
        if not s:
            return
        cur = s.get("title") or ""
        if cur.count("-") == 2 and ":" in cur:
            cur = fmt_dt(cur)
        new = simpledialog.askstring(_T("重命名稿纸"), _T("名称："), initialvalue=cur,
                                     parent=self.root)
        if not new:
            return
        self.store.update_sheet(sid, title=new.strip())
        self._refresh_sheets()
        if sid == self.current_sheet:
            self._sheet_title = new.strip()
            self._paint_brand_state()

    def _delete_sheet(self, sid):
        if len(self.store.sheets()) <= 1:
            messagebox.showinfo(_T("提示"), _T("至少保留一张稿纸。"), parent=self.root)
            return
        if not messagebox.askyesno(_T("删除稿纸"), _T("确定删除这张稿纸？删除后不可恢复。"),
                                   parent=self.root):
            return
        self.store.delete_sheet(sid)
        if sid == self.current_sheet:
            sheets = self.store.sheets()
            self.current_sheet = sheets[0]["id"]
            self._refresh_sheets()
            self._load_sheet(self.current_sheet)
        else:
            self._refresh_sheets()
        self._update_counts()
        self.toast.show(_T("已删除"))

    def _copy_sheet(self, sid=None):
        sid = sid or self.current_sheet
        s = self.store.get_sheet(sid)
        if s:
            self._copy_text(s["content"] or "")

    def _copy_results(self):
        content = self.txt_in.get("1.0", "end-1c")
        lines = content.split("\n")
        results, total, _, cnt = process_lines(lines)
        out = []
        for line, r in zip(lines, results):
            if r.kind in ("value", "assign") and line.strip():
                out.append("%s  =  %s" % (line.rstrip(), r.text))
            elif line.strip():
                out.append(line)
        self._copy_text("\n".join(out))

    def _export_sheet(self, sid=None):
        sid = sid or self.current_sheet
        s = self.store.get_sheet(sid)
        if not s:
            return
        content = s["content"] or ""
        if sid == self.current_sheet:
            content = self.txt_in.get("1.0", "end-1c")
        lines = content.split("\n")
        # 导出的合计要和界面上看到的一致：当前稿纸用实时勾选，其他稿纸用存库的勾选
        raw = self._picked if sid == self.current_sheet else decode_picked(s.get("picked"))
        picked = {i for i in raw if 1 <= i <= len(lines) and _pickable(lines[i - 1])}
        results, total, _, cnt = process_lines(lines, picked=picked or None)
        out = []
        for line, r in zip(lines, results):
            if r.kind in ("value", "assign") and line.strip():
                out.append("%s  =  %s" % (line.rstrip(), r.text))
            else:
                out.append(line)
        if cnt:
            out.append("")
            if picked:
                out.append(_T("合计（仅勾选 %d 行）：%s") % (len(picked), fmt_num(total)))
            else:
                out.append(_T("合计：%s") % fmt_num(total))
        default = (s.get("title") or now_str()).replace("/", "-").replace(":", "")
        path = filedialog.asksaveasfilename(
            parent=self.root, title=_T("导出稿纸"),
            defaultextension=".txt",
            initialfile="%s.txt" % default,
            filetypes=[(_T("文本文件"), "*.txt"), (_T("所有文件"), "*.*")])
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8-sig") as f:
                f.write("\n".join(out))
            self.toast.show(_T("已导出"))
        except Exception as e:
            messagebox.showerror(_T("导出失败"), str(e), parent=self.root)

    def _clear_sheet(self):
        if self._locked:
            return
        if not self.txt_in.get("1.0", "end-1c").strip():
            return
        if not messagebox.askyesno(_T("清空"), _T("清空当前稿纸的内容？"), parent=self.root):
            return
        self.txt_in.delete("1.0", "end")
        self._picked = set()
        self._pick_dirty = True
        self._set_dirty(True)
        self._compute()
        self._save_now()

    def _toggle_lock(self):
        self._locked = not self._locked
        self.store.update_sheet(self.current_sheet, locked=self._locked)
        if self._locked:
            self.txt_in.configure(state="disabled")
            self.btn_lock.set_glyph(ICONS["lock"], C["accent"])
            self.toast.show(_T("已锁定，点击解锁"))
        else:
            self.txt_in.configure(state="normal")
            self.btn_lock.set_glyph(ICONS["unlock"], C["subtle"])
            self.txt_in.focus_set()
            self.toast.show(_T("已解锁"))

    def _insert_date(self):
        if self._locked:
            return
        self.txt_in.insert("insert", datetime.now().strftime("%Y/%m/%d "))
        self._set_dirty(True)
        self._compute()
        self.txt_in.focus_set()

    # ================= 剪贴板 =================
    def _start_clip_monitor(self):
        if self._clip_thread and self._clip_thread.is_alive():
            return
        self._clip_stop = False
        self._clip_thread = threading.Thread(target=self._clip_loop, daemon=True)
        self._clip_thread.start()

    def _clip_loop(self):
        last_seq = self._clip_base_seq or winapi.clipboard_seq()
        while not self._clip_stop:
            time.sleep(0.35)
            try:
                seq = winapi.clipboard_seq()
                if seq == last_seq:
                    continue
                last_seq = seq
                if not self._monitor:
                    continue
                if time.time() - self._self_copy_ts < 0.8:
                    continue                      # 自己刚写进去的，别抓回来
                if winapi.clipboard_excluded():
                    continue                      # 密码管理器标记了「别记录」
                text = winapi.get_clipboard_text()
                if not text:
                    for _ in range(3):
                        time.sleep(0.09)
                        text = winapi.get_clipboard_text()
                        if text:
                            break
                if text and text.strip():
                    if len(text) > 2000000:
                        continue                  # 超过 200 万字符直接跳过，避免拖慢剪贴板
                    if self._last_self_copy is not None and text == self._last_self_copy:
                        continue
                    if self.store.add_clip(text, "text"):
                        self.root.after(0, self._on_new_clip)
                    continue
                kind, payload = winapi.grab_clipboard()
                if kind == "image":
                    if self._save_image_clip(payload):
                        self.root.after(0, self._on_new_clip)
                elif kind == "files":
                    if self._save_files_clip(payload):
                        self.root.after(0, self._on_new_clip)
            except Exception:
                continue

    # ---------- 图片 / 文件入库 ----------
    def image_dir(self):
        d = os.path.join(self.store.dir, IMG_DIR)
        os.makedirs(d, exist_ok=True)
        return d

    def _save_image_clip(self, img):
        try:
            import io
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            data = buf.getvalue()
        except Exception:
            return False
        if len(data) > 12 * 1024 * 1024:
            return False
        digest = hashlib.sha1(data).hexdigest()
        old = self.store.exists_hash(digest)
        if old:
            self.store.bump(digest)
            return False
        name = "%s_%s.png" % (datetime.now().strftime("%Y%m%d-%H%M%S"), digest[:8])
        folder = self.image_dir()
        try:
            with open(os.path.join(folder, name), "wb") as f:
                f.write(data)
            thumb = img.copy()
            thumb.thumbnail((248, 190))
            thumb.save(os.path.join(folder, name[:-4] + "_t.png"), format="PNG")
        except Exception:
            return False
        kb = len(data) / 1024.0
        size = "%.0f KB" % kb if kb < 1024 else "%.1f MB" % (kb / 1024)
        meta = "%d×%d · %s" % (img.width, img.height, size)
        return bool(self.store.add_clip(IMG_DIR + "/" + name, "image", meta, digest))

    def _save_files_clip(self, paths):
        try:
            paths = [p for p in paths if os.path.exists(p)][:200]
        except Exception:
            return False
        if not paths:
            return False
        content = json.dumps(paths, ensure_ascii=False)
        digest = hashlib.sha1(content.encode("utf-8")).hexdigest()
        if self.store.exists_hash(digest):
            self.store.bump(digest)
            return False
        meta = _T("%d 个文件") % len(paths)
        return bool(self.store.add_clip(content, "files", meta, digest))

    def _on_new_clip(self):
        self._update_counts()
        if self._page == "clips":
            self._schedule_clip_refresh()

    def _schedule_clip_refresh(self):
        if self._clip_job:
            try:
                self.root.after_cancel(self._clip_job)
            except Exception:
                pass
        self._clip_job = self.root.after(250, self._refresh_clips)

    def _refresh_clips(self, keep_scroll=False):
        self._clip_job = None
        span = self._clip_span if self._clip_span in (7, 30) else 30
        items = self.store.clips(self._clip_query, 400, kind=self._clip_kind,
                                 days=span)
        self.clip_list.set_items(items, keep_scroll=keep_scroll)
        self._refresh_pinned()
        self._update_counts()
        self._update_clip_notice()

    def _refresh_pinned(self):
        """右栏「置顶」：只列置顶条目，方便随时取。"""
        self.scroll_pinned.clear()
        rows = self.store.clips("", 60, pinned_only=True)
        counts = self.store.kind_counts()
        self.lbl_stat.configure(
            text=_T("共 %d 条\n文字 %d   ·   图片 %d   ·   文件 %d")
                 % (sum(counts.values()), counts.get("text", 0),
                    counts.get("image", 0), counts.get("files", 0)))
        if not rows:
            tk.Label(self.scroll_pinned.inner, text=_T("点击条目右侧的图钉可置顶"),
                     bg=C["panel"], fg=C["faint"], font=(UI_FONT, 9),
                     justify="center").pack(pady=24)
            return
        for it in rows:
            row = tk.Frame(self.scroll_pinned.inner, bg=C["panel"], cursor="hand2")
            row.pack(fill="x")
            kind = it.get("kind") or "text"
            if kind == "image":
                body = _T("[图片] ") + (it.get("meta") or "")
            elif kind == "files":
                body = _T("[文件] ") + file_names(it.get("extra") or "")
            else:
                body = one_line(it.get("preview") or "", 34)
            lbl = tk.Label(row, text=body, bg=C["panel"], fg=C["text"],
                           font=(UI_FONT, 9), anchor="w", justify="left")
            lbl.pack(fill="x", padx=(14, 10), pady=5)
            for w in (row, lbl):
                w.bind("<Button-1>", lambda e, d=it: self._paste_clip(d))
                w.bind("<Button-3>", lambda e, d=it: self._clip_menu(d, e.x_root, e.y_root))
        self.scroll_pinned.bind_wheel_tree()

    def _asset_path(self, rel):
        return os.path.join(self.store.dir, (rel or "").replace("/", os.sep))

    # ---------- 提示横幅 / 归档 / 清理 ----------
    def _update_clip_notice(self):
        """根据归档结果与占用情况，决定是否在列表上方显示提示条。"""
        if self._notice_muted:
            return self._pack_banner(False)
        st = self.store.clip_stats()
        msg = ""
        if self._archive_note > 0:
            msg = (_T("已把 %d 条超过 30 天的历史记录归档到「剪贴板归档」文件夹，"
                   "可点右侧文件夹按钮查看") % self._archive_note)
        else:
            need = []
            if st["bytes"] > 80 * 1024 * 1024:
                need.append(_T("已占用 %s") % fmt_size(st["bytes"]))
            elif st["total"] > 2000:
                need.append(_T("已累积 %d 条") % st["total"])
            elif self.store.get_int("keep_days", 0) == 0 and st["oldest"]:
                try:
                    old = datetime.strptime(st["oldest"], "%Y-%m-%d %H:%M:%S")
                    if (datetime.now() - old).days >= 60:
                        need.append(_T("最早的记录已是 %d 天前") % (datetime.now() - old).days)
                except Exception:
                    pass
            if need:
                msg = _T("剪贴板历史%s，建议清理一下（点上方清理按钮可定期自动清理）") % "，".join(need)
        if msg:
            self.lbl_banner.configure(text=msg)
        self._pack_banner(bool(msg))

    def _pack_banner(self, on):
        if on == self._banner_packed:
            return
        self._banner_packed = on
        if on:
            self.clip_banner.pack(side="top", fill="x", padx=(14, 10), pady=(0, 6),
                                  before=self.clip_list.master)
        else:
            self.clip_banner.pack_forget()

    def _mute_notice(self):
        self._notice_muted = True
        self._archive_note = 0
        self._pack_banner(False)

    def _archive_old_clips(self):
        """超过归档天数（默认 30 天）的非置顶记录 → 剪贴板归档/*.txt。"""
        days = self.store.get_int("clip_archive_days", 30)
        if days <= 0:
            return 0
        try:
            n, _path = self.store.archive_old(days)
        except Exception:
            return 0
        if n:
            self._archive_note = n
        return n

    def _open_clip_folder(self):
        winapi.open_folder(self.store.archive_dir())

    def _show_clean_menu(self):
        m = MacMenu(self.root, font=(UI_FONT, 9))
        for n in (7, 30, 90):
            cnt = self.store.count_before(n)
            m.add_command(label=_T("清理 %d 天前的记录（%d 条）") % (n, cnt),
                          command=lambda k=n: self._clean_clips_days(k),
                          state="normal" if cnt else "disabled")
        m.add_separator()
        m.add_command(label=_T("清空全部（保留置顶）"), command=self._clear_clips)
        m.add_separator()
        m.add_command(label=_T("打开剪贴板文件夹"), command=self._open_clip_folder)
        self._clip_menu_ref = m
        # 以按钮所在屏为准；不要再用 max(10, x) 硬夹——副屏在主屏左侧时
        # 坐标是负数，硬夹会把它拽回主屏
        bx = self.clip_sb.winfo_rootx()
        by = self.clip_sb.winfo_rooty()
        m.popup(bx - 150, by - 10, anchor=(bx, by))

    def _clean_clips_days(self, days):
        cnt = self.store.count_before(days)
        if not cnt:
            self.toast.show(_T("没有 %d 天前的记录") % days)
            return
        if not messagebox.askyesno(
                _T("清理剪贴板历史"),
                _T("删除 %d 天前的 %d 条记录？\n置顶的内容会保留。") % (days, cnt),
                parent=self.root):
            return
        n = self.store.clean_old(days)
        self._refresh_clips()
        self.toast.show(_T("已清理 %d 条记录") % n)

    def _clear_clips(self):
        n = self.store.clip_count()
        if not n:
            self.toast.show(_T("历史已经是空的"))
            return
        if not messagebox.askyesno(_T("清空剪贴板历史"),
                                   _T("清空全部非置顶记录？置顶内容会保留。"),
                                   parent=self.root):
            return
        n2 = self.store.clear_clips()
        self._refresh_clips()
        self.toast.show(_T("已清空 %d 条") % n2)

    # ---------- 点击粘贴 / 复制 ----------
    def _copy_clip(self, it, silent=False):
        """把这条记录写回系统剪贴板。成功返回 True。"""
        kind = it.get("kind") or "text"
        self._self_copy_ts = time.time()
        ok = False
        if kind == "image":
            full = self._asset_path(it.get("extra") or "")
            try:
                from PIL import Image
                img = Image.open(full)
                img.load()
            except Exception:
                if not silent:
                    self.toast.show(_T("图片文件已丢失"))
                return False
            ok = winapi.set_clipboard_image(img)
        elif kind == "files":
            try:
                paths = json.loads(it.get("extra") or "[]")
            except Exception:
                paths = []
            ok = winapi.set_clipboard_files(paths)
            if not ok and not silent:
                self.toast.show(_T("文件已不存在，无法复制"))
        else:
            content = self.store.clip_content(it["id"])
            if not content:
                if not silent:
                    self.toast.show(_T("这条内容已丢失"))
                return False
            self._last_self_copy = content
            ok = winapi.set_clipboard_text(content)
        if not ok and not silent:
            self.toast.show(_T("复制失败，请重试"))
        return bool(ok)

    def _paste_clip(self, it):
        """点击条目：写入剪贴板 → 切回上一个输入窗口 → 自动 Ctrl+V。"""
        if not self._copy_clip(it, silent=True):
            self.toast.show(_T("内容已丢失，无法粘贴"))
            return
        target = self._last_foreign
        want = self.store.get_int("click_paste", 1) == 1
        if (want and target and winapi.is_window(target)
                and not winapi.is_desktop_window(target)
                and winapi.window_pid(target) != os.getpid()):
            self.toast.show(_T("已粘贴到输入窗口"))
            threading.Thread(target=self._do_paste, args=(target,),
                             daemon=True).start()
        else:
            self.toast.show(_T("已复制到剪贴板"))

    def _do_paste(self, hwnd):
        try:
            winapi.paste_to_window(hwnd, 50)
        except Exception:
            pass

    def _track_foreign(self):
        """记住最近一个不是本程序的外部前台窗口（切到别处输入时粘贴的目标）。"""
        try:
            fg = winapi.foreground_hwnd()
            if (fg and fg != self._root_hwnd
                    and winapi.window_pid(fg) != os.getpid()
                    and not winapi.is_tool_window(fg)):
                self._last_foreign = fg
        except Exception:
            pass

    def _start_fg_watch(self):
        self._root_hwnd = winapi.root_hwnd(self.root) or 0
        self._fg_job = self.root.after(350, self._fg_tick)

    def _fg_tick(self):
        self._track_foreign()
        try:
            self._fg_job = self.root.after(350, self._fg_tick)
        except Exception:
            self._fg_job = None

    def _clip_menu(self, it, x_root=None, y_root=None):
        m = MacMenu(self.root, font=(UI_FONT, 9))
        m.add_command(label=_T("粘贴到输入窗口"), command=lambda: self._paste_clip(it))
        m.add_command(label=_T("仅复制"), command=lambda: self._copy_clip(it))
        m.add_separator()
        label = _T("取消置顶") if it.get("pinned") else _T("置顶")
        m.add_command(label=label, command=lambda: self._toggle_pin(it))
        m.add_command(label=_T("定位文件"), command=lambda: self._locate_clip(it))
        m.add_separator()
        m.add_command(label=_T("删除"), command=lambda: self._delete_clip(it))
        self._clip_menu_ref = m
        if x_root is None:
            x_root, y_root = self.root.winfo_pointerxy()
        m.tk_popup(int(x_root), int(y_root))

    def _toggle_pin(self, it):
        on = not bool(it.get("pinned"))
        self.store.set_pin(it["id"], on)
        self._refresh_clips(keep_scroll=True)
        self.toast.show(_T("已置顶") if on else _T("已取消置顶"))

    def _delete_clip(self, it):
        self.store.delete_clip(it["id"])
        self._refresh_clips(keep_scroll=True)
        self.toast.show(_T("已删除"))

    def _locate_clip(self, it):
        """定位文件：图片/文件在资源管理器中选中；文本打开剪贴板归档文件夹。"""
        kind = it.get("kind") or "text"
        if kind == "image":
            full = self._asset_path(it.get("extra") or "")
            if os.path.isfile(full):
                subprocess.Popen(["explorer", "/select,", os.path.normpath(full)])
                return
            self.toast.show(_T("图片文件已不存在"))
            return
        if kind == "files":
            try:
                paths = json.loads(it.get("extra") or "[]")
            except Exception:
                paths = []
            for p in paths:
                if p and os.path.exists(p):
                    subprocess.Popen(["explorer", "/select,", os.path.normpath(p)])
                    return
            self.toast.show(_T("文件已不存在"))
            return
        self._open_clip_folder()

    def _on_monitor_toggle(self, value):
        self._monitor = bool(value)
        self.store.set("monitor", 1 if value else 0)
        self.toast.show(_T("已开启剪贴板监控") if value else _T("已暂停剪贴板监控"))
        self._tray_sync()

    def _toggle_click_paste(self):
        on = 0 if self.store.get_int("click_paste", 1) else 1
        self.store.set("click_paste", on)
        self.toast.show(_T("点击条目直接粘贴到输入窗口") if on else _T("点击条目只复制，不自动粘贴"))

    def _search_focus_in(self, _=None):
        if self._search_ph:
            self._search_ph = False
            self.ent_search.delete(0, "end")
            self.ent_search.configure(fg=C["text"])

    def _search_focus_out(self, _=None):
        if not self.ent_search.get().strip():
            self._search_ph = True
            self.ent_search.delete(0, "end")
            self.ent_search.insert(0, _T("搜索剪贴板内容…"))
            self.ent_search.configure(fg=C["faint"])

    def _on_search_key(self, _=None):
        if self._search_ph:
            return
        q = self.ent_search.get().strip()
        if q != self._clip_query:
            self._clip_query = q
            self._refresh_clips()

    def _clear_search(self):
        self._search_ph = True
        self.ent_search.delete(0, "end")
        self.ent_search.configure(fg=C["faint"])
        self._clip_query = ""
        self._refresh_clips()

    def _quick_copy(self, n):
        """Ctrl+1~9：粘贴列表里第 n 条（最近的排最前）。"""
        if self._page != "clips":
            self._switch_page("clips")
        rows = self.clip_list.items()
        if 0 < n <= len(rows):
            self._paste_clip(rows[n - 1])

    def _focus_search(self):
        self._switch_page("clips")
        self.ent_search.focus_set()

    # ================= 模块切换 =================
    def _switch_page(self, key, save=True):
        if key not in self.pages:
            return
        self._page = key

        for k, f in self.pages.items():
            if k == key:
                f.pack(fill="both", expand=True)
            else:
                f.pack_forget()
        for k, f in self.hist_panels.items():
            if k == key:
                f.pack(fill="both", expand=True)
            else:
                f.pack_forget()

        if key == "calc":
            try:
                self.txt_in.focus_set()
            except Exception:
                pass
        elif key == "unit":
            self.unit_panel.focus_first()
        elif key == "clips":
            self._refresh_clips()
        elif key == "shot":
            self._refresh_shots()
            self._shot_card_hints()
        elif key in ("board", "zoom"):
            self._refresh_media_hist(key)
            self._shot_card_hints()

        self._paint_pages()
        self._update_counts()
        if save:
            self.store.set("page", key)

    def _paint_pages(self):
        try:
            self.belt.set_index(self.page_widgets.get(self._page, 0))
        except Exception:
            pass

    def _load_logo(self, size=30):
        try:
            from PIL import Image, ImageTk
            im = Image.open(winapi.resource_path("assets", "icon.ico"))
            im = im.resize((size, size), Image.LANCZOS)
            return ImageTk.PhotoImage(im, master=self.root)
        except Exception:
            return None

    def _copy_from_unit(self, text, count=0):
        self._copy_text(text)
        if count:
            self.toast.show(_T("已复制 %d 项换算结果") % count)

    def _update_counts(self):
        n = len(self.store.sheets())
        self.lbl_clips.configure(text=_T("%d 条") % self.store.clip_count())
        self.lbl_sheets.configure(text=_T("共 %d 张") % n)
        hist = {"calc": _T("%d 张稿纸") % n,
                "unit": _T("%d 条") % len(self._unit_hist()),
                "clips": _T("%d 条") % self.store.clip_count(),
                "shot": _T("%d 张截图") % len(self._shot_files())}
        try:
            self.lbl_hist.configure(text=hist.get(self._page, ""))
        except Exception:
            pass

    # ================= 截图模块 =================
    def _shot_dir(self):
        """截图/白板/放大图统一目录：默认程序目录下的 Screenshots\\，可在设置里改。"""
        custom = (self.store.get("save_dir", "") or "").strip()
        if custom:
            try:
                os.makedirs(custom, exist_ok=True)
                return custom
            except Exception:
                pass                      # 自定义目录不可用就回退默认
        base = os.path.dirname(os.path.abspath(self.store.dir))
        d = os.path.join(base, SHOT_DIR)
        # 旧版默认目录叫「截图」，见到就改名成 Screenshots，老用户不丢历史截图
        old = os.path.join(base, "截图")
        if os.path.isdir(old) and not os.path.exists(d):
            try:
                os.rename(old, d)
            except Exception:
                pass
        try:
            os.makedirs(d, exist_ok=True)
            probe = os.path.join(d, ".w")
            with open(probe, "w") as f:
                f.write("1")
            os.remove(probe)
            return d
        except Exception:
            d = os.path.join(self.store.dir, SHOT_DIR)
            os.makedirs(d, exist_ok=True)
            return d

    def _open_shot_dir(self):
        winapi.open_folder(self._shot_dir())

    def _shot_files(self):
        d = self._shot_dir()
        out = []
        try:
            for n in os.listdir(d):
                if not n.lower().endswith(".png") or n.endswith("_t.png"):
                    continue
                p = os.path.join(d, n)
                if os.path.isfile(p):
                    out.append(p)
        except Exception:
            return []
        out.sort(key=lambda p: os.path.getmtime(p), reverse=True)
        return out

    def _hide_self(self):
        """截图前把主窗口藏起来，别把自己截进去。"""
        try:
            self.root.withdraw()
            self.root.update()
        except Exception:
            pass
        time.sleep(0.17)

    def _shot_action(self, key):
        try:
            if key == "region":
                self._shot_region()
            elif key == "full":
                self._shot_full()
            elif key == "long":
                self._shot_long()
            elif key == "pin":
                self._shot_pin_clip()
            elif key == "board":
                self._shot_board()
            elif key == "zoom":
                self._shot_zoom()
        except Exception:
            self._fail(_T("截图失败"), traceback.format_exc())

    def _fail(self, title, detail):
        """打包后没有控制台，异常必须写日志 + 弹窗，否则就是「点了没反应」。"""
        msg = str(detail or "")
        try:
            p = os.path.join(data_dir(), "error.log")
            with open(p, "a", encoding="utf-8") as f:
                f.write("\n[%s] %s\n%s\n" % (now_str(), title, msg))
        except Exception:
            pass
        short = msg.strip().splitlines()[-1] if msg.strip() else title
        try:
            messagebox.showerror(
                "Desk Toolbelt · " + title,
                _T("%s\n\n%s\n\n（详情已写入 data\\error.log）") % (title, short))
        except Exception:
            pass
        try:
            self.toast.show(title)
        except Exception:
            pass

    def _shot_region(self):
        self._hide_self()
        rect = None
        try:
            sel = shot.RegionSelector(
                self.root, exclude=[self.root.winfo_id()],
                hint=_T("拖动框选   ·   双击截窗口   ·   Esc 取消"))
            rect = sel.run()
        except Exception:
            self._fail(_T("框选失败"), traceback.format_exc())
            return
        finally:
            self._show_window()
        if not rect:
            self.toast.show(_T("已取消截图"))
            return
        try:
            img = shot.grab_region(rect)
        except Exception:
            self._fail(_T("截图失败"), traceback.format_exc())
            return
        self._open_annotator(img)

    def _shot_full(self):
        self._hide_self()
        try:
            img = shot.grab_full()
        except Exception:
            self._fail(_T("全屏截图失败"), traceback.format_exc())
            return
        finally:
            self._show_window()
        self._open_annotator(img)

    def _shot_long(self):
        self._hide_self()
        rect = None
        try:
            sel = shot.RegionSelector(
                self.root, exclude=[self.root.winfo_id()],
                hint=_T("先框选要拼接的区域，之后每滚动一屏点一次「截下一屏」"))
            rect = sel.run()
        except Exception:
            self._fail(_T("框选失败"), traceback.format_exc())
            return
        finally:
            self._show_window()
        if not rect:
            self.toast.show(_T("已取消长截图"))
            return
        shot.LongShot(self.root, rect, on_done=self._on_long_done,
                      toast=self.toast)

    def _on_long_done(self, img):
        """长截图拼接成本高，先自动落盘再打开标注，保证一定找得到。"""
        path = None
        try:
            path = shot.save_shot(img, self._shot_dir(), prefix=_T("长截图"))
        except Exception:
            self._fail(_T("长截图保存失败"), traceback.format_exc())
        if path:
            self._refresh_shots()
            self._update_counts()
            self.toast.show(_T("长截图已存到 %s") % os.path.basename(path))
        self._open_annotator(img)

    def _shot_pin_clip(self):
        """贴图：优先剪贴板图片，其次最近一张截图，都没有才提示。"""
        kind, payload = winapi.grab_clipboard()
        img = payload if kind == "image" else None
        src = _T("剪贴板")
        if img is None:
            files = self._shot_files()
            if files:
                try:
                    from PIL import Image
                    im = Image.open(files[0])
                    im.load()
                    img = im
                    src = os.path.basename(files[0])
                except Exception:
                    img = None
        if img is None:
            self._show_window()
            messagebox.showinfo(
                _T("Desk Toolbelt · 贴图"),
                _T("剪贴板和截图文件夹里都没有图片。\n\n"
                "先复制一张图片，或用 F1 / F4 截一张，再按 F3 贴图。"))
            return
        try:
            PinWindow(self.root, img, self._shot_dir(), self.toast)
        except Exception:
            self._fail(_T("贴图失败"), traceback.format_exc())
            return
        self.toast.show(_T("已贴图（来源：%s）") % src)

    def _shot_board(self):
        """白板：隐藏主窗口 → 截「鼠标所在那块屏」当底图 → 只在那块屏上板书。

        双屏时如果铺满整个虚拟桌面，另一块没画东西的屏也会被存进导出图，
        白白多出半张空白，所以这里只取一块屏。
        """
        self._hide_self()
        try:
            img, region = shot.grab_monitor()
        except Exception:
            self._fail(_T("白板底图抓取失败"), traceback.format_exc())
            return
        try:
            Board(self.root, img, self._shot_dir(),
                  on_save=self._on_shot_saved, toast=self.toast,
                  region=region)
        except Exception:
            self._fail(_T("白板打开失败"), traceback.format_exc())

    def _shot_zoom(self):
        """放大镜：召唤一把跟随鼠标的实体镜（滚轮换倍数，Ctrl+滚轮改大小）。"""
        if self._lens and self._lens.alive:
            self._lens.close()          # 再按一次就收起来，快捷键当开关用
            self._lens = None
            return
        try:
            self._lens = LensMagnifier(self.root, toast=self.toast)
        except Exception:
            self._fail(_T("放大镜打开失败"), traceback.format_exc())
            self._lens = None

    def _open_annotator(self, img):
        self._show_window()
        Annotator(self.root, img, self._shot_dir(),
                  on_save=self._on_shot_saved,
                  on_pin=lambda im: PinWindow(self.root, im, self._shot_dir(),
                                              self.toast),
                  toast=self.toast)

    def _on_shot_saved(self, path):
        if self._page == "shot":
            self._refresh_shots()
        self._update_counts()

    def _refresh_shots(self):
        self.scroll_shots.clear()
        files = self._shot_files()
        if not files:
            tk.Label(self.scroll_shots.inner,
                     text=_T("还没有截图\n截完会自动存到这里"),
                     bg=C["panel"], fg=C["faint"], font=(UI_FONT, 9),
                     justify="center").pack(pady=30)
            self._show_shot_preview(None)
            self._update_counts()
            return
        for p in files[:60]:
            self._add_shot_row(p)
        self.scroll_shots.bind_wheel_tree()
        self._show_shot_preview(files[0])
        self._update_counts()

    def _media_files(self, key):
        """按文件名前缀筛出白板 / 放大镜的产出。"""
        prefix = {"board": _T("白板_"), "zoom": _T("放大_")}.get(key, "")
        return [p for p in self._shot_files()
                if os.path.basename(p).startswith(prefix)]

    def _refresh_media_hist(self, key):
        sc = getattr(self, "scroll_" + key, None)
        if sc is None:
            return
        sc.clear()
        files = self._media_files(key)
        empty = {"board": _T("还没有白板板书\n板书后会自动存到这里"),
                 "zoom": _T("还没有放大图\n放大后会自动存到这里")}.get(key, _T("暂无"))
        if not files:
            tk.Label(sc.inner, text=empty, bg=C["panel"], fg=C["faint"],
                     font=(UI_FONT, 9), justify="center").pack(pady=30)
            return
        for p in files[:60]:
            self._add_shot_row(p, scroll=sc)
        sc.bind_wheel_tree()

    def _add_shot_row(self, path, scroll=None):
        bg = C["panel"]
        holder = (scroll or self.scroll_shots).inner
        row = tk.Frame(holder, bg=bg, cursor="hand2")
        row.pack(fill="x")
        inner = tk.Frame(row, bg=bg)
        inner.pack(fill="x", padx=(12, 8), pady=(6, 7))

        thumb = shot.make_thumb(path)
        photo = None
        try:
            photo = tk.PhotoImage(file=thumb)
            tk.Label(inner, image=photo, bg=bg, bd=0, highlightthickness=1,
                     highlightbackground=C["border"]).pack(anchor="w")
        except Exception:
            photo = None
        name = os.path.basename(path)
        try:
            t = datetime.fromtimestamp(os.path.getmtime(path)).strftime("%m/%d %H:%M")
        except Exception:
            t = ""
        tk.Label(inner, text="%s  %s" % (t, fit_text(name, 200, (UI_FONT, 8))),
                 bg=bg, fg=C["faint"], font=(UI_FONT, 8), anchor="w").pack(
            fill="x", pady=(3, 0))

        m = dict(frame=row, inner=inner, data=path, img=photo)
        for w in [row, inner] + list(inner.winfo_children()):
            w.bind("<Button-1>", lambda e, p=path: self._open_shot(p))
            w.bind("<Button-3>", lambda e, p=path: self._shot_menu(e, p))
            w.bind("<Enter>", lambda e, mm=m: self._row_hover(mm, True, bg))
            w.bind("<Leave>", lambda e, mm=m: self._row_hover(mm, False, bg))

    def _row_hover(self, m, on, normal):
        color = C["hover"] if on else normal
        for k in ("frame", "inner"):
            try:
                m[k].configure(bg=color)
            except Exception:
                pass
        for w in m["inner"].winfo_children():
            try:
                w.configure(bg=color)
            except Exception:
                pass

    def _open_shot(self, path):
        try:
            from PIL import Image
            img = Image.open(path)
            img.load()
        except Exception:
            self.toast.show(_T("图片打不开了"))
            return
        Annotator(self.root, img, self._shot_dir(),
                  on_save=self._on_shot_saved,
                  on_pin=lambda im: PinWindow(self.root, im, self._shot_dir(),
                                              self.toast),
                  toast=self.toast)

    def _shot_menu(self, event, path):
        m = MacMenu(self.root, tearoff=0, font=(UI_FONT, 9))
        m.add_command(label=_T("标注 / 编辑"), command=lambda: self._open_shot(path))
        m.add_command(label=_T("复制图片"), command=lambda: self._copy_shot(path))
        m.add_command(label=_T("贴到屏幕上"), command=lambda: self._pin_shot(path))
        m.add_separator()
        m.add_command(label=_T("在文件夹中显示"),
                      command=lambda: winapi.open_folder(os.path.dirname(path)))
        m.add_command(label=_T("删除"), command=lambda: self._delete_shot(path))
        try:
            m.tk_popup(event.x_root, event.y_root)
        finally:
            m.grab_release()

    def _copy_shot(self, path):
        try:
            from PIL import Image
            img = Image.open(path)
            img.load()
        except Exception:
            self.toast.show(_T("图片打不开了"))
            return
        self._self_copy_ts = time.time()
        ok = winapi.set_clipboard_image(img)
        self.toast.show(_T("已复制到剪贴板") if ok else _T("复制失败"))

    def _pin_shot(self, path):
        try:
            from PIL import Image
            img = Image.open(path)
            img.load()
        except Exception:
            self.toast.show(_T("图片打不开了"))
            return
        PinWindow(self.root, img, self._shot_dir(), self.toast)

    def _delete_shot(self, path):
        try:
            os.remove(path)
            t = path.rsplit(".", 1)[0] + "_t.png"
            if os.path.isfile(t):
                os.remove(t)
        except Exception:
            self.toast.show(_T("删除失败"))
            return
        self._refresh_shots()
        self.toast.show(_T("已删除"))

    def _show_shot_preview(self, path):
        for w in self.shot_preview.winfo_children():
            w.destroy()
        self._shot_preview_path = path
        if not path:
            tk.Label(self.shot_preview,
                     text=_T("框选、全屏、长截图都在上面\n截完可以直接标注、复制、贴图"),
                     bg=C["bg"], fg=C["faint"], font=(UI_FONT, 10),
                     justify="center").pack(expand=True)
            return
        head = tk.Frame(self.shot_preview, bg=C["bg"])
        head.pack(side="top", fill="x", pady=(0, 6))
        tk.Label(head, text=_T("最近一张"), bg=C["bg"], fg=C["subtle"],
                 font=(UI_FONT, 9)).pack(side="left")
        tk.Label(head, text=os.path.basename(path), bg=C["bg"], fg=C["faint"],
                 font=(UI_FONT, 8)).pack(side="left", padx=(8, 0))
        PillButton(head, _T("标注"), lambda: self._open_shot(path), bg=C["bg"],
                   width=56, height=26, radius=13, font_size=9).pack(side="right")
        PillButton(head, _T("复制"), lambda: self._copy_shot(path), bg=C["bg"],
                   width=56, height=26, radius=13, font_size=9).pack(
            side="right", padx=(0, 6))
        PillButton(head, _T("贴图"), lambda: self._pin_shot(path), bg=C["bg"],
                   width=56, height=26, radius=13, font_size=9).pack(
            side="right", padx=(0, 6))

        holder = tk.Frame(self.shot_preview, bg=C["bg"])
        holder.pack(side="top", fill="both", expand=True)
        self._preview_box = holder
        self._preview_size = (0, 0)
        # 等布局定下来再按真实尺寸缩放，否则第一次会按兜底尺寸画得很小
        holder.bind("<Configure>", lambda e: self._paint_preview(path))
        holder.after(60, lambda: self._paint_preview(path))

    def _paint_preview(self, path):
        holder = getattr(self, "_preview_box", None)
        if holder is None or not holder.winfo_exists():
            return
        w, h = holder.winfo_width(), holder.winfo_height()
        if w < 80 or h < 80:
            return
        if (w, h) == getattr(self, "_preview_size", None):
            return
        self._preview_size = (w, h)
        for c in holder.winfo_children():
            c.destroy()
        try:
            from PIL import Image
            img = Image.open(path)
            img.load()
            img.thumbnail((w - 8, h - 8), Image.LANCZOS)
            self._shot_photo = shot.pil_to_photo(img)
            lbl = tk.Label(holder, image=self._shot_photo, bg=C["bg"], bd=0,
                           highlightthickness=1,
                           highlightbackground=C["border"], cursor="hand2")
            lbl.place(relx=0.5, rely=0.5, anchor="center")
            lbl.bind("<Button-1>", lambda e: self._open_shot(path))
        except Exception:
            pass

    # ================= 换算历史 =================
    def _unit_hist(self):
        try:
            v = self.store.get("unit_hist", "[]")
            data = json.loads(v or "[]")
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def _record_unit(self, cat, idx, text, lines):
        text = (text or "").strip()
        if not text:
            return
        hist = self._unit_hist()
        entry = {"cat": cat.key, "name": cat.name, "idx": idx,
                 "unit": cat.units[idx].title, "value": text,
                 "lines": lines[:5], "ts": now_str()}
        hist = [h for h in hist
                if not (h.get("cat") == entry["cat"]
                        and h.get("idx") == entry["idx"]
                        and h.get("value") == entry["value"])]
        hist.insert(0, entry)
        self.store.set("unit_hist", json.dumps(hist[:30], ensure_ascii=False))
        if self._page == "unit":
            self._refresh_unit_hist()
            self._update_counts()

    def _refresh_unit_hist(self):
        self.scroll_unit.clear()
        hist = self._unit_hist()
        if not hist:
            tk.Label(self.scroll_unit.inner,
                     text=_T("还没有换算记录\n在左边任意一栏输入就会记下来"),
                     bg=C["panel"], fg=C["faint"], font=(UI_FONT, 9),
                     justify="center").pack(pady=30)
            return
        for h in hist:
            row = tk.Frame(self.scroll_unit.inner, bg=C["panel"], cursor="hand2")
            row.pack(fill="x")
            inner = tk.Frame(row, bg=C["panel"])
            inner.pack(fill="x", padx=(12, 8), pady=(5, 6))
            top = tk.Frame(inner, bg=C["panel"])
            top.pack(fill="x")
            tk.Label(top, text=h.get("name", ""), bg=C["panel"], fg=C["accent"],
                     font=(UI_FONT, 8)).pack(side="left")
            tk.Label(top, text=" %s %s" % (h.get("value", ""), h.get("unit", "")),
                     bg=C["panel"], fg=C["text"],
                     font=(UI_FONT, 9, "bold")).pack(side="left")
            sub = "　".join(l.replace("\t", " ") for l in (h.get("lines") or [])[:2])
            tk.Label(inner, text=fit_text(sub, 240, (UI_FONT, 8)), bg=C["panel"],
                     fg=C["faint"], font=(UI_FONT, 8), anchor="w",
                     justify="left").pack(fill="x")
            m = dict(frame=row, inner=inner, data=h)
            for w in [row, inner, top] + list(inner.winfo_children()) + \
                    list(top.winfo_children()):
                w.bind("<Button-1>", lambda e, hh=h: self._restore_unit(hh))
                w.bind("<Enter>", lambda e, mm=m: self._row_hover(mm, True, C["panel"]))
                w.bind("<Leave>", lambda e, mm=m: self._row_hover(mm, False, C["panel"]))
        self.scroll_unit.bind_wheel_tree()

    def _restore_unit(self, h):
        import units as U
        cat = U.by_key(h.get("cat"))
        if cat is None:
            return
        self._switch_page("unit")
        self.unit_panel.select(cat, restore=False)
        self.unit_panel.set_value(h.get("idx", 0), h.get("value", ""))

    def _clear_unit_hist(self):
        self.store.set("unit_hist", "[]")
        self._refresh_unit_hist()
        self._update_counts()

    # ================= 快捷键 =================
    def _hk_defaults(self):
        # 截图三连用单键 F1/F2/F3，符合截图工具的肌肉记忆；全屏给 F4
        return {"show": [winapi.MOD_CONTROL | winapi.MOD_ALT, 0x43],
                "clip": [winapi.MOD_CONTROL | winapi.MOD_ALT, 0x56],
                "newsheet": [winapi.MOD_CONTROL | winapi.MOD_ALT, 0x4E],
                "region": [0, 0x70],      # F1 矩形截图
                "long": [0, 0x71],        # F2 长截图
                "pin": [0, 0x72],         # F3 贴图
                "full": [0, 0x73],        # F4 全屏截图
                "board": [winapi.MOD_CONTROL | winapi.MOD_ALT, 0x42],   # B
                "zoom": [winapi.MOD_CONTROL | winapi.MOD_ALT, 0x4D]}    # M

    def _hk_map(self):
        try:
            data = json.loads(self.store.get("hotkeys", "") or "{}")
        except Exception:
            data = {}
        out = self._hk_defaults()
        if isinstance(data, dict):
            for k, v in data.items():
                if k in out and isinstance(v, list) and len(v) == 2:
                    out[k] = [int(v[0]), int(v[1])]
        return out

    def _hk_text(self, key):
        hk = self._hk_map().get(key)
        if not hk:
            return ""
        return winapi.hotkey_text(hk[0], hk[1])

    def _restart_hotkeys(self):
        try:
            if self._hotkeys:
                self._hotkeys.stop()
        except Exception:
            pass
        self._hotkeys = None
        self._start_hotkeys()

    def _show_hotkey_settings(self):
        win = tk.Toplevel(self.root)
        win.title(_T("快捷键设置"))
        win.configure(bg=C["bg"])
        win.resizable(False, False)
        win.transient(self.root)
        try:
            win.iconbitmap(winapi.resource_path("assets", "icon.ico"))
        except Exception:
            pass
        no_taskbar(win)          # 对话框不占任务栏

        body = tk.Frame(win, bg=C["bg"])
        body.pack(padx=20, pady=16)
        tk.Label(body, text=_T("点「修改」后按下新组合键（需含 Ctrl 或 Alt；F1–F12 可单独使用）"),
                 bg=C["bg"], fg=C["subtle"], font=(UI_FONT, 9),
                 anchor="w").pack(fill="x", pady=(0, 4))
        tk.Label(body, text=_T("右侧「状态」显示这个键当前是否真的生效；✗ 表示被别的软件占用了"),
                 bg=C["bg"], fg=C["faint"], font=(UI_FONT, 8),
                 anchor="w").pack(fill="x", pady=(0, 10))

        rows = {}
        state = {"key": None}
        name_of = {a[0]: a[2] for a in HK_ACTIONS}

        def refresh():
            failed = getattr(self, "_hk_failed", set())
            for k, (val, _b, stat) in rows.items():
                val.configure(text=self._hk_text(k), fg=C["accent_dark"])
                if self.store.get_int("hotkey", 1) != 1:
                    stat.configure(text=_T("已关闭"), fg=C["faint"])
                elif k in failed:
                    stat.configure(text=_T("✗ 被占用"), fg=C["error"])
                else:
                    stat.configure(text=_T("✓ 生效"), fg=C["ok"])

        def start(key):
            state["key"] = key
            for k, (_v, b, _s) in rows.items():
                b.set_text(_T("修改"))
            rows[key][1].set_text(_T("按下…"))
            win.focus_force()

        # 按模块分组
        for mod in HK_MODULE_ORDER:
            keys = [a for a in HK_ACTIONS if a[1] == mod]
            if not keys:
                continue
            head = tk.Frame(body, bg=C["bg"])
            head.pack(fill="x", pady=(8, 2))
            tk.Label(head, text=_T(mod), bg=C["bg"], fg=C["accent_dark"],
                     font=(UI_FONT, 9, "bold"), anchor="w").pack(side="left")
            tk.Frame(body, bg=C["border"], height=1).pack(fill="x", pady=(0, 3))

            for key, _m, label in keys:
                row = tk.Frame(body, bg=C["bg"])
                row.pack(fill="x", pady=2)
                tk.Label(row, text=_T(label), bg=C["bg"], fg=C["text"],
                         font=(UI_FONT, 9), width=16, anchor="w").pack(side="left")
                val = tk.Label(row, text="", bg=C["bg"], fg=C["accent_dark"],
                               font=(UI_FONT, 9, "bold"), width=14, anchor="w")
                val.pack(side="left")
                b = PillButton(row, _T("修改"), lambda k=key: start(k), bg=C["bg"],
                               width=56, height=26, radius=13, font_size=9)
                b.pack(side="right")
                stat = tk.Label(row, text="", bg=C["bg"], fg=C["ok"],
                                font=(UI_FONT, 8), width=8, anchor="w")
                stat.pack(side="right", padx=(0, 8))
                rows[key] = (val, b, stat)
        refresh()

        def on_key(e):
            key = state["key"]
            if not key:
                return
            if e.keysym in ("Control_L", "Control_R", "Alt_L", "Alt_R",
                            "Shift_L", "Shift_R", "Super_L", "Super_R"):
                return "break"
            vk = winapi.vk_from_keysym(e.keysym)
            if not vk:
                return "break"
            mods = 0
            if e.state & 0x4:
                mods |= winapi.MOD_CONTROL
            if e.state & 0x1:
                mods |= winapi.MOD_SHIFT
            if e.state & (0x8 | 0x20000):
                mods |= winapi.MOD_ALT
            if not (mods & (winapi.MOD_CONTROL | winapi.MOD_ALT)):
                if not (0x70 <= vk <= 0x87):      # F1–F24 允许单独使用
                    rows[key][0].configure(text=_T("要含 Ctrl/Alt"), fg=C["error"])
                    return "break"
            hk = self._hk_map()
            cur = hk.get(key)
            if cur and cur[0] == mods and cur[1] == vk:
                state["key"] = None          # 没变，直接收工
                rows[key][1].set_text(_T("修改"))
                refresh()
                return "break"
            for k, (m, v) in hk.items():
                if k != key and m == mods and v == vk:
                    # 内部冲突：同一组合键被两处使用
                    try:
                        messagebox.showwarning(
                            _T("Desk Toolbelt · 快捷键冲突"),
                            _T("这个组合键（%s）已经分配给「%s」了。\n\n"
                            "同一组合键不能同时用于两个功能，请换一个。")
                            % (winapi.hotkey_text(mods, vk),
                               _T(name_of.get(k, k))), parent=win)
                    except Exception:
                        pass
                    rows[key][0].configure(
                        text=_T("与「%s」冲突") % _T(name_of.get(k, k)), fg=C["error"])
                    state["key"] = None
                    rows[key][1].set_text(_T("修改"))
                    return "break"
            # 外部冲突：这个组合键可能被系统或其他软件占用，先试注册
            ok = winapi.probe_hotkey(mods, vk)
            if not ok:
                try:
                    ans = messagebox.askyesno(
                        _T("Desk Toolbelt · 快捷键被占用"),
                        _T("%s 已经被其他程序或系统占用了，\n"
                        "就算设上也可能按不出来。\n\n"
                        "仍然要设置吗？") % winapi.hotkey_text(mods, vk),
                        parent=win)
                except Exception:
                    ans = False
                if not ans:
                    rows[key][0].configure(text=_T("换一个吧"), fg=C["error"])
                    state["key"] = None
                    rows[key][1].set_text(_T("修改"))
                    return "break"
            hk[key] = [mods, vk]
            self.store.set("hotkeys", json.dumps(hk))
            state["key"] = None
            for _k, (_v, b, _s) in rows.items():
                b.set_text(_T("修改"))
            refresh()
            self._restart_hotkeys()
            self._shot_card_hints()
            self.toast.show(_T("快捷键已更新"))
            return "break"

        win.bind("<KeyPress>", on_key)

        foot = tk.Frame(body, bg=C["bg"])
        foot.pack(fill="x", pady=(14, 0))
        PillButton(foot, _T("恢复默认"), self._reset_hotkeys, bg=C["bg"],
                   width=86, height=28, radius=14, font_size=9).pack(side="left")
        PillButton(foot, _T("重新检测"), lambda: (self._restart_hotkeys(),
                                          win.after(700, refresh)),
                   bg=C["bg"], width=86, height=28, radius=14,
                   font_size=9).pack(side="left", padx=(8, 0))
        PillButton(foot, _T("关闭"), win.destroy, bg=C["bg"], width=70, height=28,
                   radius=14, font_size=9).pack(side="right")
        self._hk_dialog = win

    def _reset_hotkeys(self):
        self.store.set("hotkeys", "{}")
        self._restart_hotkeys()
        self._shot_card_hints()
        try:
            self._hk_dialog.destroy()
        except Exception:
            pass
        self._show_hotkey_settings()
        self.toast.show(_T("已恢复默认快捷键"))

    # ================= 菜单 / 设置 =================
    def _show_menu(self):
        """设置菜单：按「外观 / 保存位置 / 系统 / 快捷键 / 帮助」分组。

        整棵菜单只构建一次（10 个 MacMenu + 10 个窗口 + 3 套字体），之后每次
        打开只刷新勾选状态——原来每次点击都重建一遍，越点越卡。
        """
        # 窗口还没真正显示出来时，按钮坐标是旧值/0——菜单会飘到屏幕左上角，
        # 看起来就像「自己挂着一份菜单」。等它可见了再定位。
        if not self.root.winfo_viewable():
            self._show_window()
            if not self.root.winfo_viewable():
                self.root.after(120, self._show_menu)
                return
        m = self._menu_root
        if m is None:
            m = self._build_menu_tree()
        self.root.update_idletasks()
        # 以「菜单按钮所在的那块屏」为准来定位和夹边，多屏时不会跑到另一块屏
        bx = self.btn_menu.winfo_rootx()
        by = self.btn_menu.winfo_rooty()
        m.popup(bx - 150, by + 32, anchor=(bx, by))

    def _prewarm_menu(self):
        """启动后悄悄把设置菜单的窗口和底图建好，第一次点开就不卡一下。"""
        try:
            m = self._menu_root or self._build_menu_tree()
            m.prewarm()
        except Exception:
            pass

    def _refresh_menu(self):
        """菜单弹出前同步一次状态（勾选 / 当前保存目录）。"""
        try:
            self._mv_top.set(bool(self._topmost))
            self._mv_tray.set(bool(self.store.get_int("close_to_tray", 1)))
            self._mv_mon.set(bool(self._monitor))
            self._mv_boot.set(bool(winapi.autostart_enabled()))
            self._mv_keep.set(self.store.get_int("max_clips", 3000))
            self._mv_days.set(self.store.get_int("keep_days", 0))
            self._mv_paste.set(bool(self.store.get_int("click_paste", 1)))
            self._mv_theme.set(W.current_theme())
            self._mv_lang.set(i18n.preference())
            self._menu_save.set_entry(
                0, label=_T("当前：%s") % fit_text(self._shot_dir(), 240,
                                              (UI_FONT, 9)))
        except Exception:
            pass

    def _build_menu_tree(self):
        m = MacMenu(self.root, font=(UI_FONT, 10))
        m.postcommand = self._refresh_menu
        self._menu_ref = m                     # 弹出后要留引用
        self._menu_root = m

        v_top = self._mv_top = tk.BooleanVar(value=bool(self._topmost))
        v_tray = self._mv_tray = tk.BooleanVar(
            value=bool(self.store.get_int("close_to_tray", 1)))
        v_mon = self._mv_mon = tk.BooleanVar(value=bool(self._monitor))
        v_boot = self._mv_boot = tk.BooleanVar(value=winapi.autostart_enabled())
        v_keep = self._mv_keep = tk.IntVar(
            value=self.store.get_int("max_clips", 3000))
        v_days = self._mv_days = tk.IntVar(
            value=self.store.get_int("keep_days", 0))
        v_paste = self._mv_paste = tk.BooleanVar(
            value=bool(self.store.get_int("click_paste", 1)))
        v_theme = self._mv_theme = tk.StringVar(value=W.current_theme())

        # ---- 常用 ----
        m.add_command(label=_T("新建稿纸"), command=self._new_sheet,
                      accelerator="Ctrl+N")
        m.add_command(label=_T("复制当前结果"), command=self._copy_results,
                      accelerator="Ctrl+Shift+C")
        m.add_separator()

        # ---- 外观 ----
        look = MacMenu(self.root, font=(UI_FONT, 10))
        # 界面风格：整套配色 + 皮带款式一起换
        skin = MacMenu(self.root, font=(UI_FONT, 10))
        for k, t in W.THEMES.items():
            skin.add_radiobutton(label=_T(t["name"]), value=k, variable=v_theme,
                                 command=lambda: self._set_theme(v_theme.get()))
        look.add_cascade(label=_T("界面风格"), menu=skin)
        look.add_separator()
        look.add_checkbutton(label=_T("窗口置顶"), variable=v_top,
                             command=self._toggle_topmost)
        look.add_checkbutton(label=_T("关闭时最小化到托盘"), variable=v_tray,
                             command=self._toggle_tray_mode)
        m.add_cascade(label=_T("外观"), menu=look)

        # ---- 语言（跟随系统 + 各语言，按本地名称首字母排序） ----
        lang = MacMenu(self.root, font=(UI_FONT, 10))
        v_lang = self._mv_lang = tk.StringVar(value=i18n.preference())
        sys_name = i18n.NAMES.get(i18n.detect_system_lang(), "English")
        lang.add_radiobutton(label=_T("跟随系统（%s）") % sys_name,
                             value=i18n.AUTO, variable=v_lang,
                             command=lambda: self._set_language(v_lang.get()))
        lang.add_separator()
        for code, native in i18n.available():
            lang.add_radiobutton(label=native, value=code, variable=v_lang,
                                 command=lambda c=code: self._set_language(c))
        m.add_cascade(label=_T("语言"), menu=lang)

        # ---- 保存位置 ----
        save = MacMenu(self.root, font=(UI_FONT, 10))
        cur = self._shot_dir()
        save.add_command(label=_T("当前：%s") % fit_text(cur, 240, (UI_FONT, 9)),
                         state="disabled")
        save.add_separator()
        save.add_command(label=_T("选择保存文件夹…"), command=self._choose_save_dir)
        save.add_command(label=_T("打开截图文件夹"), command=self._open_shot_dir)
        save.add_command(label=_T("恢复默认位置"), command=self._reset_save_dir)
        m.add_cascade(label=_T("保存位置"), menu=save)

        # ---- 系统 ----
        sysm = MacMenu(self.root, font=(UI_FONT, 10))
        sysm.add_checkbutton(label=_T("开机自动启动"), variable=v_boot,
                             command=self._toggle_autostart)
        sysm.add_checkbutton(label=_T("记录剪贴板"), variable=v_mon,
                             command=self._toggle_monitor_from_menu)
        sysm.add_checkbutton(label=_T("点击条目直接粘贴"), variable=v_paste,
                             command=self._toggle_click_paste)
        keep = MacMenu(self.root, font=(UI_FONT, 10))
        for n in (500, 1000, 3000, 5000, 20000):
            keep.add_radiobutton(label=_T("%d 条") % n, value=n, variable=v_keep,
                                 command=lambda v=n: self._set_max_clips(v))
        sysm.add_cascade(label=_T("最多保留"), menu=keep)
        days = MacMenu(self.root, font=(UI_FONT, 10))
        for n, text in ((0, _T("不自动清理")), (7, _T("7 天前的")), (30, _T("30 天前的")),
                        (90, _T("90 天前的"))):
            days.add_radiobutton(label=text, value=n, variable=v_days,
                                 command=lambda v=n: self._set_keep_days(v))
        sysm.add_cascade(label=_T("自动清理"), menu=days)
        sysm.add_separator()
        sysm.add_command(label=_T("打开数据文件夹"),
                         command=lambda: winapi.open_folder(data_dir()))
        sysm.add_command(label=_T("打开剪贴板文件夹"),
                         command=self._open_clip_folder)
        sysm.add_command(label=_T("清空剪贴板历史…"), command=self._clear_clips)
        m.add_cascade(label=_T("系统"), menu=sysm)

        # ---- 快捷键 ----
        hk = MacMenu(self.root, font=(UI_FONT, 10))
        hk.add_command(label=_T("快捷键设置…"), command=self._show_hotkey_settings)
        hk.add_command(label=_T("恢复默认快捷键"), command=self._reset_hotkeys)
        m.add_cascade(label=_T("快捷键"), menu=hk)

        m.add_separator()
        m.add_command(label=_T("使用说明"), command=self._show_manual)
        m.add_command(label=_T("关于 Desk Toolbelt"), command=self._about)
        m.add_separator()
        m.add_command(label=_T("退出 Desk Toolbelt"), command=self.quit,
                      accelerator="Ctrl+Q")

        self._menu_save = save
        return m

    # ---------- 设置项动作 ----------
    def _toggle_tray_mode(self):
        on = 0 if self.store.get_int("close_to_tray", 1) else 1
        self.store.set("close_to_tray", on)
        if on and not self._tray:
            self._setup_tray()            # 刚打开：立刻把托盘图标挂上
            self._tray_sync()
        elif not on and self._tray:
            try:
                self._tray.stop()         # 关掉了就别在托盘里留着
            except Exception:
                pass
            self._tray = None
            self._tray_hinted = False
        self.toast.show(_T("关闭窗口时最小化到托盘") if on else _T("关闭窗口直接退出"))

    def _toggle_autostart(self):
        if winapi.autostart_enabled():
            ok, msg = winapi.autostart_off()
        else:
            ok, msg = winapi.autostart_on()
        self.toast.show(msg if ok else msg)

    def _set_keep_days(self, n):
        self.store.set("keep_days", n)
        if n:
            n2 = self.store.clean_old(n)
            self.toast.show(_T("已清理 %d 条 %d 天前的记录") % (n2, n))
            self._refresh_clips()
        else:
            self.toast.show(_T("不再自动清理"))

    def _auto_clean(self):
        """按「自动清理」设置清一次旧记录。返回清理条数。"""
        days = self.store.get_int("keep_days", 0)
        if days <= 0:
            return 0
        try:
            return self.store.clean_old(days)
        except Exception:
            return 0

    def _start_daily(self):
        """每小时检查一次：自动清理 + 归档 + 刷新统计（开销可忽略）。"""
        try:
            self._daily_job = self.root.after(3600 * 1000, self._daily_tick)
        except Exception:
            self._daily_job = None

    def _daily_tick(self):
        try:
            n = self._auto_clean()
            a = self._archive_old_clips()
            if n or a:
                self._refresh_clips()
                if a:
                    self.toast.show(_T("已归档 %d 条超过 30 天的记录") % a)
        except Exception:
            pass
        self._start_daily()

    def _choose_save_dir(self):
        d = filedialog.askdirectory(parent=self.root, title=_T("选择图片保存文件夹"),
                                    initialdir=self._shot_dir())
        if not d:
            return
        d = os.path.abspath(d)
        try:
            os.makedirs(d, exist_ok=True)
        except Exception as e:
            messagebox.showerror(_T("无法使用该文件夹"), str(e), parent=self.root)
            return
        self.store.set("save_dir", d)
        self._shot_card_hints()
        self.toast.show(_T("图片将保存到 %s") % fit_text(d, 200, (UI_FONT, 9)))

    def _reset_save_dir(self):
        self.store.set("save_dir", "")
        self._shot_card_hints()
        self.toast.show(_T("已恢复默认保存位置"))

    def _show_manual(self):
        for path in (os.path.join(app_dir(), "使用说明.txt"),
                     winapi.resource_path("使用说明.txt")):
            try:
                if os.path.isfile(path):
                    os.startfile(path)
                    return
            except Exception:
                continue
        self.toast.show(_T("使用说明在程序目录的 使用说明.txt"))

    def _set_max_clips(self, n):
        self.store.set("max_clips", n)
        self.store._trim()
        self._refresh_clips()
        self.toast.show(_T("最多保留 %d 条") % n)

    def _toggle_monitor_from_menu(self):
        self.sw_monitor._toggle()

    def _toggle_topmost(self):
        self._topmost = not self._topmost
        winapi.set_topmost(self.root.winfo_id(), self._topmost)
        self.store.set("topmost", 1 if self._topmost else 0)
        self.btn_pin.set_color(C["accent"] if self._topmost else C["subtle"])
        self.toast.show(_T("窗口已置顶") if self._topmost else _T("取消置顶"))

    def _about(self):
        about.show_about(
            self.root, VERSION, CHANGELOG, ABOUT_MODULES,
            data_path=data_dir(), developer=DEVELOPER, app_name=APP_TITLE)

    # ================= 托盘 / 热键 / 退出 =================
    def _setup_tray(self):
        if self.store.get_int("close_to_tray", 1) != 1:
            return
        icon = winapi.resource_path("assets", "icon.ico")
        self._tray = winapi.Tray(icon, APP_TITLE, self._tray_post,
                                 self._tray_labels())
        if not self._tray.ok:
            self._tray = None

    def _tray_labels(self):
        user = (os.environ.get("USERNAME") or "").strip() or _T("本机用户")
        return {
            "user": _T("用户：%s") % user,
            "monitor": (_T("暂停剪贴板监控") if getattr(self, "_monitor", True)
                        else _T("恢复剪贴板监控")),
        }

    def _tray_sync(self):
        """状态变了就刷一下托盘菜单文案（比如「暂停/恢复监控」）。"""
        if not self._tray:
            return
        try:
            for k, v in self._tray_labels().items():
                self._tray.set_label(k, v)
            self._tray.refresh()
        except Exception:
            pass

    def _tray_post(self, action):
        """托盘线程调这里：只入队。碰 Tk 会跨线程死锁，一个字都不能碰。"""
        try:
            self._tray_q.put_nowait(str(action))
        except Exception:
            pass

    def _poll_tray(self):
        while True:
            try:
                act = self._tray_q.get_nowait()
            except queue.Empty:
                break
            except Exception:
                break
            try:
                self._tray_action(act)
            except Exception:
                self._fail(_T("托盘菜单动作失败"), traceback.format_exc())
        try:
            self.root.after(100, self._poll_tray)
        except Exception:
            pass

    def _tray_action(self, act):
        if act == "show":
            self._show_window()
        elif act == "settings":
            self._show_window()
            self.root.after(140, self._show_menu)   # 等窗口真正映射后再定位
        elif act == "monitor":
            self.sw_monitor._toggle()
        elif act == "folder":
            winapi.open_folder(self._shot_dir())
        elif act == "about":
            self._show_window()
            self.root.after(140, self._about)
        elif act == "quit":
            self.quit()

    def _start_show_watch(self):
        """后台等「第二个实例要求显示窗口」的命名事件，收到就入队。"""
        self._show_ev = winapi.create_show_event()
        if not self._show_ev:
            return
        t = threading.Thread(target=winapi.watch_show_event,
                             args=(self._show_ev,
                                   lambda: self._tray_post("show"),
                                   lambda: self._quitting),
                             daemon=True)
        t.start()

    def _start_hotkeys(self):
        self._hk_remapped = {}
        # 先把自己上一次注册的键放掉，否则探测时会把自己当成「被别人占用」
        try:
            if self._hotkeys:
                self._hotkeys.stop()
        except Exception:
            pass
        self._hotkeys = None
        if self.store.get_int("hotkey", 1) != 1:
            self._hk_failed = set()
            return
        hk = self._hk_map()
        ids = self.HK_IDS
        bindings = []
        used = set()
        for k, hid in ids.items():
            if k not in hk:
                continue
            mods, vk = hk[k]
            # 先探一下：被别的软件占了就自动换个能用的，别留一个按不出来的死键
            if (mods, vk) in used or not winapi.probe_hotkey(mods, vk):
                alt = winapi.suggest_hotkey(mods, vk, skip=used)
                if alt:
                    self._hk_remapped[k] = alt
                    mods, vk = alt
            used.add((mods, vk))
            bindings.append((hid, mods, vk))
        self._hotkeys = winapi.HotkeyManager()
        self._hotkeys.start(bindings, self._on_hotkey)
        # 等线程注册完再看结果：注册失败必须让用户看见，否则就是「按了没反应」
        self.root.after(600, self._check_hotkey_result)

    HK_IDS = {"show": 1, "clip": 2, "newsheet": 3, "region": 4, "full": 5,
              "long": 6, "pin": 7, "board": 8, "zoom": 9}

    def _check_hotkey_result(self):
        mgr = self._hotkeys
        if mgr is None:
            return
        got = set(getattr(mgr, "registered", []) or [])
        name_of = {a[0]: a[2] for a in HK_ACTIONS}
        failed_keys = [k for k, i in self.HK_IDS.items() if i not in got]
        self._hk_failed = set(failed_keys)

        # 自动避让过的键写回配置，下次启动直接用它，不再重复探测
        remapped = getattr(self, "_hk_remapped", {})
        if remapped and not self._hk_warned:
            old = self._hk_map()          # 改之前的配置，用来拼「旧 → 新」
            lines = "\n".join(
                "　%s　%s → %s" % (_T(name_of.get(k, k)),
                                   winapi.hotkey_text(*old[k]),
                                   winapi.hotkey_text(*v))
                for k, v in remapped.items())
            try:
                for k, v in remapped.items():
                    old[k] = [int(v[0]), int(v[1])]
                self.store.set("hotkeys", json.dumps(old))
            except Exception:
                pass
            self._hk_warned = True
            try:
                self.toast.show(_T("快捷键已自动避开占用"))
            except Exception:
                pass
            try:
                self._shot_card_hints()      # 截图页卡片上显示的键位要跟着变
            except Exception:
                pass
            try:
                messagebox.showinfo(
                    _T("Desk Toolbelt · 快捷键"),
                    _T("下面这些快捷键被其他软件占用了，已经自动换成可用的组合：\n\n"
                    "%s\n\n"
                    "如果还是想用原来的键，可以先去关掉占用它的软件，"
                    "再到「快捷键设置…」里改回来。") % lines)
            except Exception:
                pass

        if not failed_keys:
            return
        txt = "、".join(_T(name_of.get(k, k)) for k in failed_keys)
        try:
            self.toast.show(_T("快捷键被占用：%s") % txt)
        except Exception:
            pass
        if not self._hk_warned:
            self._hk_warned = True
            try:
                messagebox.showwarning(
                    _T("Desk Toolbelt · 快捷键"),
                    _T("下面这些快捷键没能注册成功，多半被其他软件占用了：\n\n"
                    "　%s\n\n"
                    "现在按下去不会有反应。可以在「快捷键设置…」里换一个组合键，"
                    "设置窗口里会标出哪些键可用。") % txt)
            except Exception:
                pass

    def _on_hotkey(self, hid):
        # 这是热键线程，绝对不能直接碰 tkinter，丢进队列由主线程取
        try:
            self._hk_queue.put_nowait(int(hid))
        except Exception:
            pass

    def _poll_hotkeys(self):
        while True:
            try:
                hid = self._hk_queue.get_nowait()
            except queue.Empty:
                break
            except Exception:
                break
            try:
                self._hotkey_action(hid)
            except Exception:
                self._fail(_T("快捷键动作失败"), traceback.format_exc())
        try:
            self.root.after(80, self._poll_hotkeys)
        except Exception:
            pass

    def _hotkey_action(self, hid):
        if hid == 1:
            if self.root.state() == "withdrawn" or not self.root.winfo_viewable():
                self._show_window()
            else:
                self.root.withdraw()
        elif hid == 2:
            self._show_window()
            self._switch_page("clips")
            self.ent_search.focus_set()
        elif hid == 3:
            self._show_window()
            self._new_sheet()
        elif hid == 4:
            self._shot_region()
        elif hid == 5:
            self._shot_full()
        elif hid == 6:
            self._shot_long()
        elif hid == 7:
            self._shot_pin_clip()
        elif hid == 8:
            self._shot_board()
        elif hid == 9:
            self._shot_zoom()

    def _show_window(self):
        try:
            if self.root.state() in ("withdrawn", "iconic"):
                self.root.deiconify()
            self.root.lift()
            # 用真正的顶层 HWND：菜单窗口也继承了应用标题，
            # 按标题找会抓到 topmost 的菜单窗口，一 ShowWindow 就把菜单唤回桌面。
            hwnd = winapi.root_hwnd(self.root)
            if not hwnd:
                hwnd = winapi.find_app_window(APP_TITLE)
            winapi.bring_to_front(hwnd)
            self.root.focus_force()
        except Exception:
            pass

    def _on_unmap(self, e=None):
        """主窗口被最小化 / 隐藏：立刻关掉所有还开着的自绘菜单。"""
        try:
            if e is not None and e.widget is not self.root:
                return
            if self.root.state() in ("iconic", "withdrawn") \
                    or not self.root.winfo_viewable():
                MacMenu.close_all()
        except Exception:
            pass

    def _on_escape(self, _=None):
        """菜单开着时 Esc 先关菜单（菜单不抢焦点，按键还得由主窗口接）。"""
        if MacMenu.any_open():
            MacMenu.close_all()
            return "break"

    def _on_close(self):
        if self._tray and self.store.get_int("close_to_tray", 1) == 1:
            self._save_now()
            MacMenu.close_all()
            self.root.withdraw()
            if not self._tray_hinted:
                self._tray_hinted = True
                self._tray.notify(_T("已最小化到托盘，剪贴板继续记录中。\n"
                                  "双击托盘图标可唤回窗口。"))
            return
        self.quit()

    def quit(self, hard=True):
        if self._quitting:
            return
        self._quitting = True
        try:
            self._save_now()
        except Exception:
            pass
        self._save_geometry()
        self._clip_stop = True
        try:
            if self._lens:
                self._lens.close()
        except Exception:
            pass
        try:
            if self._hotkeys:
                self._hotkeys.stop()
        except Exception:
            pass
        try:
            if self._tray:
                self._tray.stop()
        except Exception:
            pass
        try:
            self.store.close()
        except Exception:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass
        # 兜底：pystray / 剪贴板 / 热键都有各自的线程，只要有一个没退干净，
        # 进程就会变成「窗口没了但还占着单实例锁」的僵尸，下次双击毫无反应。
        # 该保存的都保存完了，这里直接结束进程最干净。
        if hard:
            try:
                sys.stdout.flush()
            except Exception:
                pass
            os._exit(0)

    def _copy_text(self, text):
        self._self_copy_ts = time.time()
        self._last_self_copy = text
        if winapi.set_clipboard_text(text):
            self.toast.show(_T("已复制到剪贴板"))
        else:
            self.toast.show(_T("复制失败"))


_MUTEX = None


def single_instance():
    """同一台机器只允许开一个，避免两份程序抢写同一个数据库。"""
    global _MUTEX
    try:
        k32 = ctypes.windll.kernel32
        k32.CreateMutexW.restype = ctypes.c_void_p
        _MUTEX = k32.CreateMutexW(None, False, "Local\\DeskToolbelt_Portable_v3")
        return k32.GetLastError() != 183        # ERROR_ALREADY_EXISTS
    except Exception:
        return True


def _ask(msg):
    """单实例分支里还没建主窗口，临时开一个隐藏 root 来承载对话框。"""
    r = None
    try:
        r = tk.Tk()
        r.withdraw()
        return bool(messagebox.askyesno(APP_TITLE, msg, parent=r))
    except Exception:
        return False
    finally:
        try:
            if r:
                r.destroy()
        except Exception:
            pass


def _relaunch():
    try:
        if getattr(sys, "frozen", False):
            os.startfile(sys.executable)
        else:
            subprocess.Popen([sys.executable] + list(sys.argv))
    except Exception:
        pass


def second_instance():
    """已经有一个在跑了。

    以前这里只调 activate_existing 就 return，失败也一声不响——那个实例要是
    已经卡死，用户看到的就是「双击桌面图标完全没反应」。现在分三种情况：
    正常 -> 叫出来；卡死 -> 问要不要强杀重开；连窗口都没有 -> 告诉用户怎么办。
    """
    h = winapi.find_app_window(APP_TITLE)
    winapi.signal_show()                      # 正常实例收到事件会自己弹出来
    if h and not winapi.is_hung(h):
        winapi.activate_existing(APP_TITLE)
        return
    if h:
        if _ask(_T("「Desk Toolbelt」已经在运行，但它的窗口卡住了（无响应），"
                "所以刚才双击图标才没有反应。\n\n"
                "是否强制结束它并重新打开？\n"
                "（稿纸和剪贴板历史都已经存盘，不会丢）")):
            if winapi.kill_window_process(h):
                time.sleep(0.9)               # 等它把数据库和托盘放干净
                _relaunch()
        return
    _ask(_T("「Desk Toolbelt」已在后台运行，但没能把窗口叫出来。\n\n"
         "请点一下任务栏右下角的托盘区，找到 Desk Toolbelt 图标：\n"
         "· 双击图标可唤回窗口\n"
         "· 右键 → 退出 Desk Toolbelt，然后再双击桌面图标\n\n"
         "如果托盘图标也点不动，请在任务管理器里结束 Desk Toolbelt 进程。"))


def _selftest(root):
    """打包后的静默自检：主窗口全程不显示，验完写日志并退出。

    用途：交付前确认「装好的 exe 能启动、界面能搭出来、菜单能弹」，
    同时不在用户桌面上闪任何窗口。
    """
    out = []
    state = {"ok": True}
    log_path = os.path.join(data_dir(), "selftest.log")

    def _dump():
        try:
            with open(log_path, "w", encoding="utf-8") as f:
                f.write("\n".join(out) + ("\n" if out else ""))
        except Exception:
            pass

    def note(name, cond, detail=""):
        state["ok"] = state["ok"] and bool(cond)
        out.append(("  OK   " if cond else "  FAIL ") + name +
                   ("" if cond else "  " + str(detail)))
        _dump()

    try:
        root.withdraw()
        App._start_clip_monitor = lambda self: None
        App._start_hotkeys = lambda self: None
        App._start_show_watch = lambda self: None
        app = App(root)
        root._app = app
        note("主界面搭建成功", True)
        note("页面数量", len(app.pages) >= 6, len(app.pages))
        note("托盘已就绪", app._tray is not None and app._tray.ok,
             app._tray)
        app._show_menu()
        note("设置菜单能弹出", app._menu_root is not None
             and app._menu_root._top is not None)
        MacMenu.close_all()
        app._prewarm_menu()
        note("预热无异常", app._menu_root is not None)
        note("功能清单完整", len(ABOUT_MODULES) >= 6, len(ABOUT_MODULES))
        # 绿色便携：可写目录下数据必须在程序目录旁，不落到 AppData
        _d = os.path.abspath(data_dir())
        _want = os.path.join(os.path.abspath(app_dir()), "data")
        note("绿色便携（数据在程序目录旁）",
             os.path.normcase(_d) == os.path.normcase(_want)
             and os.path.isfile(os.path.join(_d, "data.db")), _d)
        MacMenu.close_all()
        # 界面风格：三套主题都能切换，配色与皮带款式联动，最后恢复原风格
        old = W.current_theme()
        ok_theme = True
        for k, t in W.THEMES.items():
            app._set_theme(k)
            root.update_idletasks()
            belt = t["colors"]["belt"]
            if not (W.current_theme() == k and C.get("belt") == belt
                    and getattr(app.belt, "_style_name", None) == belt):
                ok_theme = False
        app._set_theme(old)
        root.update_idletasks()
        note("界面风格切换（配色+皮带款式联动）",
             ok_theme and W.current_theme() == old and app._page in app.pages,
             W.current_theme())
        MacMenu.close_all()
        # 多语言：切到英文 / 繁体重建界面，工具栏名称应跟着变，最后恢复原偏好（不改配置）
        old_pref = i18n.preference()
        ok_lang = True
        for code, expect in (("en", "Calc Pad"), ("zh-Hant", "計算稿紙")):
            i18n.set_preference(code)
            W.resolve_ui_font(root)
            app._rebuild_ui()
            root.update_idletasks()
            if app.belt._items[0][1] != expect:
                ok_lang = False
        i18n.set_preference(old_pref)
        W.resolve_ui_font(root)
        app._rebuild_ui()
        root.update_idletasks()
        note("多语言切换（词条齐全、工具栏名称随语言变化）",
             ok_lang and i18n.current() == i18n.resolve(old_pref)
             and len(i18n.available()) == 14,
             (i18n.current(), len(i18n.available())))
        MacMenu.close_all()
    except Exception:
        note("自检过程无异常", False, traceback.format_exc()[-600:])
    finally:
        try:
            if getattr(root, "_app", None) is not None and root._app._tray:
                root._app._tray.stop()
        except Exception:
            pass
        try:
            root.destroy()
        except Exception:
            pass

    text = "\n".join(out)
    _dump()
    try:
        sys.stdout.write(text + "\n")
        sys.stdout.flush()
    except Exception:
        pass
    return 0 if state["ok"] else 1


def main():
    winapi.set_dpi_aware()
    winapi.app_user_model_id("DeskToolbelt.Portable")
    if "--selftest" in sys.argv:
        root = tk.Tk()
        os._exit(_selftest(root))
    if not single_instance():
        second_instance()
        return
    root = tk.Tk()
    try:
        root.tk.call("tk", "scaling", root.winfo_fpixels("1i") / 72.0)
    except Exception:
        pass
    try:
        root._app = App(root)     # 挂在 root 上，避免 App 被 GC 回收
    except Exception:
        err = traceback.format_exc()
        try:
            p = os.path.join(data_dir(), "error.log")
            with open(p, "a", encoding="utf-8") as f:
                f.write("\n[%s]\n%s\n" % (now_str(), err))
        except Exception:
            pass
        try:
            messagebox.showerror("启动失败", err[-1500:])
        except Exception:
            pass
        return
    root.mainloop()


if __name__ == "__main__":
    main()
