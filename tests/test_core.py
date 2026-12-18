# -*- coding: utf-8 -*-
"""Core tests that need no window: calc engine, unit converter, i18n tables, store migration."""
import os
import shutil
import sqlite3
import sys
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "src")
sys.path.insert(0, SRC)

import i18n                      # noqa: E402
import store as storemod         # noqa: E402
import units                     # noqa: E402
from calc_engine import process_lines   # noqa: E402

OK, FAILS = [], []


def check(name, cond, detail=""):
    if cond:
        OK.append(name)
        print("  OK   " + name)
    else:
        FAILS.append(name)
        print("  FAIL " + name + ("  -> " + str(detail) if detail else ""))


# ---------------------------------------------------------------- 计算引擎
CASES = [
    ("1+2*3", "7"),
    ("(1+2)*3", "9"),
    ("2^10", "1,024"),
    ("10/4", "2.5"),
    ("100*(1+5%)", "105"),
    ("1,200+300", "1,500"),
    ("1万*3", "30,000"),
    ("a = 8", "8"),
    ("sum(1,2,3,4)", "10"),
    ("avg(10,20,30)", "20"),
    ("max(3,9,5)", "9"),
    ("round(3.14159,2)", "3.14"),
    ("sqrt(16)", "4"),
    ("１２＋３", "15"),          # full-width digits
    ("2×3", "6"),
    ("12*3 =", "36"),
    ("3/0", None),
    ("1+", None),
    ("unknown_var*2", None),
    ("foo(1)", None),
    ("// comment", None),
]
for src, expect in CASES:
    res, _total, _names, _cnt = process_lines([src])
    r = res[0]
    good = r.kind in ("error", "comment") if expect is None else r.text == expect
    check("calc: %s" % src, good, "%s (%s)" % (r.text, r.kind))

res, total, _names, _cnt = process_lines(["1+1", "2*3"])
check("calc: per-line results", [r.text for r in res] == ["2", "6"])
check("calc: total", total == 8, total)
res, total, _names, _cnt = process_lines(["price = 100", "price * 1.1", "ans + 5"])
check("calc: variables and ans", [r.text for r in res] == ["100", "110", "115"],
      [r.text for r in res])

# ---------------------------------------------------------------- 单位换算
length = units.by_key("length")
vals = units.convert(length, 0, 1.0)        # first unit is declared as the base (m)
check("units: 12 categories", len(units.CATEGORIES) == 12, len(units.CATEGORIES))
check("units: length base round trip", abs(vals[0] - 1.0) < 1e-9, vals[0])
temp = units.TEMPERATURE
c_to_f = units.convert(temp, 0, 100.0)
check("units: 100 °C -> 212 °F", abs(c_to_f[1] - 212.0) < 1e-6, c_to_f)
check("units: 100 °C -> 373.15 K", abs(c_to_f[2] - 373.15) < 1e-6, c_to_f)
check("units: parse_number('1,200')", units.parse_number("1,200")[0] == 1200.0)
check("units: parse_number('10*2.5')", units.parse_number("10*2.5")[0] == 25.0)
check("units: fmt_value", units.fmt_value(1234.5678) == "1234.5678", units.fmt_value(1234.5678))

# ---------------------------------------------------------------- 多语言
i18n._load_tables()
codes = [c for c, _n in i18n.LANGS]
check("i18n: 14 languages", len(codes) == 14, codes)
en = i18n._TABLES.get("en", {})
zh_hant = i18n._TABLES.get("zh-Hant", {})
check("i18n: English table is full baseline", len(en) >= 500, len(en))
check("i18n: Traditional Chinese complete", len(zh_hant) == len(en),
      (len(zh_hant), len(en)))
bad = [k for k, v in en.items() if not isinstance(v, str) or not v.strip()]
check("i18n: English values non-empty", not bad, bad[:5])
empty = [c for c in codes if c not in ("en", "zh-Hans")
         and not i18n._TABLES.get(c if c != "zh-Hant" else "zh-Hant")]
check("i18n: every language has a table", not empty, empty)

