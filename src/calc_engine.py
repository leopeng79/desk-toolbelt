# -*- coding: utf-8 -*-
"""
计算稿纸 · 表达式引擎
每行一个算式，实时求值；支持变量、上一行结果、合计、常用函数、注释。
安全实现：不使用 eval()，而是 ast 白名单求值。
"""
from i18n import tr as _T
import ast
import calendar
import datetime
import math
import re

__all__ = ["CalcError", "process_lines", "fmt_num", "LineResult", "try_date"]


class CalcError(Exception):
    pass


# ---------- 文本归一化 ----------

_FULLWIDTH = str.maketrans({
    "０": "0", "１": "1", "２": "2", "３": "3", "４": "4",
    "５": "5", "６": "6", "７": "7", "８": "8", "９": "9",
    "．": ".", "，": ",", "（": "(", "）": ")", "＋": "+",
    "－": "-", "＊": "*", "／": "/", "％": "%", "＝": "=",
    "　": " ", "。": ".", "：": ":",
})

_CURRENCY_RE = re.compile(r"[¥￥$€£]")
_WORD_CLEAN = [
    ("人民币", ""), ("美元", ""), ("万元", "*10000"), ("元", ""),
    ("RMB", ""), ("rmb", ""), ("CNY", ""), ("cny", ""),
    ("USD", ""), ("usd", ""),
]
_THOUSANDS_RE = re.compile(r"(?<=\d),(?=\d{3}(?!\d))")
_UNIT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(万|千|百)")
_UNIT_MULT = {"万": 10000, "千": 1000, "百": 100}
_PERCENT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%")
_ASSIGN_RE = re.compile(r"^([A-Za-z_\u4e00-\u9fa5][\w\u4e00-\u9fa5]{0,30})\s*=(?!=)\s*(.*)$")


def _normalize(s: str) -> str:
    s = s.translate(_FULLWIDTH)
    for a, b in _WORD_CLEAN:
        s = s.replace(a, b)
    s = s.replace("×", "*").replace("÷", "/").replace("−", "-").replace("—", "-")
    s = _CURRENCY_RE.sub("", s)
    s = _THOUSANDS_RE.sub("", s)
    # 1万 → (1*10000)
    s = _UNIT_RE.sub(lambda m: "(%s*%d)" % (m.group(1), _UNIT_MULT[m.group(2)]), s)
    s = s.replace("**", "^")
    s = s.replace("^", "**")
    s = _PERCENT_RE.sub(r"(\1/100)", s)
    s = s.rstrip()
    while s.endswith("="):
        s = s[:-1].rstrip()
    return s


# ---------- 日期运算 ----------

_WEEK = "一二三四五六日"
_DATE_TOKEN = r"(?:今天|昨天|明天|前天|后天|\d{4}[-/]\d{1,2}[-/]\d{1,2})"
_DATE_ADD_RE = re.compile(
    r"^\s*(" + _DATE_TOKEN + r")\s*([+\-])\s*(\d+)\s*(天|日|周|星期|个月|月|年)\s*$")
_DATE_DIFF_RE = re.compile(
    r"^\s*(\d{4}[-/]\d{1,2}[-/]\d{1,2})\s*-\s*(\d{4}[-/]\d{1,2}[-/]\d{1,2})\s*$")
_DATE_ONLY_RE = re.compile(r"^\s*(" + _DATE_TOKEN + r")\s*$")


def _parse_date(tok):
    today = datetime.date.today()
    tok = tok.strip()
    fixed = {"今天": 0, "昨天": -1, "明天": 1, "前天": -2, "后天": 2}
    if tok in fixed:
        return today + datetime.timedelta(days=fixed[tok])
    y, m, d = tok.replace("/", "-").split("-")
    return datetime.date(int(y), int(m), int(d))


def _add_months(d, n):
    y = d.year + (d.month - 1 + n) // 12
    m = (d.month - 1 + n) % 12 + 1
    return datetime.date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def _fmt_date(d):
    return "%d-%02d-%02d 周%s" % (d.year, d.month, d.day, _WEEK[d.weekday()])


def try_date(expr):
    """识别日期算式；命中返回显示文本，否则返回 None。"""
    s = expr.strip()
    if not s:
        return None
    m = _DATE_DIFF_RE.match(s)
    if m:
        try:
            d1 = _parse_date(m.group(1))
            d2 = _parse_date(m.group(2))
        except Exception:
            return None
        return "%d 天" % abs((d1 - d2).days)
    m = _DATE_ADD_RE.match(s)
    if m:
        try:
            base = _parse_date(m.group(1))
            n = int(m.group(3))
            unit = m.group(4)
            if m.group(2) == "-":
                n = -n
            if unit in ("天", "日"):
                out = base + datetime.timedelta(days=n)
            elif unit in ("周", "星期"):
                out = base + datetime.timedelta(weeks=n)
            elif unit in ("个月", "月"):
                out = _add_months(base, n)
            else:
                out = _add_months(base, n * 12)
        except Exception:
            return None
        return _fmt_date(out)
    m = _DATE_ONLY_RE.match(s)
    if m:
        try:
            return _fmt_date(_parse_date(m.group(1)))
        except Exception:
            return None
    return None


