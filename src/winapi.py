# -*- coding: utf-8 -*-
"""Windows 原生能力封装：剪贴板、全局热键、窗口、托盘。"""
from i18n import tr as _T
import ctypes
import ctypes.wintypes as wt
import os
import sys
import threading
import time

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

CF_UNICODETEXT = 13
CF_DIB = 8
CF_HDROP = 15
GMEM_MOVEABLE = 0x0002
WM_HOTKEY = 0x0312
MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN = 1, 2, 4, 8
_GWL_EXSTYLE = -20
_WS_EX_TOOLWINDOW = 0x00000080

_PROBE_ID = 0x4B1D          # 探测用的临时热键 id，不会和真实 id 冲突


def probe_hotkey(mods, vk):
    """试注册一次：能注册说明这个组合键当前可用，注册不上说明被占用了。"""
    try:
        user32.RegisterHotKey.argtypes = [wt.HWND, ctypes.c_int, wt.UINT, wt.UINT]
        user32.RegisterHotKey.restype = wt.BOOL
        user32.UnregisterHotKey.argtypes = [wt.HWND, ctypes.c_int]
        if user32.RegisterHotKey(None, _PROBE_ID, mods, vk):
            user32.UnregisterHotKey(None, _PROBE_ID)
            return True
        return False
    except Exception:
        return True         # 探测本身出错就别拦着用户

_VK_NAMES = {
    0x20: "Space", 0x0D: "Enter", 0x09: "Tab", 0x1B: "Esc",
    0x25: "Left", 0x26: "Up", 0x27: "Right", 0x28: "Down",
    0x2C: "PrtSc", 0x2D: "Insert", 0x2E: "Delete",
    0x24: "Home", 0x23: "End", 0x21: "PgUp", 0x22: "PgDn",
    0xC0: "`", 0xBD: "-", 0xBB: "=", 0xDB: "[", 0xDD: "]",
    0xDC: "\\", 0xBA: ";", 0xDE: "'", 0xBC: ",", 0xBE: ".",
    0xBF: "/",
}


def vk_name(vk):
    """虚拟键码 → 显示名。"""
    vk = int(vk)
    if 0x41 <= vk <= 0x5A or 0x30 <= vk <= 0x39:
        return chr(vk)
    if 0x70 <= vk <= 0x87:
        return "F%d" % (vk - 0x6F)
    return _VK_NAMES.get(vk, "0x%02X" % vk)


def hotkey_text(mods, vk):
    """(修饰键, 键码) → "Ctrl+Alt+A"。"""
    parts = []
    if mods & MOD_CONTROL:
        parts.append("Ctrl")
    if mods & MOD_ALT:
        parts.append("Alt")
    if mods & MOD_SHIFT:
        parts.append("Shift")
    if mods & MOD_WIN:
        parts.append("Win")
    parts.append(vk_name(vk))
    return "+".join(parts)


def vk_from_keysym(keysym):
    """tkinter 的 keysym → 虚拟键码；无法识别返回 0。"""
    if not keysym:
        return 0
    if len(keysym) == 1 and keysym.isalnum():
        return ord(keysym.upper())
    if keysym.startswith("F") and keysym[1:].isdigit():
        n = int(keysym[1:])
        if 1 <= n <= 24:
            return 0x6F + n
    table = {"space": 0x20, "Return": 0x0D, "Tab": 0x09, "Escape": 0x1B,
             "Left": 0x25, "Up": 0x26, "Right": 0x27, "Down": 0x28,
             "Insert": 0x2D, "Delete": 0x2E, "Home": 0x24, "End": 0x23,
             "Prior": 0x21, "Next": 0x22, "Print": 0x2C,
             "grave": 0xC0, "minus": 0xBD, "equal": 0xBB,
             "bracketleft": 0xDB, "bracketright": 0xDD, "backslash": 0xDC,
             "semicolon": 0xBA, "apostrophe": 0xDE,
             "comma": 0xBC, "period": 0xBE, "slash": 0xBF}
    return table.get(keysym, 0)