i18n.set_preference("en")
check("i18n: en counter (pads)", i18n.tr("%d 张稿纸") % 3 == "Pads: 3", i18n.tr("%d 张稿纸"))
check("i18n: en counter (screenshots)", i18n.tr("%d 张截图") % 2 == "Screenshots: 2")
cjk = [u.title for c in units.CATEGORIES for u in c.units
       if any("\u4e00" <= ch <= "\u9fff" for ch in u.title)]
check("i18n: no Chinese unit titles in English", not cjk, cjk[:5])
i18n.set_preference("zh-Hant")
check("i18n: zh-Hant counter", i18n.tr("%d 张稿纸") % 3 == "3 張稿紙", i18n.tr("%d 张稿纸"))
i18n.set_preference("zh-Hans")
check("i18n: zh-Hans counter", i18n.tr("%d 张稿纸") % 3 == "3 张稿纸", i18n.tr("%d 张稿纸"))
check("i18n: fallback to source text", i18n.tr("不存在的词条XYZ") == "不存在的词条XYZ")
i18n.set_preference("auto")

# ---------------------------------------------------------------- 数据目录迁移（v3.1 -> v3.2）
tmp = tempfile.mkdtemp(prefix="dt_core_")
data = os.path.join(tmp, "data")
os.makedirs(os.path.join(data, "剪贴板图片"))
os.makedirs(os.path.join(data, "大文本"))
os.makedirs(os.path.join(data, "剪贴板归档"))
open(os.path.join(data, "剪贴板图片", "p1.png"), "wb").write(b"img")
open(os.path.join(data, "剪贴板图片", "p1_t.png"), "wb").write(b"th")
open(os.path.join(data, "大文本", "abc.txt"), "w", encoding="utf-8").write("BIGTEXT")
open(os.path.join(data, "剪贴板归档", "剪贴板归档-2026-11.txt"), "w",
     encoding="utf-8").write("old archive")

db = os.path.join(data, "data.db")
conn = sqlite3.connect(db)
conn.executescript(storemod.SCHEMA)
conn.execute("INSERT INTO clips(created_at,content,hash,pinned,hits,kind,meta,preview) "
             "VALUES('2026-11-01 10:00:00','剪贴板图片/p1.png','h1',0,1,'image','10×10','')")
conn.execute("INSERT INTO clips(created_at,content,hash,pinned,hits,kind,meta,preview) "
             "VALUES('2026-11-01 10:00:00','@file:大文本/abc.txt','h2',0,1,'text','','BIG')")
conn.commit()
conn.close()

s = storemod.Store(db)
check("migrate: 剪贴板图片 -> clipboard-images",
      os.path.isdir(os.path.join(data, "clipboard-images"))
      and not os.path.exists(os.path.join(data, "剪贴板图片")))
check("migrate: 大文本 -> big-text",
      os.path.isdir(os.path.join(data, "big-text"))
      and not os.path.exists(os.path.join(data, "大文本")))
check("migrate: 剪贴板归档 -> clipboard-archive",
      os.path.isdir(os.path.join(data, "clipboard-archive"))
      and not os.path.exists(os.path.join(data, "剪贴板归档")))
check("migrate: archive file renamed",
      os.path.isfile(os.path.join(data, "clipboard-archive",
                                  "clipboard-archive-2026-11.txt")))
rows = {r["hash"]: r["content"] for r in s.conn.execute("SELECT hash, content FROM clips")}
check("migrate: image path", rows["h1"] == "clipboard-images/p1.png", rows["h1"])
check("migrate: big-text path", rows["h2"] == "@file:big-text/abc.txt", rows["h2"])
check("migrate: big text readable", s.clip_content(2) == "BIGTEXT", s.clip_content(2))
s.close()
s2 = storemod.Store(db)
check("migrate: idempotent reopen", s2.clip_content(2) == "BIGTEXT")
s2.close()
shutil.rmtree(tmp, ignore_errors=True)

print("\n==== %d passed / %d failed ====" % (len(OK), len(FAILS)))
sys.exit(1 if FAILS else 0)