# ---------- 函数库 ----------

def _f_sum(args):
    return sum(args)


def _f_avg(args):
    if not args:
        raise CalcError(_T("avg 需要参数"))
    return sum(args) / len(args)


def _f_round(args):
    if len(args) == 1:
        return round(args[0])
    if len(args) == 2:
        return round(args[0], int(args[1]))
    raise CalcError(_T("round 参数不对"))


FUNCS = {
    "sum": _f_sum,
    "avg": _f_avg,
    "mean": _f_avg,
    "min": lambda a: min(a),
    "max": lambda a: max(a),
    "abs": lambda a: abs(a[0]),
    "round": _f_round,
    "sqrt": lambda a: math.sqrt(a[0]),
    "pow": lambda a: pow(a[0], a[1]),
    "floor": lambda a: math.floor(a[0]),
    "ceil": lambda a: math.ceil(a[0]),
    "int": lambda a: int(a[0]),
    "float": lambda a: float(a[0]),
    "ln": lambda a: math.log(a[0]),
    "log": lambda a: math.log10(a[0]),
    "exp": lambda a: math.exp(a[0]),
}


# ---------- 求值 ----------

def _eval_node(node, names, depth=0):
    if depth > 40:
        raise CalcError(_T("嵌套过深"))
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool):
            raise CalcError(_T("不支持布尔值"))
        if isinstance(node.value, (int, float)):
            return node.value
        raise CalcError(_T("不支持的常量"))
    if isinstance(node, ast.BinOp):
        left = _eval_node(node.left, names, depth + 1)
        right = _eval_node(node.right, names, depth + 1)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            if right == 0:
                raise CalcError(_T("除数为 0"))
            return left / right
        if isinstance(node.op, ast.FloorDiv):
            if right == 0:
                raise CalcError(_T("除数为 0"))
            return left // right
        if isinstance(node.op, ast.Mod):
            if right == 0:
                raise CalcError(_T("除数为 0"))
            return left % right
        if isinstance(node.op, ast.Pow):
            try:
                return left ** right
            except (OverflowError, ValueError):
                raise CalcError(_T("幂运算溢出"))
        raise CalcError(_T("不支持的运算符"))
    if isinstance(node, ast.UnaryOp):
        v = _eval_node(node.operand, names, depth + 1)
        if isinstance(node.op, ast.USub):
            return -v
        if isinstance(node.op, ast.UAdd):
            return +v
        raise CalcError(_T("不支持的一元运算"))
    if isinstance(node, ast.Name):
        key = node.id
        if key in names:
            return names[key]
        raise CalcError(_T("未定义的变量 %s") % key)
    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name):
            raise CalcError(_T("函数名无效"))
        fname = node.func.id
        if fname not in FUNCS:
            raise CalcError(_T("不支持的函数 %s") % fname)
        if node.keywords:
            raise CalcError(_T("函数不支持关键字参数"))
        args = [_eval_node(a, names, depth + 1) for a in node.args]
        try:
            out = FUNCS[fname](args)
        except CalcError:
            raise
        except ZeroDivisionError:
            raise CalcError(_T("除数为 0"))
        except (ValueError, TypeError, OverflowError):
            raise CalcError(_T("%s 参数不合法") % fname)
        if isinstance(out, (int, float)):
            return out
        raise CalcError(_T("%s 计算结果无效") % fname)
    if isinstance(node, ast.Tuple):
        raise CalcError(_T("语法错误"))
    raise CalcError(_T("不支持的写法"))


def evaluate(expr: str, names: dict):
    expr = expr.strip()
    if not expr:
        raise CalcError(_T("空"))
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError:
        raise CalcError(_T("语法错误"))
    try:
        val = _eval_node(tree.body, names)
    except CalcError:
        raise
    except RecursionError:
        raise CalcError(_T("嵌套过深"))
    except Exception:
        raise CalcError(_T("无法计算"))
    if isinstance(val, complex):
        raise CalcError(_T("结果为复数"))
    if isinstance(val, float):
        if val != val:
            raise CalcError(_T("结果无效"))
        if val in (float("inf"), float("-inf")):
            raise CalcError(_T("数值溢出"))
    return val


# ---------- 数字格式化 ----------