kernel32.GlobalAlloc.restype = wt.HGLOBAL
kernel32.GlobalLock.argtypes = [wt.HGLOBAL]
kernel32.GlobalLock.restype = ctypes.c_void_p
kernel32.GlobalUnlock.argtypes = [wt.HGLOBAL]
user32.GetClipboardData.argtypes = [wt.UINT]
user32.GetClipboardData.restype = wt.HANDLE
user32.SetClipboardData.argtypes = [wt.UINT, wt.HANDLE]
user32.SetClipboardData.restype = wt.HANDLE


def set_dpi_aware():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass


def app_user_model_id(app_id="CalcPad.Portable.1"):
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:
        pass


# ---------------- 剪贴板 ----------------

def clipboard_seq():
    try:
        return user32.GetClipboardSequenceNumber()
    except Exception:
        return 0


def get_clipboard_text(retries=6):
    for _ in range(retries):
        if user32.OpenClipboard(None):
            break
        time.sleep(0.02)
    else:
        return None
    try:
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            return None
        ptr = kernel32.GlobalLock(handle)
        if not ptr:
            return None
        try:
            return ctypes.c_wchar_p(ptr).value
        finally:
            kernel32.GlobalUnlock(handle)
    except Exception:
        return None
    finally:
        try:
            user32.CloseClipboard()
        except Exception:
            pass


def set_clipboard_text(text, retries=6):
    data = text.encode("utf-16-le") + b"\x00\x00"
    h = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
    if not h:
        return False
    ptr = kernel32.GlobalLock(h)
    if not ptr:
        return False
    ctypes.memmove(ptr, data, len(data))
    kernel32.GlobalUnlock(h)

    for _ in range(retries):
        if user32.OpenClipboard(None):
            break
        time.sleep(0.02)
    else:
        return False
    try:
        user32.EmptyClipboard()
        ok = bool(user32.SetClipboardData(CF_UNICODETEXT, h))
        return ok
    finally:
        user32.CloseClipboard()


# ---------------- 剪贴板：格式探测 / 图片 / 文件 ----------------

user32.EnumClipboardFormats.argtypes = [wt.UINT]
user32.EnumClipboardFormats.restype = wt.UINT
user32.GetClipboardFormatNameW.argtypes = [wt.UINT, wt.LPWSTR, ctypes.c_int]
user32.RegisterClipboardFormatW.argtypes = [wt.LPWSTR]
user32.RegisterClipboardFormatW.restype = wt.UINT


def clipboard_excluded():
    """密码管理器等会标记「不要记录」。命中则跳过本次采集。"""
    if not user32.OpenClipboard(None):
        return False
    try:
        fmt = 0
        while True:
            fmt = user32.EnumClipboardFormats(fmt)
            if not fmt:
                break
            buf = ctypes.create_unicode_buffer(256)
            n = user32.GetClipboardFormatNameW(fmt, buf, 256)
            name = buf.value if n else ""
            if name == "ExcludeClipboardContentFromMonitorProcessing":
                return True
            if name == "CanIncludeInClipboardHistory":
                h = user32.GetClipboardData(fmt)
                if h:
                    ptr = kernel32.GlobalLock(h)
                    if ptr:
                        try:
                            val = ctypes.c_uint32.from_address(ptr).value
                        finally:
                            kernel32.GlobalUnlock(h)
                        if val == 0:
                            return True
    except Exception:
        return False
    finally:
        try:
            user32.CloseClipboard()
        except Exception:
            pass
    return False


def grab_clipboard():
    """返回 ('image', PIL.Image) / ('files', [路径]) / (None, None)。"""
    try:
        from PIL import Image, ImageGrab
    except Exception:
        return None, None
    try:
        data = ImageGrab.grabclipboard()
    except Exception:
        return None, None
    if isinstance(data, Image.Image):
        return "image", data
    if isinstance(data, list):
        paths = [p for p in data if isinstance(p, str) and p]
        if paths:
            return "files", paths
    return None, None


def get_clipboard_image():
    """剪贴板里是图片就返回 PIL.Image，否则 None。"""
    kind, data = grab_clipboard()
    return data if kind == "image" else None


