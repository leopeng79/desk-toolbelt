# -*- coding: utf-8 -*-
"""Desk Toolbelt · 本地存储（SQLite，绿色便携）

数据默认放在 exe 同级 data 目录；不可写时退到 %LOCALAPPDATA%。

剪贴板历史的存储原则（v3.0）：
- 列表查询只取 `preview`（前 400 字），绝不把全文拉进内存；
- 超过 BIG_TEXT_BYTES 的大文本单独落盘到 `data/big-text/`，库里只存 `@file:` 引用；
- 图片只存文件 + 缩略图，库里存相对路径；
- 超过归档天数（默认 30 天）的非置顶记录，归档到 `data/clipboard-archive/*.txt` 后从库里移除，
  数据库始终维持在小体积，软件长期使用也不膨胀。

v3.2：数据子目录名改为英文（旧版中文目录启动时自动改名，库内相对路径同步迁移）。
"""
from i18n import tr as _T
import hashlib
import json
import os
import sqlite3
import threading
from datetime import datetime

APP_NAME = "Desk Toolbelt"

PREVIEW_LEN = 400                 # 列表预览保留字数
BIG_TEXT_BYTES = 64 * 1024        # 超过 64KB 的文本单独落盘
BIG_DIR = "big-text"
ARCHIVE_DIR = "clipboard-archive"
IMG_DIR = "clipboard-images"
# 旧版（≤ v3.1）用的中文数据子目录：启动时改名成英文并同步库内相对路径
LEGACY_DIRS = (("大文本", BIG_DIR), ("剪贴板归档", ARCHIVE_DIR),
               ("剪贴板图片", IMG_DIR))
LEGACY_IMG_PREFIX = "剪贴板图片/"
LEGACY_BIG_PREFIX = "@file:大文本/"

SCHEMA = """
CREATE TABLE IF NOT EXISTS sheets(
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL,
    title       TEXT,
    content     TEXT NOT NULL DEFAULT '',
    locked      INTEGER NOT NULL DEFAULT 0,
    picked      TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS clips(
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at  TEXT NOT NULL,
    content     TEXT NOT NULL,
    hash        TEXT NOT NULL UNIQUE,
    pinned      INTEGER NOT NULL DEFAULT 0,
    hits        INTEGER NOT NULL DEFAULT 1,
    kind        TEXT NOT NULL DEFAULT 'text',
    meta        TEXT NOT NULL DEFAULT '',
    preview     TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_clips_time ON clips(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_clips_pin  ON clips(pinned DESC);
CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT);
"""

DEFAULTS = {
    "topmost": "0",
    "monitor": "1",
    "max_clips": "3000",
    "close_to_tray": "1",
    "hotkey": "1",
    "keep_days": "0",
    "save_dir": "",          # 空 = 用程序目录下的 截图\
    "clip_span": "30",       # 剪贴板列表显示天数：7 / 30
    "click_paste": "1",      # 点击条目直接粘贴到上一个输入窗口
    "clip_archive_days": "30",   # 超过 N 天的非置顶记录归档后移出列表
}


def now_str():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def app_dir():
    import sys
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def data_dir():
    """绿色优先：程序目录/data；不可写则回退用户目录。"""
    cand = os.path.join(app_dir(), "data")
    try:
        os.makedirs(cand, exist_ok=True)
        probe = os.path.join(cand, ".w")
        with open(probe, "w", encoding="utf-8") as f:
            f.write("1")
        os.remove(probe)
        return cand
    except Exception:
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        cand = os.path.join(base, APP_NAME)
        os.makedirs(cand, exist_ok=True)
        return cand


def fmt_size(n):
    """字节数 → 人类可读。"""
    try:
        n = float(n or 0)
    except Exception:
        return "0 B"
    if n < 1024:
        return "%d B" % n
    kb = n / 1024.0
    if kb < 1024:
        return "%.0f KB" % kb if kb >= 10 else "%.1f KB" % kb
    mb = kb / 1024.0
    if mb < 1024:
        return "%.1f MB" % mb
    return "%.2f GB" % (mb / 1024.0)