def fmt_num(v):
    if isinstance(v, bool):
        return str(int(v))
    if isinstance(v, int):
        return "{:,}".format(v)
    if isinstance(v, float):
        if v.is_integer() and abs(v) < 1e15:
            return "{:,}".format(int(v))
        if abs(v) >= 1e15 or (0 < abs(v) < 1e-6):
            return "{:.6e}".format(v)
        s = "{:.8g}".format(v)          # 8 位有效数字，够看且不啰嗦
        if "e" in s or "E" in s:
            return s
        neg = s.startswith("-")
        if neg:
            s = s[1:]
        if "." in s:
            ip, fp = s.split(".")
        else:
            ip, fp = s, ""
        try:
            ip = "{:,}".format(int(ip))
        except Exception:
            pass
        out = ip + ("." + fp if fp else "")
        return ("-" if neg else "") + out
    return str(v)


# ---------- 逐行处理 ----------

class LineResult:
    __slots__ = ("kind", "text", "value", "name")

    def __init__(self, kind="empty", text="", value=None, name=None):
        self.kind = kind      # empty / comment / date / value / assign / error
        self.text = text      # 右侧显示文本
        self.value = value
        self.name = name

    def __repr__(self):
        return "<%s %s>" % (self.kind, self.text)


def process_lines(lines, extra_names=None, picked=None):
    """逐行求值，返回 (results, total, names, count)。

    picked 是 1 起始的行号集合；给了它就只把勾选行累加进 total，
    其余行照常求值、照常显示结果，只是不进合计。None = 全部计入。
    """
    names = {}
    if extra_names:
        names.update(extra_names)
    results = []
    total = 0.0
    last = None
    count = 0

    for lineno, raw in enumerate(lines, start=1):
        s = raw.strip()
        if not s:
            results.append(LineResult("empty"))
            continue
        if s.startswith("//") or s.startswith("#"):
            results.append(LineResult("comment", "注释"))
            continue
        take = picked is None or lineno in picked

        m = _ASSIGN_RE.match(s)
        assign_name = None
        expr_raw = s
        if m:
            assign_name = m.group(1)
            expr_raw = m.group(2)

        if assign_name is None:
            dtext = try_date(expr_raw)
            if dtext:
                results.append(LineResult("date", dtext))
                continue

        names["ans"] = last if last is not None else 0
        names["sum"] = total
        names["total"] = total
        names["合计"] = total

        expr = _normalize(expr_raw)

        # 单独一行写「合计 / sum / total」时，显示本行之前所有结果的合计
        if assign_name is None and expr.strip() in ("sum", "total", "合计", "总计"):
            results.append(LineResult("value", fmt_num(total), total))
            continue

        try:
            val = evaluate(expr, names)
        except CalcError as e:
            results.append(LineResult("error", str(e), None, assign_name))
            continue

        if assign_name:
            names[assign_name] = val
            results.append(LineResult("assign", fmt_num(val), val, assign_name))
        else:
            last = val
            count += 1
            if take:
                total += val
            results.append(LineResult("value", fmt_num(val), val))

    return results, total, names, count


# ---------- 勾选行的行号维护 ----------

def encode_picked(picked):
    """{3,1} -> "1,3"；存库用。"""
    return ",".join(str(i) for i in sorted(picked or ()))


def decode_picked(text):
    """"1,3" -> {1,3}；坏数据一律当没勾。"""
    out = set()
    for part in str(text or "").replace(" ", "").split(","):
        if part.isdigit() and int(part) > 0:
            out.add(int(part))
    return out


def remap_picked(picked, old_lines, new_lines):
    """行号在编辑后怎么平移。

    勾选是按行号记的，在中间插一行/删一行，后面的行号就全错位了。
    这里用「从头比、从尾比」找出被改动的那一段：改动段之前的行号不动，
    之后的行号整体平移 delta，落在改动段里的行尽量按原文内容找回。
    """
    if not picked:
        return set()
    n_old, n_new = len(old_lines), len(new_lines)
    if n_old == n_new:
        return {p for p in picked if p <= n_new}

    head = 0
    while head < min(n_old, n_new) and old_lines[head] == new_lines[head]:
        head += 1
    tail = 0
    while (tail < min(n_old, n_new) - head
           and old_lines[n_old - 1 - tail] == new_lines[n_new - 1 - tail]):
        tail += 1

    delta = n_new - n_old
    # old[head : n_old-tail] 被换成了 new[head : n_new-tail]
    pool = {}
    for j in range(head, n_new - tail):
        pool.setdefault(new_lines[j], []).append(j + 1)

    out = set()
    for p in picked:
        i = p - 1
        if i < head:                      # 改动段之前：原地不动
            out.add(p)
        elif i >= n_old - tail:           # 改动段之后：整体平移
            np_ = p + delta
            if 1 <= np_ <= n_new:
                out.add(np_)
        else:                             # 落在改动段里：按原文内容找回来
            slots = pool.get(old_lines[i])
            if slots:
                out.add(slots.pop(0))
    return out