def set_clipboard_image(img):
    """把 PIL 图片放回剪贴板（CF_DIB）。"""
    import struct
    try:
        from PIL import Image
    except Exception:
        return False
    try:
        im = img.convert("RGB")
        w, h = im.size
        bits = im.transpose(Image.FLIP_TOP_BOTTOM).tobytes("raw", "BGRX")
        header = struct.pack("<IiiHHIIiiII", 40, w, h, 1, 32, 0, len(bits), 0, 0, 0, 0)
        data = header + bits
    except Exception:
        return False
    handle = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
    if not handle:
        return False
    ptr = kernel32.GlobalLock(handle)
    if not ptr:
        return False
    ctypes.memmove(ptr, data, len(data))
    kernel32.GlobalUnlock(handle)
    for _ in range(6):
        if user32.OpenClipboard(None):
            break
        time.sleep(0.02)
    else:
        return False
    try:
        user32.EmptyClipboard()
        return bool(user32.SetClipboardData(CF_DIB, handle))
    finally:
        user32.CloseClipboard()


class _DROPFILES(ctypes.Structure):
    _fields_ = [("pFiles", wt.DWORD), ("x", wt.LONG), ("y", wt.LONG),
                ("fNC", wt.BOOL), ("fWide", wt.BOOL)]


def set_clipboard_files(paths):
    """把一组文件放回剪贴板（CF_HDROP），可以在资源管理器里粘贴。"""
    paths = [os.path.abspath(p) for p in paths if p]
    if not paths:
        return False
    df = _DROPFILES()
    df.pFiles = ctypes.sizeof(_DROPFILES)
    df.fWide = True
    payload = bytes(df) + ("\0".join(paths) + "\0\0").encode("utf-16-le")
    handle = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(payload))
    if not handle:
        return False
    ptr = kernel32.GlobalLock(handle)
    if not ptr:
        return False
    ctypes.memmove(ptr, payload, len(payload))
    kernel32.GlobalUnlock(handle)
    for _ in range(6):
        if user32.OpenClipboard(None):
            break
        time.sleep(0.02)
    else:
        return False
    try:
        user32.EmptyClipboard()
        return bool(user32.SetClipboardData(CF_HDROP, handle))
    finally:
        user32.CloseClipboard()


# ---------------- 粘贴到上一个输入窗口 ----------------

_VK_CONTROL = 0x11
_VK_MENU = 0x12
_VK_V = 0x56
_KEYEVENTF_KEYUP = 0x0002
_DESKTOP_CLASSES = ("Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd")


def foreground_hwnd():
    try:
        return int(user32.GetForegroundWindow() or 0)
    except Exception:
        return 0


def window_pid(hwnd):
    try:
        pid = wt.DWORD(0)
        user32.GetWindowThreadProcessId(wt.HWND(hwnd), ctypes.byref(pid))
        return int(pid.value)
    except Exception:
        return 0


def is_window(hwnd):
    try:
        return bool(user32.IsWindow(wt.HWND(hwnd)))
    except Exception:
        return False


def window_class(hwnd):
    buf = ctypes.create_unicode_buffer(128)
    try:
        user32.GetClassNameW(wt.HWND(hwnd), buf, 128)
    except Exception:
        pass
    return buf.value


def is_desktop_window(hwnd):
    """桌面 / 任务栏：不算输入窗口，不往那儿粘贴。"""
    return window_class(hwnd) in _DESKTOP_CLASSES


def set_foreground(hwnd):
    """把目标窗口切回前台。先直接试，被前台锁拦下就模拟一次 Alt 解锁再试。"""
    if not hwnd or not is_window(hwnd):
        return False
    try:
        if user32.IsIconic(wt.HWND(hwnd)):
            user32.ShowWindow(wt.HWND(hwnd), 9)       # SW_RESTORE
        ok = bool(user32.SetForegroundWindow(wt.HWND(hwnd)))
        if not ok:
            user32.keybd_event(_VK_MENU, 0, 0, 0)
            user32.keybd_event(_VK_MENU, 0, _KEYEVENTF_KEYUP, 0)
            ok = bool(user32.SetForegroundWindow(wt.HWND(hwnd)))
        return ok
    except Exception:
        return False


def send_paste():
    """给当前前台窗口发 Ctrl+V。"""
    try:
        user32.keybd_event(_VK_CONTROL, 0, 0, 0)
        user32.keybd_event(_VK_V, 0, 0, 0)
        user32.keybd_event(_VK_V, 0, _KEYEVENTF_KEYUP, 0)
        user32.keybd_event(_VK_CONTROL, 0, _KEYEVENTF_KEYUP, 0)
        return True
    except Exception:
        return False


