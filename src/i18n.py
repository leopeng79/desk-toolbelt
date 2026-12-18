# -*- coding: utf-8 -*-
"""多语言（i18n）引擎。

- 源语言为简体中文：代码里 `_T("中文")` 的原文就是 key；
- `tr(text, *args)` 按当前语言查表：当前语言 → 英文 → 原文（逐级回退）；
- 语言列表按各语言本地名称首字母排序（去重音、不分大小写）；
- 默认「跟随系统」：用 GetUserDefaultUILanguage 的 LANGID 判断，映射不到时用英文；
- 各语言词条放在 langs/ 包下（zh_hant 由 zhconv 离线生成后静态保存，运行时不依赖第三方库）。
"""
import unicodedata

# (代码, 本地名称)
_LANG_DEFS = [
    ("zh-Hans", "简体中文"),
    ("zh-Hant", "繁體中文"),
    ("en", "English"),
    ("de", "Deutsch"),
    ("fr", "Français"),
    ("es", "Español"),
    ("pt", "Português"),
    ("ja", "日本語"),
    ("ko", "한국어"),
    ("th", "ไทย"),
    ("ms", "Bahasa Melayu"),
    ("fil", "Filipino"),
    ("id", "Bahasa Indonesia"),
    ("vi", "Tiếng Việt"),
]

SRC_LANG = "zh-Hans"
AUTO = "auto"


def _sort_key(item):
    name = item[1]
    s = unicodedata.normalize("NFKD", name)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.replace("đ", "d").replace("Đ", "D").casefold()
    return s


# 按本地名称首字母排序后的语言列表
LANGS = sorted(_LANG_DEFS, key=_sort_key)
CODES = [c for c, _n in LANGS]
NAMES = dict(_LANG_DEFS)

# 界面字体候选（按语言）：第一项是首选，其余依次回退
_FONT_CANDS = {
    "zh-Hans": ["Noto Sans SC", "PingFang SC", "Microsoft YaHei UI",
                "Microsoft YaHei", "Segoe UI"],
    "zh-Hant": ["Noto Sans TC", "PingFang TC", "Microsoft JhengHei UI",
                "Microsoft JhengHei", "Microsoft YaHei UI", "Segoe UI"],
    "ja": ["Noto Sans JP", "Yu Gothic UI", "Meiryo UI", "Meiryo",
           "MS UI Gothic", "Segoe UI"],
    "ko": ["Noto Sans KR", "Malgun Gothic", "Segoe UI"],
    "th": ["Noto Sans Thai", "Leelawadee UI", "Leelawadee", "Tahoma",
           "Segoe UI"],
}
_LATIN_CANDS = ["Segoe UI", "Noto Sans", "Arial", "Tahoma"]


def font_candidates(code=None):
    code = code or _CUR
    if code in _FONT_CANDS:
        return list(_FONT_CANDS[code])
    return list(_LATIN_CANDS)


# ---------------- 词条表 ----------------
_TABLES = {}
_EN = {}
_LOADED = [False]


def _load_tables():
    if _LOADED[0]:
        return
    _LOADED[0] = True
    try:
        from langs import (de, en, es, fil, fr, id, ja, ko, ms, pt, th,
                           vi, zh_hant)
    except Exception:
        return
    for mod in (en, zh_hant, de, fr, es, pt, ja, ko, th, ms, fil, id, vi):
        table = getattr(mod, "TABLE", None)
        if table:
            _TABLES[mod.CODE] = table
    _EN.clear()
    _EN.update(_TABLES.get("en", {}))



def available():
    """返回 [(code, native_name), ...]，按本地名称首字母排序。"""
    _load_tables()
    return list(LANGS)


# ---------------- 系统语言检测 ----------------
# 主语言 ID（LANGID & 0x3FF）→ 语言代码
_PRIMARY = {
    0x04: "zh-Hans",   # 中文：再按子语言分简繁
    0x09: "en",        # 英语
    0x07: "de",        # 德语
    0x0C: "fr",        # 法语
    0x0A: "es",        # 西班牙语
    0x16: "pt",        # 葡萄牙语（欧/巴）
    0x11: "ja",        # 日语
    0x12: "ko",        # 韩语
    0x1E: "th",        # 泰语
    0x3E: "ms",        # 马来语
    0x64: "fil",       # 菲律宾语
    0x21: "id",        # 印尼语
    0x2A: "vi",        # 越南语
}
# 中文子语言：1=台湾(繁) 3=香港(繁) 5=澳门(繁)；2=大陆、4=新加坡为简体
_ZH_TRAD_SUB = (1, 3, 5)


def lang_from_langid(langid):
    langid = int(langid or 0)
    primary = langid & 0x3FF
    sub = (langid >> 10) & 0x3F
    if primary == 0x04:
        return "zh-Hant" if sub in _ZH_TRAD_SUB else "zh-Hans"
    code = _PRIMARY.get(primary)
    return code if code in CODES else "en"


def detect_system_lang():
    try:
        import winapi
        return lang_from_langid(winapi.system_langid())
    except Exception:
        return "en"


# ---------------- 当前语言 ----------------
_PREF = [AUTO]
_CUR = [SRC_LANG]


def resolve(pref):
    if pref in (None, "", AUTO) or pref not in CODES:
        return detect_system_lang()
    return pref


def set_preference(pref):
    """设置语言偏好（'auto' 或语言代码），返回实际生效的语言代码。"""
    _load_tables()
    if pref not in CODES:
        pref = AUTO
    _PREF[0] = pref
    _CUR[0] = resolve(pref)
    return _CUR[0]


def preference():
    return _PREF[0]


def current():
    return _CUR[0]


def tr(text, *args):
    """翻译一段界面文本；给了 args 时顺便做 % 格式化。"""
    if not isinstance(text, str):
        return text
    cur = _CUR[0]
    if cur != SRC_LANG:
        if not _LOADED[0]:
            _load_tables()
        table = _TABLES.get(cur)
        out = table.get(text) if table else None
        if out is None and cur != "en":
            out = _EN.get(text)
        if out is not None:
            text = out
    if args:
        try:
            return text % args
        except Exception:
            return text
    return text