def _preview_of(text):
    """预览：压缩连续空白，取前 PREVIEW_LEN 字。"""
    t = " ".join((text or "").split())
    return t[:PREVIEW_LEN]


def _dir_bytes(path):
    total = 0
    try:
        for root, _dirs, files in os.walk(path):
            for fn in files:
                try:
                    total += os.path.getsize(os.path.join(root, fn))
                except Exception:
                    pass
    except Exception:
        pass
    return total


class Store:
    def __init__(self, path=None):
        self.path = path or os.path.join(data_dir(), "data.db")
        self.dir = os.path.dirname(os.path.abspath(self.path))
        self._lock = threading.RLock()
        self.conn = sqlite3.connect(self.path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        try:
            self.conn.execute("PRAGMA synchronous=NORMAL")
        except Exception:
            pass
        with self._lock:
            self.conn.executescript(SCHEMA)
            self.conn.commit()
            self._migrate()
            self._migrate_dirs()
            for k, v in DEFAULTS.items():
                self.conn.execute(
                    "INSERT OR IGNORE INTO settings(k,v) VALUES(?,?)", (k, v))
            self.conn.commit()

    def _migrate_dirs(self):
        """旧版中文数据子目录 → 英文目录名，并同步 clips 里的相对路径。

        只在旧目录存在、新目录还不存在时改名；两边都在（用户自己建过）就不动，
        宁可留着旧文件也不覆盖。
        """
        for old, new in LEGACY_DIRS:
            op = os.path.join(self.dir, old)
            np = os.path.join(self.dir, new)
            if os.path.isdir(op) and not os.path.exists(np):
                try:
                    os.rename(op, np)
                except Exception:
                    pass
        # 旧归档文件名「剪贴板归档-2026-12.txt」也顺手改成新前缀
        arch = os.path.join(self.dir, ARCHIVE_DIR)
        try:
            for n in os.listdir(arch):
                if n.startswith("剪贴板归档-") and n.endswith(".txt"):
                    dst = os.path.join(arch, ARCHIVE_DIR + "-" + n[len("剪贴板归档-"):])
                    if not os.path.exists(dst):
                        os.rename(os.path.join(arch, n), dst)
        except Exception:
            pass
        with self._lock:
            rows = self.conn.execute(
                "SELECT id, content FROM clips "
                "WHERE content LIKE ? OR content LIKE ?",
                (LEGACY_IMG_PREFIX + "%", LEGACY_BIG_PREFIX + "%")).fetchall()
            for r in rows:
                c = r["content"] or ""
                if c.startswith(LEGACY_IMG_PREFIX):
                    c = IMG_DIR + "/" + c[len(LEGACY_IMG_PREFIX):]
                elif c.startswith(LEGACY_BIG_PREFIX):
                    c = "@file:" + BIG_DIR + "/" + c[len(LEGACY_BIG_PREFIX):]
                else:
                    continue
                self.conn.execute("UPDATE clips SET content=? WHERE id=?",
                                  (c, r["id"]))
            if rows:
                self.conn.commit()

    def _migrate(self):
        # 老库没有 sheets.picked（勾选行，逗号分隔的行号），补一列
        scols = {r[1] for r in self.conn.execute("PRAGMA table_info(sheets)")}
        if "picked" not in scols:
            self.conn.execute(
                "ALTER TABLE sheets ADD COLUMN picked TEXT NOT NULL DEFAULT ''")
        cols = {r[1] for r in self.conn.execute("PRAGMA table_info(clips)")}
        if "meta" not in cols:
            self.conn.execute("ALTER TABLE clips ADD COLUMN meta TEXT NOT NULL DEFAULT ''")
        if "kind" not in cols:
            self.conn.execute("ALTER TABLE clips ADD COLUMN kind TEXT NOT NULL DEFAULT 'text'")
        # 老库里 kind 可能是空串，统一补成 text，否则按类型筛选会漏
        self.conn.execute("UPDATE clips SET kind='text' WHERE kind IS NULL OR kind=''")
        # v3.0：preview 列（列表只读这一列，不拉全文）
        if "preview" not in cols:
            self.conn.execute(
                "ALTER TABLE clips ADD COLUMN preview TEXT NOT NULL DEFAULT ''")
            rows = self.conn.execute(
                "SELECT id, kind, content FROM clips WHERE preview=''").fetchall()
            for r in rows:
                if (r["kind"] or "text") == "text" and not r["content"].startswith("@file:"):
                    self.conn.execute("UPDATE clips SET preview=? WHERE id=?",
                                      (_preview_of(r["content"]), r["id"]))
        self.conn.commit()

    # ---------- 设置 ----------
    def get(self, key, default=None):
        with self._lock:
            row = self.conn.execute(
                "SELECT v FROM settings WHERE k=?", (key,)).fetchone()
        return row["v"] if row else (DEFAULTS.get(key, default))

    def get_int(self, key, default=0):
        try:
            return int(self.get(key, default))
        except Exception:
            return default

    def set(self, key, value):
        with self._lock:
            self.conn.execute(
                "INSERT INTO settings(k,v) VALUES(?,?) "
                "ON CONFLICT(k) DO UPDATE SET v=excluded.v", (key, str(value)))
            self.conn.commit()

    # ---------- 稿纸 ----------
    def sheets(self):
        with self._lock:
            rows = self.conn.execute(
                "SELECT * FROM sheets ORDER BY updated_at DESC, id DESC").fetchall()
        return [dict(r) for r in rows]

    def create_sheet(self, content=""):
        t = now_str()
        with self._lock:
            cur = self.conn.execute(
                "INSERT INTO sheets(created_at,updated_at,title,content) VALUES(?,?,?,?)",
                (t, t, t, content))
            self.conn.commit()
            return cur.lastrowid

    def update_sheet(self, sid, content=None, title=None, locked=None,
                     picked=None):
        sets, args = ["updated_at=?"], [now_str()]
        if content is not None:
            sets.append("content=?")
            args.append(content)
        if title is not None:
            sets.append("title=?")
            args.append(title)
        if locked is not None:
            sets.append("locked=?")
            args.append(1 if locked else 0)
        if picked is not None:
            sets.append("picked=?")
            args.append(picked)
        args.append(sid)
        with self._lock:
            self.conn.execute(
                "UPDATE sheets SET %s WHERE id=?" % ",".join(sets), args)
            self.conn.commit()

    def delete_sheet(self, sid):
        with self._lock:
            self.conn.execute("DELETE FROM sheets WHERE id=?", (sid,))
            self.conn.commit()

    def get_sheet(self, sid):
        with self._lock:
            row = self.conn.execute(
                "SELECT * FROM sheets WHERE id=?", (sid,)).fetchone()
        return dict(row) if row else None

    # ---------- 剪贴板：目录 ----------
    def archive_dir(self):
        d = os.path.join(self.dir, ARCHIVE_DIR)
        os.makedirs(d, exist_ok=True)
        return d

    # ---------- 剪贴板：写入 ----------
    @staticmethod
    def _hash(text):
        return hashlib.sha1(text.encode("utf-8", "ignore")).hexdigest()

    def _store_text(self, text, digest):
        """返回 (content, preview)：大文本落盘，库里只留引用。"""
        raw = text.encode("utf-8", "ignore")
        if len(raw) > BIG_TEXT_BYTES:
            rel = "%s/%s.txt" % (BIG_DIR, digest)
            full = os.path.join(self.dir, rel.replace("/", os.sep))
            try:
                os.makedirs(os.path.dirname(full), exist_ok=True)
                with open(full, "w", encoding="utf-8", errors="ignore") as f:
                    f.write(text)
                return "@file:" + rel, _preview_of(text)
            except Exception:
                pass                    # 落盘失败就退回整段入库，不丢数据
        return text, _preview_of(text)

    def add_clip(self, text, kind="text", meta="", digest=None):
        text = (text or "").strip("\x00")
        if not text or not text.strip():
            return None
        h = digest or self._hash(text)
        t = now_str()
        with self._lock:
            row = self.conn.execute(
                "SELECT id FROM clips WHERE hash=?", (h,)).fetchone()
            if row:
                self.conn.execute(
                    "UPDATE clips SET created_at=?, hits=hits+1 WHERE id=?",
                    (t, row["id"]))
                self.conn.commit()
                return row["id"]
            if kind == "text":
                content, preview = self._store_text(text, h)
                if not meta:
                    meta = self._text_meta(text)
            else:
                content, preview = text, ""
            cur = self.conn.execute(
                "INSERT INTO clips(created_at,content,hash,kind,meta,preview) "
                "VALUES(?,?,?,?,?,?)",
                (t, content, h, kind, meta, preview))
            self.conn.commit()
            cid = cur.lastrowid
        self._trim()
        return cid

    @staticmethod
    def _text_meta(text):
        raw = len(text.encode("utf-8", "ignore"))
        n = len(text)
        return _T("%s · %d 字") % (fmt_size(raw), n)

    def exists_hash(self, digest):
        with self._lock:
            row = self.conn.execute(
                "SELECT id FROM clips WHERE hash=?", (digest,)).fetchone()
        return row["id"] if row else None

    def bump(self, digest):
        with self._lock:
            self.conn.execute(
                "UPDATE clips SET created_at=?, hits=hits+1 WHERE hash=?",
                (now_str(), digest))
            self.conn.commit()

    def _trim(self):
        limit = self.get_int("max_clips", 3000)
        if limit <= 0:
            return
        rows = []
        with self._lock:
            n = self.conn.execute(
                "SELECT COUNT(*) c FROM clips WHERE pinned=0").fetchone()["c"]
            if n > limit:
                rows = self.conn.execute(
                    "SELECT id, kind, content FROM clips WHERE pinned=0 "
                    "ORDER BY created_at ASC LIMIT ?", (n - limit,)).fetchall()
                self.conn.execute(
                    "DELETE FROM clips WHERE pinned=0 AND id IN ("
                    "SELECT id FROM clips WHERE pinned=0 ORDER BY created_at ASC LIMIT ?)",
                    (n - limit,))
                self.conn.commit()
        for r in rows:
            self._remove_asset(r["kind"], r["content"])

    def _remove_asset(self, kind, content):
        """删记录时把对应的磁盘文件也清掉（图片 / 大文本）。"""
        if not content:
            return
        base = self.dir
        try:
            if kind == "image":
                full = os.path.join(base, content.replace("/", os.sep))
                for p in (full, full.rsplit(".", 1)[0] + "_t.png"):
                    if os.path.isfile(p):
                        os.remove(p)
            elif kind == "text" and content.startswith("@file:"):
                full = os.path.join(base, content[6:].replace("/", os.sep))
                if os.path.isfile(full):
                    os.remove(full)
        except Exception:
            pass

    # ---------- 剪贴板：查询（只读 preview，不拉全文） ----------
    # 文本记录不返回 content（大文本可能几百 KB）；图片/文件记录的 content 是短路径或
    # 路径 JSON，用 extra 列带回来，列表展示和定位文件都要用。
    _LIST_COLS = ("id, created_at, pinned, hits, kind, meta, preview, "
                  "CASE WHEN kind='text' THEN '' ELSE content END AS extra")

    def clips(self, query="", limit=400, kind=None, pinned_only=False, days=None):
        where, args = [], []
        if query:
            where.append("preview LIKE ?")
            args.append("%" + query + "%")
        if kind:
            where.append("kind = ?")
            args.append(kind)
        if pinned_only:
            where.append("pinned = 1")
        if days:
            where.append("created_at >= datetime('now','localtime','-%d day')" % int(days))
        sql = "SELECT " + self._LIST_COLS + " FROM clips"
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY pinned DESC, created_at DESC, id DESC LIMIT ?"
        args.append(limit)
        with self._lock:
            rows = self.conn.execute(sql, args).fetchall()
        return [dict(r) for r in rows]

    def clip_content(self, cid):
        """按 id 取全文（大文本自动从文件读回）。找不到返回 None。"""
        with self._lock:
            row = self.conn.execute(
                "SELECT kind, content FROM clips WHERE id=?", (cid,)).fetchone()
        if not row:
            return None
        content = row["content"] or ""
        if row["kind"] == "text" and content.startswith("@file:"):
            full = os.path.join(self.dir, content[6:].replace("/", os.sep))
            try:
                with open(full, "r", encoding="utf-8", errors="replace") as f:
                    return f.read()
            except Exception:
                return ""
        return content

    def kind_counts(self):
        """{text: n, image: n, files: n}，用于统计展示。"""
        with self._lock:
            rows = self.conn.execute(
                "SELECT kind, COUNT(*) FROM clips GROUP BY kind").fetchall()
        out = {"text": 0, "image": 0, "files": 0}
        for k, n in rows:
            out[k or "text"] = n
        return out

    def clip_stats(self):
        """总量 / 分类 / 占用空间（db + 图片 + 大文本 + 归档）。"""
        counts = self.kind_counts()
        with self._lock:
            total = sum(counts.values())
            pinned = self.conn.execute(
                "SELECT COUNT(*) c FROM clips WHERE pinned=1").fetchone()["c"]
            oldest = self.conn.execute(
                "SELECT MIN(created_at) m FROM clips").fetchone()["m"] or ""
        db_bytes = 0
        try:
            db_bytes = os.path.getsize(self.path)
        except Exception:
            pass
        media = (_dir_bytes(os.path.join(self.dir, IMG_DIR))
                 + _dir_bytes(os.path.join(self.dir, BIG_DIR)))
        arch = _dir_bytes(os.path.join(self.dir, ARCHIVE_DIR))
        return {
            "total": total,
            "pinned": pinned,
            "text": counts.get("text", 0),
            "image": counts.get("image", 0),
            "files": counts.get("files", 0),
            "oldest": oldest,
            "db_bytes": db_bytes,
            "media_bytes": media,
            "archive_bytes": arch,
            "bytes": db_bytes + media + arch,
        }

    def count_before(self, days):
        """N 天前的非置顶记录数（清理前告知用户）。"""
        if not days or days <= 0:
            return 0
        with self._lock:
            return self.conn.execute(
                "SELECT COUNT(*) c FROM clips WHERE pinned=0 AND created_at < "
                "datetime('now','localtime','-%d day')" % int(days)).fetchone()["c"]

    def set_pin(self, cid, pinned):
        with self._lock:
            self.conn.execute("UPDATE clips SET pinned=? WHERE id=?",
                              (1 if pinned else 0, cid))
            self.conn.commit()

    def delete_clip(self, cid):
        with self._lock:
            row = self.conn.execute(
                "SELECT kind, content FROM clips WHERE id=?", (cid,)).fetchone()
            self.conn.execute("DELETE FROM clips WHERE id=?", (cid,))
            self.conn.commit()
        if row:
            self._remove_asset(row["kind"], row["content"])

    def clear_clips(self):
        """清空全部非置顶记录，返回删除条数。"""
        with self._lock:
            rows = self.conn.execute(
                "SELECT kind, content FROM clips WHERE pinned=0").fetchall()
            self.conn.execute("DELETE FROM clips WHERE pinned=0")
            self.conn.commit()
        for r in rows:
            self._remove_asset(r["kind"], r["content"])
        return len(rows)

    def clip_count(self, kind=None):
        with self._lock:
            if kind:
                return self.conn.execute(
                    "SELECT COUNT(*) c FROM clips WHERE kind=?", (kind,)).fetchone()["c"]
            return self.conn.execute("SELECT COUNT(*) c FROM clips").fetchone()["c"]

    def clean_old(self, days):
        """删掉 N 天前的非置顶记录（0 = 不清理），连同磁盘文件。返回条数。"""
        if not days or days <= 0:
            return 0
        cut = "datetime('now', 'localtime', '-%d day')" % int(days)
        with self._lock:
            rows = self.conn.execute(
                "SELECT id, kind, content FROM clips WHERE pinned=0 "
                "AND created_at < " + cut).fetchall()
            if rows:
                self.conn.execute(
                    "DELETE FROM clips WHERE pinned=0 AND created_at < " + cut)
                self.conn.commit()
        for r in rows:
            self._remove_asset(r["kind"], r["content"])
        return len(rows)

    # ---------- 剪贴板：归档（超过 N 天的记录 → 文本文件） ----------
    def archive_old(self, days=30):
        """把超过 N 天的非置顶记录追加到 clipboard-archive/clipboard-archive-YYYY-MM.txt，
        再从库里移除。

        返回 (归档条数, 归档文件路径)。归档文件是纯文本，用户随时能用记事本翻看。
        """
        if not days or days <= 0:
            return 0, ""
        cut = "datetime('now', 'localtime', '-%d day')" % int(days)
        with self._lock:
            rows = self.conn.execute(
                "SELECT id, created_at, kind, content, meta FROM clips "
                "WHERE pinned=0 AND created_at < " + cut +
                " ORDER BY created_at ASC").fetchall()
        if not rows:
            return 0, ""
        months = {}
        for r in rows:
            mon = (r["created_at"] or "")[:7] or "unknown"
            months.setdefault(mon, []).append(r)
        arch = self.archive_dir()
        last_path = ""
        for mon, items in sorted(months.items()):
            path = os.path.join(arch, "%s-%s.txt" % (ARCHIVE_DIR, mon))
            last_path = path
            new_file = not os.path.exists(path)
            try:
                with open(path, "a", encoding="utf-8") as f:
                    if new_file:
                        f.write(_T("Desk Toolbelt 剪贴板历史归档（%s）") % mon + "\n")
                        f.write(_T("说明：超过归档天数的非置顶记录会按月份追加到这里。") + "\n\n")
                    for r in items:
                        f.write("===== %s =====\n" % r["created_at"])
                        kind = r["kind"] or "text"
                        content = r["content"] or ""
                        if kind == "text":
                            if content.startswith("@file:"):
                                full = os.path.join(
                                    self.dir, content[6:].replace("/", os.sep))
                                try:
                                    with open(full, "r", encoding="utf-8",
                                              errors="replace") as bf:
                                        content = bf.read()
                                except Exception:
                                    content = _T("（大文本文件已丢失）")
                            f.write(_T("[文字] ") + content + "\n\n")
                        elif kind == "image":
                            f.write(_T("[图片] ") + "%s  %s\n\n" % (content, r["meta"] or ""))
                        else:
                            try:
                                paths = json.loads(content)
                                content = "\n        ".join(str(p) for p in paths)
                            except Exception:
                                pass
                            f.write(_T("[文件] ") + "%s\n\n" % content)
            except Exception:
                continue                    # 这个月写不进去就先不删这些记录
            ids = [r["id"] for r in items]
            q = ",".join("?" * len(ids))
            with self._lock:
                self.conn.execute("DELETE FROM clips WHERE id IN (%s)" % q, ids)
                self.conn.commit()
            for r in items:
                self._remove_asset(r["kind"], r["content"])
        return len(rows), last_path

    def archive_files(self):
        """归档目录下已有的归档文件（按名字倒序）。"""
        d = os.path.join(self.dir, ARCHIVE_DIR)
        try:
            names = [n for n in os.listdir(d)
                     if n.lower().endswith(".txt") and not n.startswith(".")]
        except Exception:
            return []
        names.sort(reverse=True)
        return [os.path.join(d, n) for n in names]

    def close(self):
        try:
            with self._lock:
                self.conn.commit()
                self.conn.close()
        except Exception:
            pass