def paste_to_window(hwnd, wait_ms=45):
    """切到目标窗口 → 等焦点落定 → 发 Ctrl+V。剪贴板内容要由调用方先写好。"""
    if not hwnd or not is_window(hwnd) or is_desktop_window(hwnd):
        return False
    if not set_foreground(hwnd):
        return False
    time.sleep(max(0, wait_ms) / 1000.0)
    return send_paste()


# ---------------- 全局热键 ----------------

class HotkeyManager:
    """在独立线程里注册全局热键并跑消息循环。"""

    def __init__(self):
        self._thread = None
        self._stop = False
        self._bindings = []      # [(id, mods, vk)]
        self._callback = None
        self.registered = []

    def start(self, bindings, callback):
        self._bindings = list(bindings)
        self._callback = callback
        self._stop = False
        self.registered = []
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        try:
            for hid, mods, vk in self._bindings:
                if user32.RegisterHotKey(None, hid, mods, vk):
                    self.registered.append(hid)
        except Exception:
            pass
        msg = wt.MSG()
        while not self._stop:
            ret = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
            if ret == 0 or ret == -1:
                break
            if msg.message == WM_HOTKEY and self._callback:
                try:
                    self._callback(int(msg.wParam))
                except Exception:
                    pass
        # 热键挂在「注册它的那个线程」上，必须在本线程内注销，
        # 从主线程调 UnregisterHotKey 是无效的（原来就踩了这个坑）。
        for hid in list(self.registered):
            try:
                user32.UnregisterHotKey(None, hid)
            except Exception:
                pass
        self.registered = []

    def stop(self):
        self._stop = True
        t = self._thread
        if t is None:
            return
        try:
            if t.ident:
                user32.PostThreadMessageW(t.ident, 0x0012, 0, 0)   # WM_QUIT
        except Exception:
            pass
        try:
            t.join(timeout=0.8)      # 等它真的退出来，热键才会被系统释放
        except Exception:
            pass


def suggest_hotkey(mods, vk, skip=()):
    """给一个被占用的组合键找一个当前可用的替代（先加修饰键，再换功能键）。"""
    cands = []
    for c in ((MOD_CONTROL | MOD_ALT, vk), (MOD_CONTROL | MOD_SHIFT, vk),
              (MOD_ALT | MOD_SHIFT, vk),
              (MOD_CONTROL | MOD_ALT | MOD_SHIFT, vk)):
        if c != (mods, vk) and c not in skip:
            cands.append(c)
    for fk in (0x74, 0x75, 0x76, 0x77, 0x78, 0x79, 0x7A, 0x7B):   # F5–F12
        for c in ((MOD_CONTROL | MOD_ALT, fk), (0, fk)):
            if c not in skip:
                cands.append(c)
    for c in cands:
        if probe_hotkey(*c):
            return c
    return None


# ---------------- 窗口 ----------------

