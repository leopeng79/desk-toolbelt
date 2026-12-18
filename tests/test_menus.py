# -*- coding: utf-8 -*-
"""v3.1 多屏菜单定位测试：主菜单留在按钮所在屏、子菜单靠边自动翻向。

用打桩的显示器布局模拟：
  主屏 A: (0, 0, 1920, 1040)
  右副屏 B: (1920, 0, 3840, 1040)
  左副屏 C: (-1920, 0, 0, 1040)
"""
import os
import sys
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import tkinter as tk

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, HERE)                 # dev_quiet.py

import dev_quiet
import widgets as W
import winapi

A = (0, 0, 1920, 1040)
B = (1920, 0, 3840, 1040)
C = (-1920, 0, 0, 1040)


def area_at(px, py):
    for r in (A, B, C):
        if r[0] <= px < r[2] and r[1] <= py < r[3]:
            return r
    return A


W._screen_area = lambda px, py: area_at(px, py)

fails = []


def check(name, cond, detail=""):
    print(("  OK   " if cond else "  FAIL ") + name +
          ("" if cond else "  " + str(detail)))
    if not cond:
        fails.append(name)


root = tk.Tk()
dev_quiet.quiet(root)

# ---- 真实 API 冒烟 ----
try:
    r = winapi.monitor_work_area(100, 100)
    check("monitor_work_area 返回有效矩形",
          len(r) == 4 and r[2] > r[0] and r[3] > r[1], r)
except Exception as e:
    check("monitor_work_area 返回有效矩形", False, e)

# ---- 主菜单：右副屏（坐标 3000+）不被拉回主屏 ----
m = W.MacMenu(root, font=(W.UI_FONT, 10))
m.add_command(label="新建稿纸")
m.add_command(label="复制当前结果")
sub = W.MacMenu(root, font=(W.UI_FONT, 10))
sub.add_command(label="浅色 · 白皮带")
sub.add_command(label="深色 · 炭黑皮带")
sub.add_command(label="经典 · 棕皮带")
m.add_cascade(label="界面风格", menu=sub)
m.add_command(label="退出 Desk Toolbelt")
w, h, _ = m._metrics()

m.popup(3600, 300, anchor=(3700, 300))
root.update()
check("右副屏：菜单在副屏内（x ≥ 1920）", m._rx >= 1920 and m._rx + w <= 3840,
      (m._rx, w))
check("右副屏：菜单贴近请求位置", m._rx == 3600, m._rx)
W.MacMenu.close_all()
root.update()

# 请求 x 落在主屏边缘，但锚点在副屏 → 夹到副屏左缘，不能跑回主屏
m.popup(1800, 300, anchor=(2000, 300))
root.update()
check("锚点在副屏：请求越界也夹回副屏", m._rx >= 1920 and m._rx + w <= 3840,
      (m._rx, w))
W.MacMenu.close_all()
root.update()

# ---- 左副屏（负坐标）不被夹回主屏 ----
m.popup(-500, 300, anchor=(-500, 300))
root.update()
check("左副屏：负坐标菜单留在左副屏", -1920 <= m._rx < 0 and m._rx + w <= 0,
      (m._rx, w))
W.MacMenu.close_all()
root.update()

# 左副屏靠左缘 → 夹到 -1920
m.popup(-1900, 300, anchor=(-1900, 300))
root.update()
check("左副屏：左缘夹到屏内", m._rx >= -1920, (m._rx, w))
W.MacMenu.close_all()
root.update()

# ---- 子菜单：空间够 → 贴父菜单右侧 ----
m.popup(2000, 200, anchor=(2000, 200))
root.update()
i_sub = [i for i, it in enumerate(m._items) if it["kind"] == "cascade"][0]
m._open_sub(i_sub, m._rows()[i_sub][0])
root.update()
sw_, sh_, _ = sub._metrics()
check("子菜单（右侧有空间）：贴父菜单右缘",
      sub._rx == m._rx + m._cv_w - 4 and sub._ry == m._ry + m._rows()[i_sub][0],
      (sub._rx, m._rx, m._cv_w, sub._ry))
check("子菜单（右侧有空间）：完整在屏内",
      sub._rx + sw_ <= 3840 and sub._ry + sh_ <= 1040, (sub._rx, sw_, sub._ry, sh_))
W.MacMenu.close_all()
root.update()

# ---- 子菜单：父菜单贴近右缘 → 翻到左侧，且不覆盖父菜单 ----
m.popup(3840 - w, 200, anchor=(3840 - w, 200))
root.update()
m._open_sub(i_sub, m._rows()[i_sub][0])
root.update()
check("子菜单（靠右缘）：翻到父菜单左侧",
      sub._rx + sw_ <= m._rx + 4 and sub._rx >= 1920,
      (sub._rx, sw_, m._rx))
