# -*- coding: utf-8 -*-
"""测试静默化：把 Tk 窗口挪到屏幕外，跑测试时桌面上不会闪任何东西。

用法：
    import dev_quiet
    root = tk.Tk()
    dev_quiet.quiet(root)

把屏幕尺寸临时报大，是为了骗过各种「窗口不出屏」的钳制逻辑——否则
popup(x=8100) 会被夹回屏幕内，又跑到用户眼前。
"""

FAR = 8000
FAKE_W = 20000
FAKE_H = 20000


def quiet(win, x=FAR, y=200):
    """窗口挪到屏幕外 + 报大屏幕尺寸。"""
    try:
        win.geometry("+%d+%d" % (x, y))
    except Exception:
        pass
    win.winfo_screenwidth = lambda: FAKE_W
    win.winfo_screenheight = lambda: FAKE_H
    return win


def offscreen(win):
    """只挪位置，不改屏幕尺寸（需要真实屏幕尺寸做断言时用）。"""
    try:
        win.geometry("+%d+%d" % (FAR, 200))
    except Exception:
        pass
    return win
