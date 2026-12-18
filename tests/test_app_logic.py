# -*- coding: utf-8 -*-
"""应用逻辑自测：保存 / 结果列 / 锁定 / 剪贴板点击 / 搜索 / 置顶。窗口隐藏在屏幕外。"""
import os
import shutil
import sys
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import tempfile
import tkinter as tk

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, HERE)                 # dev_quiet.py

import dev_quiet           # noqa: E402
import winapi              # noqa: E402
winapi.system_langid = lambda: 0x0804   # 固定简体中文界面，断言与 CI 机器系统语言无关
import app as A            # noqa: E402
from store import Store    # noqa: E402

ok, fail = 0, 0


def check(name, cond, extra=""):
    global ok, fail
    if cond:
        ok += 1
        print("PASS", name)
    else:
        fail += 1
        print("FAIL", name, extra)


def main():
    tmp = tempfile.mkdtemp(prefix="dt_logic_")
    db = os.path.join(tmp, "t.db")
    s = Store(db)
    s.set("close_to_tray", 0)
    s.set("hotkey", 0)
    s.set("monitor", 0)
    s.close()

    A.Store = lambda *a, **k: Store(db)
    A.data_dir = lambda: tmp

    root = tk.Tk()
    dev_quiet.offscreen(root)
    root.withdraw()
    app = A.App(root)
    root.update()

    # 1 保存
    sid1 = app.current_sheet
    app.txt_in.delete("1.0", "end")
    app.txt_in.insert("1.0", "1+1\n2*3")
    app._set_dirty(True)
    app._compute()
    app._save_now()
    got = app.store.get_sheet(sid1)["content"]
    check("自动保存内容落库", got == "1+1\n2*3", repr(got))

    # 2 结果列
    res = [l.rstrip() for l in app.txt_res.get("1.0", "end-1c").split("\n")]
    check("逐行结果正确", res[:2] == ["= 2", "= 6"], repr(res))

    # 3 新建 + 切回
    app._new_sheet()
    sid2 = app.current_sheet
    check("新稿纸独立", sid2 != sid1)
    app.txt_in.insert("1.0", "9*9")
    app._set_dirty(True)
    app._save_now()
    app._select_sheet(sid1)
    check("切回旧稿纸内容恢复",
          app.txt_in.get("1.0", "end-1c") == "1+1\n2*3",
          repr(app.txt_in.get("1.0", "end-1c")))

    # 4 锁定
    app._toggle_lock()
    check("锁定后只读", str(app.txt_in.cget("state")) == "disabled")
    app._toggle_lock()
    check("解锁后可编辑", str(app.txt_in.cget("state")) == "normal")

    # 5 复制剪贴板条目（v3.0 起列表不带全文，_copy_clip 按 id 从库里取）
    app.store.add_clip("HELLO-CLIP")
    app._copy_clip(app.store.clips("HELLO-CLIP", 5)[0])
    root.update()
    check("点击条目写回剪贴板", winapi.get_clipboard_text() == "HELLO-CLIP")

    # 6 搜索
    app.store.add_clip("苹果 12 个")
    app.store.add_clip("香蕉 30 根")
    app._clip_query = "香蕉"
    app._refresh_clips()
    names = [it["preview"] for it in app.clip_list.items()]
    check("搜索过滤生效", names == ["香蕉 30 根"], repr(names))
    app._clip_query = ""

    # 7 置顶排序
    first = app.store.clips("", 5)[0]
    app.store.set_pin(first["id"], True)
    app.store.add_clip("最新一条")
    check("置顶条目排在最前", app.store.clips("", 5)[0]["preview"] == first["preview"])

    # 8 导出文本
    app._select_sheet(sid1)
    app._compute()
    check("合计统计正确", app.lbl_total.cget("text") == "8", app.lbl_total.cget("text"))

    app.quit(hard=False)
    shutil.rmtree(tmp, ignore_errors=True)
    print("\n结果：%d 通过 / %d 失败" % (ok, fail))
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