def set_topmost(hwnd, on):
    try:
        HWND_TOPMOST, HWND_NOTOPMOST = -1, -2
        SWP_NOMOVE, SWP_NOSIZE, SWP_NOACTIVATE = 0x0002, 0x0001, 0x0010
        user32.SetWindowPos(hwnd, HWND_TOPMOST if on else HWND_NOTOPMOST,
                            0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
    except Exception:
        pass


def is_tool_window(hwnd):
    """工具窗（菜单 / 提示 / 放大镜 / 贴图…）——永远不该被「提到前台」。"""
    try:
        ex = user32.GetWindowLongW(hwnd, _GWL_EXSTYLE) & 0xFFFFFFFF
        return bool(ex & _WS_EX_TOOLWINDOW)
    except Exception:
        return False


def has_caption(hwnd):
    """有标题栏（WS_CAPTION）的才是「真窗口」；弹窗、无边框窗都不算。"""
    try:
        st = user32.GetWindowLongW(hwnd, -16) & 0xFFFFFFFF
        return (st & 0x00C00000) == 0x00C00000
    except Exception:
        return False


def root_hwnd(win):
    """拿 Tk 窗口真正的顶层 HWND。

    `win.winfo_id()` 给的是内层 HWND，外面还套着一层 TkTopLevel。
    `GetAncestor(.., GA_ROOT)` 才是那个有标题栏的顶层窗口。
    """
    try:
        h = win.winfo_id()
        top = user32.GetAncestor(h, 2)       # GA_ROOT
        return top or h
    except Exception:
        return 0


def set_window_icon(hwnd, ico_path):
    """把窗口**类**的大/小图标也换成程序图标（任务栏按钮用的就是它）。

    Tk 的 wm iconbitmap 只设 WM_SETICON（窗口图标），TkTopLevel 窗口类上
    仍然是 Tk 默认的蓝色羽毛；程序设了 AppUserModelID 后，任务栏按钮按
    类图标显示，于是任务栏上就出现一根羽毛。这里用 LoadImage 从 .ico 里
    按系统图标尺寸载入，再写进 GCLP_HICON / GCLP_HICONSM。
    句柄由进程持有到退出，不需要（也不能）提前 DestroyIcon。
    """
    try:
        if not hwnd or not ico_path or not os.path.isfile(ico_path):
            return False
        u = user32
        u.LoadImageW.argtypes = [wt.HINSTANCE, wt.LPCWSTR, wt.UINT,
                                 ctypes.c_int, ctypes.c_int, wt.UINT]
        u.LoadImageW.restype = ctypes.c_void_p
        u.SetClassLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int,
                                       ctypes.c_void_p]
        u.SetClassLongPtrW.restype = ctypes.c_void_p
        LR_LOADFROMFILE, IMAGE_ICON = 0x10, 1
        cx, cy = u.GetSystemMetrics(11), u.GetSystemMetrics(12)   # SM_CXICON
        sx, sy = u.GetSystemMetrics(49), u.GetSystemMetrics(50)   # SM_CXSMICON
        big = u.LoadImageW(None, ico_path, IMAGE_ICON, cx, cy, LR_LOADFROMFILE)
        small = u.LoadImageW(None, ico_path, IMAGE_ICON, sx, sy, LR_LOADFROMFILE)
        done = False
        if big:
            u.SetClassLongPtrW(ctypes.c_void_p(hwnd), -14, big)   # GCLP_HICON
            done = True
        if small:
            u.SetClassLongPtrW(ctypes.c_void_p(hwnd), -34, small)  # GCLP_HICONSM
            done = True
        return done
    except Exception:
        return False


def bring_to_front(hwnd):
    if not hwnd:
        return False
    # 只对真窗口做 ShowWindow：工具窗是菜单 / 提示 / 放大镜这些浮层，
    # 一旦被 SW_RESTORE 唤出来就会「自己挂在桌面上」。
    if is_tool_window(hwnd) or not has_caption(hwnd):
        return False
    try:
        user32.ShowWindow(hwnd, 9)          # SW_RESTORE
        user32.SetForegroundWindow(hwnd)
        return True
    except Exception:
        return False


def find_app_window(title="Desk Toolbelt", cls="TkTopLevel", pid=None):
    """按标题 + 类名找**主窗口**，隐藏（已最小化到托盘）的也找得到。

    两个硬条件：不能是工具窗、必须有标题栏。

    为什么必须这么挑：Tk 里每个 Toplevel 都默认继承应用标题，自绘菜单窗口
    也叫应用名；而 EnumWindows 是按 Z 序从上往下枚举的，topmost 的菜单
    窗口排在主窗口前面。v2.8 及以前只比对标题，于是「重新打开 / 从托盘打开」
    时把菜单窗口当成了主窗口去 ShowWindow——菜单就这样「自己挂在桌面上」。
    """
    found = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(h, _):
        if pid is not None:
            # 只看自己进程的窗口：机器上可能还跑着另一份同款程序，
            # 不限定 pid 就会把别人家的窗口当成自己的（自测里踩过）。
            owner = wt.DWORD()
            user32.GetWindowThreadProcessId(h, ctypes.byref(owner))
            if owner.value != pid:
                return True
        buf = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(h, buf, 256)
        if buf.value != title:
            return True
        cbuf = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(h, cbuf, 256)
        if cbuf.value != cls:
            return True
        if is_tool_window(h) or not has_caption(h):
            return True                     # 菜单 / 提示 / 浮层，不是主窗口
        st = user32.GetWindowLongW(h, -16) & 0xFFFFFFFF
        found.append((bool(st & 0x10000000), h))   # 可见的排前面
        return True

    try:
        user32.EnumWindows(cb, 0)
    except Exception:
        return None
    found.sort(reverse=True)
    return found[0][1] if found else None