ov = (sub._rx + sw_) - m._rx
check("子菜单（翻左）：与父菜单仅压边 ≤4px", 0 <= ov <= 4, ov)
check("子菜单（翻左）：完整在屏内", sub._rx >= 1920 and sub._rx + sw_ <= 3840)
W.MacMenu.close_all()
root.update()

# ---- 子菜单：底部空间不足 → 上移，不超出屏底 ----
m.popup(2000, 1040 - h, anchor=(2000, 1040 - h))
root.update()
m._open_sub(i_sub, m._rows()[i_sub][0])
root.update()
check("子菜单（靠底边）：不超出屏幕底部", sub._ry + sh_ <= 1040,
      (sub._ry, sh_))
check("子菜单（靠底边）：不低于屏幕顶部", sub._ry >= 0, sub._ry)
W.MacMenu.close_all()
root.update()

# ---- 子菜单：左副屏靠左缘 → 翻到右侧 ----
m.popup(-1920, 200, anchor=(-1920, 200))
root.update()
m._open_sub(i_sub, m._rows()[i_sub][0])
root.update()
check("左副屏靠左缘：子菜单翻到父菜单右侧",
      sub._rx == m._rx + m._cv_w - 4 and sub._rx + sw_ <= 0,
      (sub._rx, m._rx, m._cv_w, sw_))
W.MacMenu.close_all()
root.update()

# ---- 三级子菜单：在父级基础上继续翻边 ----
sub2 = W.MacMenu(root, font=(W.UI_FONT, 10))
sub2.add_command(label="三级菜单项")
sub.add_cascade(label="更多", menu=sub2)
m.popup(3840 - w, 200, anchor=(3840 - w, 200))
root.update()
m._open_sub(i_sub, m._rows()[i_sub][0])
root.update()
i2 = [i for i, it in enumerate(sub._items) if it["kind"] == "cascade"][0]
sub._open_sub(i2, sub._rows()[i2][0])
root.update()
s2w, s2h, _ = sub2._metrics()
check("三级子菜单：同样完整在屏内",
      1920 <= sub2._rx and sub2._rx + s2w <= 3840 and sub2._ry + s2h <= 1040
      and sub2._ry >= 0, (sub2._rx, s2w, sub2._ry, s2h))
W.MacMenu.close_all()
root.update()

# ---- 三级子菜单：父级已向左翻边时，三级不能压住主菜单（v3.2 修复） ----
m3 = W.MacMenu(root, font=(W.UI_FONT, 10))
m3.add_command(label="新建稿纸")
m3.add_command(label="复制当前结果")
m3.add_separator()
sub3 = W.MacMenu(root, font=(W.UI_FONT, 10))
sub3b = W.MacMenu(root, font=(W.UI_FONT, 10))
sub3b.add_radiobutton(label="浅色 · 白皮带")
sub3b.add_radiobutton(label="深色 · 炭黑皮带")
sub3b.add_radiobutton(label="经典 · 棕皮带")
sub3.add_cascade(label="界面风格", menu=sub3b)
sub3.add_separator()
sub3.add_checkbutton(label="窗口置顶")
m3.add_cascade(label="外观", menu=sub3)
m3.popup(1920 - 260, 120, anchor=(1920 - 260, 120))
root.update()
i_c = [i for i, it in enumerate(m3._items) if it["kind"] == "cascade"][0]
m3._open_sub(i_c, m3._rows()[i_c][0])
root.update()
i_c2 = [i for i, it in enumerate(sub3._items) if it["kind"] == "cascade"][0]
sub3._open_sub(i_c2, sub3._rows()[i_c2][0])
root.update()
m3w, _, _ = m3._metrics()
s3w, _, _ = sub3._metrics()
s3bw, s3bh, _ = sub3b._metrics()

def _hit(rx, ry, rw, rh, qx, qy, qw, qh):
    return (qx < rx + rw - 4 and qx + qw > rx + 4
            and qy < ry + rh and qy + qh > ry)

check("三级子菜单：父级左翻后，三级不压住主菜单",
      not _hit(m3._rx, m3._ry, m3w, 200, sub3b._rx, sub3b._ry, s3bw, s3bh)
      and sub3b._rx >= 0 and sub3b._rx + s3bw <= 1920,
      (m3._rx, m3w, sub3._rx, s3w, sub3b._rx, s3bw))
check("三级子菜单：与二级菜单并排（只压 4px 边）",
      abs((sub3._rx) - (sub3b._rx + s3bw - 4)) <= 1 or abs(sub3b._rx - (sub3._rx + s3w - 4)) <= 1,
      (sub3._rx, s3w, sub3b._rx, s3bw))
W.MacMenu.close_all()
root.update()

root.destroy()
print("FAILS:", fails if fails else "none")
sys.stdout.flush()
os._exit(1 if fails else 0)