def activate_existing(title="Desk Toolbelt", cls="TkTopLevel"):
    """第二个实例启动时，把已经在跑的那个窗口叫到前台。

    窗口可能被 withdraw 到托盘（此时 IsWindowVisible 为 False），
    所以先 SW_SHOW 再置前；SetForegroundWindow 受前台锁限制，
    用 SetWindowPos 顶一下最上层再撤回，绕过限制。
    """
    h = find_app_window(title, cls)
    if not h:
        return False
    try:
        user32.ShowWindow(h, 5)             # SW_SHOW：隐藏的也能显示
        user32.ShowWindow(h, 9)             # SW_RESTORE：最小化的还原
        user32.SetWindowPos(h, -1, 0, 0, 0, 0, 0x0001 | 0x0002)   # TOPMOST
        user32.SetWindowPos(h, -2, 0, 0, 0, 0, 0x0001 | 0x0002)   # NOTOPMOST
        user32.SetForegroundWindow(h)
        return True
    except Exception:
        return False


def is_hung(hwnd):
    """窗口 5 秒没处理消息就算卡死（和任务管理器「未响应」同一判据）。"""
    try:
        user32.IsHungAppWindow.argtypes = [wt.HWND]
        user32.IsHungAppWindow.restype = wt.BOOL
        return bool(user32.IsHungAppWindow(hwnd))
    except Exception:
        return False


def top_hwnd(hwnd):
    """Tk 的 winfo_id() 给的是内层子窗口，取它真正的顶层窗口。"""
    try:
        user32.GetParent.restype = ctypes.c_void_p
        user32.GetParent.argtypes = [ctypes.c_void_p]
        p = user32.GetParent(ctypes.c_void_p(hwnd))
        return int(p) if p else hwnd
    except Exception:
        return hwnd


def exclude_from_capture(hwnd):
    """让窗口不出现在抓屏/录屏里（Win10 2004+）。放大镜靠它避免镜中镜。"""
    try:
        user32.SetWindowDisplayAffinity.argtypes = [ctypes.c_void_p, wt.UINT]
        user32.SetWindowDisplayAffinity.restype = wt.BOOL
        return bool(user32.SetWindowDisplayAffinity(ctypes.c_void_p(hwnd),
                                                     0x11))  # EXCLUDEFROMCAPTURE
    except Exception:
        return False


def cursor_pos():
    pt = wt.POINT()
    try:
        user32.GetCursorPos(ctypes.byref(pt))
        return pt.x, pt.y
    except Exception:
        return 0, 0


def virtual_screen():
    """整个虚拟桌面的 (x, y, 宽, 高)，多屏时可能是负坐标。"""
    try:
        return (user32.GetSystemMetrics(76), user32.GetSystemMetrics(77),
                user32.GetSystemMetrics(78), user32.GetSystemMetrics(79))
    except Exception:
        return 0, 0, 1920, 1080


class _RECT(ctypes.Structure):
    _fields_ = [("left", wt.LONG), ("top", wt.LONG),
                ("right", wt.LONG), ("bottom", wt.LONG)]


class _MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", _RECT),
                ("rcWork", _RECT), ("dwFlags", wt.DWORD)]


def monitor_work_area(x, y):
    """包含屏幕坐标 (x, y) 的那块显示器的可用区域 (left, top, right, bottom)。

    排除任务栏；双屏时可能是负坐标（副屏在主屏左侧/上方）。拿不到就退回
    整个虚拟桌面——绝不能退回 winfo_screenwidth（那只是主屏的尺寸）。
    """
    try:
        user32.MonitorFromPoint.argtypes = [wt.POINT, wt.DWORD]
        user32.MonitorFromPoint.restype = ctypes.c_void_p
        user32.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        user32.GetMonitorInfoW.restype = wt.BOOL
        hmon = user32.MonitorFromPoint(wt.POINT(int(x), int(y)), 2)  # NEAREST
        if hmon:
            mi = _MONITORINFO()
            mi.cbSize = ctypes.sizeof(_MONITORINFO)
            if user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                r = mi.rcWork
                if r.right > r.left and r.bottom > r.top:
                    return (r.left, r.top, r.right, r.bottom)
    except Exception:
        pass
    vx, vy, vw, vh = virtual_screen()
    return (vx, vy, vx + vw, vy + vh)


def system_langid():
    """系统界面语言的 LANGID（如 0x0804 简体中文 / 0x0404 繁体中文）。"""
    try:
        # GetUserDefaultUILanguage 导出在 kernel32（不在 user32）
        kernel32.GetUserDefaultUILanguage.argtypes = []
        kernel32.GetUserDefaultUILanguage.restype = wt.WORD
        v = int(kernel32.GetUserDefaultUILanguage())
        if not v:
            v = int(kernel32.GetSystemDefaultUILanguage())
        return v
    except Exception:
        return 0


def kill_window_process(hwnd):
    """结束某个窗口所属的进程（只在用户确认「强制重开」时用）。"""
    try:
        user32.GetWindowThreadProcessId.argtypes = [wt.HWND,
                                                    ctypes.POINTER(wt.DWORD)]
        pid = wt.DWORD(0)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if not pid.value:
            return False
        kernel32.OpenProcess.restype = ctypes.c_void_p
        kernel32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
        kernel32.TerminateProcess.argtypes = [ctypes.c_void_p, wt.UINT]
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        hp = kernel32.OpenProcess(0x0001, False, pid.value)   # PROCESS_TERMINATE
        if not hp:
            return False
        ok = bool(kernel32.TerminateProcess(ctypes.c_void_p(hp), 1))
        kernel32.CloseHandle(ctypes.c_void_p(hp))
        return ok
    except Exception:
        return False


# ---- 单实例唤醒：命名事件（比找窗口可靠，窗口藏起来也照样通知得到）----
_SHOW_EVENT = "Local\\DeskToolbelt_Show_v3"


def create_show_event():
    try:
        kernel32.CreateEventW.restype = ctypes.c_void_p
        kernel32.CreateEventW.argtypes = [ctypes.c_void_p, wt.BOOL, wt.BOOL,
                                          wt.LPCWSTR]
        return kernel32.CreateEventW(None, False, False, _SHOW_EVENT) or None
    except Exception:
        return None


def signal_show():
    """第二个实例调用：通知已经在跑的那个把窗口弹出来。"""
    try:
        kernel32.OpenEventW.restype = ctypes.c_void_p
        kernel32.OpenEventW.argtypes = [wt.DWORD, wt.BOOL, wt.LPCWSTR]
        kernel32.SetEvent.argtypes = [ctypes.c_void_p]
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        h = kernel32.OpenEventW(0x0002, False, _SHOW_EVENT)   # EVENT_MODIFY_STATE
        if not h:
            return False
        kernel32.SetEvent(ctypes.c_void_p(h))
        kernel32.CloseHandle(ctypes.c_void_p(h))
        return True
    except Exception:
        return False


def watch_show_event(handle, on_signal, stopped):
    """后台线程：等唤醒事件。回调只该往队列里塞东西，绝不能碰 Tk。"""
    try:
        kernel32.WaitForSingleObject.argtypes = [ctypes.c_void_p, wt.DWORD]
        kernel32.WaitForSingleObject.restype = wt.DWORD
    except Exception:
        return
    while not stopped():
        try:
            r = kernel32.WaitForSingleObject(ctypes.c_void_p(handle), 500)
        except Exception:
            return
        if r == 0:                          # WAIT_OBJECT_0
            try:
                on_signal()
            except Exception:
                pass


def resource_path(*parts):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, *parts)


def open_folder(path):
    try:
        os.startfile(path)
    except Exception:
        pass


# ---------------- 开机自启（走启动文件夹，不写注册表） ----------------

AUTOSTART_NAME = "Desk Toolbelt.lnk"


def startup_dir():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    d = os.path.join(base, "Microsoft", "Windows", "Start Menu", "Programs",
                     "Startup")
    return d


def autostart_lnk():
    return os.path.join(startup_dir(), AUTOSTART_NAME)


def autostart_on():
    """在「启动」文件夹放一个快捷方式。纯文件操作，不碰注册表。"""
    exe = sys.executable if getattr(sys, "frozen", False) else None
    if not exe or not os.path.isfile(exe):
        return False, _T("只有打包后的 Desk Toolbelt.exe 才能设置开机自启")
    lnk = autostart_lnk()
    try:
        os.makedirs(startup_dir(), exist_ok=True)
        try:
            import pylnk3
        except Exception:
            return False, _T("缺少 pylnk3，无法创建启动快捷方式")
        pylnk3.for_file(exe, lnk, description=_T("Desk Toolbelt · 开机自动启动"),
                        icon_file=exe, icon_index=0,
                        work_dir=os.path.dirname(exe))
        return os.path.isfile(lnk), _T("已设置为开机自动启动")
    except Exception as e:
        return False, _T("设置失败：%s") % e


def autostart_off():
    lnk = autostart_lnk()
    try:
        if os.path.isfile(lnk):
            os.remove(lnk)
        return True, _T("已取消开机自动启动")
    except Exception as e:
        return False, _T("取消失败：%s") % e


def autostart_enabled():
    return os.path.isfile(autostart_lnk())


# ---------------- 托盘 ----------------

class Tray:
    """系统托盘图标。

    硬约束：pystray 的回调跑在它自己的线程里，而 tkinter 只允许主线程操作。
    所以这里的每个菜单项都只做一件事——把动作名丢进队列，由 Tk 主线程取出来执行。
    之前直接把 on_show / on_quit 传进来，点一下托盘就会让 Tcl 跨线程死等，整程序卡死。
    """

    def __init__(self, icon_path, title, post, labels=None):
        self.icon = None
        self._img = None
        self._ok = False
        self._labels = labels if labels is not None else {}
        if not callable(post):
            return
        try:
            import pystray
            from PIL import Image

            self._img = Image.open(icon_path)      # 留住引用，别被 GC 回收
            self._pystray = pystray
            # 注意：pystray 求值动态文字时会传一个 menu item 参数（self._text(self)），
            # 写成无参 lambda 会在线程里抛 TypeError，托盘图标直接消失。
            menu = pystray.Menu(
                pystray.MenuItem(lambda item: _T("显示 Desk Toolbelt"),
                                 lambda *a: post("show"), default=True),
                pystray.MenuItem(_T("设置…"), lambda *a: post("settings")),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(lambda item: self._labels.get("user", _T("用户")),
                                 lambda *a: post("about")),
                pystray.MenuItem(lambda item: self._labels.get(
                    "monitor", _T("暂停剪贴板监控")), lambda *a: post("monitor")),
                pystray.MenuItem(_T("打开截图文件夹"), lambda *a: post("folder")),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(_T("关于 Desk Toolbelt"), lambda *a: post("about")),
                pystray.MenuItem(_T("退出 Desk Toolbelt"), lambda *a: post("quit")),
            )
            self.icon = pystray.Icon("desk_toolbelt", self._img, title, menu)
            self.icon.run_detached()
            # 图标是 pystray 在自己的线程里建的，建失败只会静默死线程。
            # 这里等一下确认它真的可见，不可见就降级，别留一个假的「已最小化到托盘」。
            self._ok = self._wait_ready()
        except Exception:
            self._ok = False

    def _wait_ready(self, timeout=1.5):
        end = time.time() + timeout
        while time.time() < end:
            try:
                if getattr(self.icon, "visible", False):
                    return True
            except Exception:
                return False
            time.sleep(0.06)
        return False

    @property
    def ok(self):
        return self._ok

    def set_label(self, key, text):
        """改菜单文案（比如「暂停/恢复」），改完要 refresh() 才看得到。"""
        try:
            self._labels[key] = text
        except Exception:
            pass

    def refresh(self):
        try:
            if self.icon:
                self.icon.update_menu()
        except Exception:
            pass

    def notify(self, msg, title="Desk Toolbelt"):
        try:
            if self.icon:
                self.icon.notify(msg, title)
        except Exception:
            pass

    def stop(self):
        """在 daemon 线程里停图标并限时等待，避免把退出流程吊住。"""
        if not self.icon:
            return
        ic = self.icon
        self.icon = None
        t = threading.Thread(target=self._do_stop, args=(ic,), daemon=True)
        t.start()
        t.join(1.2)

    @staticmethod
    def _do_stop(ic):
        try:
            ic.stop()
        except Exception:
            pass
