# -*- coding: utf-8 -*-
"""
单位换算数据与引擎（纯逻辑，不依赖 tkinter）

设计：每个类目选一个「基准单位」，其余单位只存「到基准的因子」。
- 线性单位：value * factor = base，base / factor = value
- 仿射单位（温度）：用 to_base / from_base 两个函数
这样新增单位只需加一行数据，不用写任何换算代码。
"""
from i18n import tr as _T
import math

__all__ = ["Unit", "Category", "CATEGORIES", "by_key", "fmt_value", "parse_number"]


class Unit:
    """一个单位。线性单位只给 factor；仿射单位（如温度）给两个函数。"""
    __slots__ = ("label", "symbol", "factor", "common", "_to", "_from")

    def __init__(self, label, symbol, factor=1.0, common=False,
                 to_base=None, from_base=None):
        self.label = label
        self.symbol = symbol
        self.factor = factor
        self.common = common
        self._to = to_base
        self._from = from_base

    @property
    def title(self):
        s = "%s %s" % (self.label, self.symbol) if self.symbol else self.label
        return _T(s)

    def to_base(self, v):
        return self._to(v) if self._to else v * self.factor

    def from_base(self, b):
        return self._from(b) if self._from else b / self.factor


class Category:
    """一个换算类目。"""
    __slots__ = ("key", "name", "icon", "base_label", "units", "note")

    def __init__(self, key, name, base_label, units, icon="", note=""):
        self.key = key
        self.name = name
        self.base_label = base_label
        self.units = units
        self.icon = icon
        self.note = note

    def sorted_units(self):
        """常用在前、其他在后（各自保持声明顺序）。"""
        return [u for u in self.units if u.common] + [u for u in self.units if not u.common]

    def has_common(self):
        return any(u.common for u in self.units)

    def has_other(self):
        return any(not u.common for u in self.units)


# ---------------------------------------------------------------- 单位数据
# 说明：中文名 + 国际符号；factor = 1 个该单位等于多少个基准单位

LENGTH = Category("length", "长度", "米 m", [
    Unit("毫米", "mm", 0.001, common=True),
    Unit("厘米", "cm", 0.01, common=True),
    Unit("米", "m", 1.0, common=True),
    Unit("千米", "km", 1000.0, common=True),
    Unit("英寸", "in", 0.0254, common=True),
    Unit("英尺", "ft", 0.3048, common=True),
    Unit("码", "yd", 0.9144),
    Unit("英里", "mi", 1609.344),
    Unit("海里", "nmi", 1852.0),
    Unit("微米", "μm", 1e-6),
    Unit("里", "", 500.0),
    Unit("丈", "", 10.0 / 3.0),
    Unit("尺", "", 1.0 / 3.0),
    Unit("寸", "", 1.0 / 30.0),
])

WEIGHT = Category("weight", "重量", "千克 kg", [
    Unit("千克", "kg", 1.0, common=True),
    Unit("克", "g", 0.001, common=True),
    Unit("毫克", "mg", 1e-6),
    Unit("吨", "t", 1000.0, common=True),
    Unit("盎司", "oz", 0.028349523125, common=True),
    Unit("磅", "lb", 0.45359237, common=True),
    Unit("市斤", "", 0.5),
    Unit("两", "", 0.05),
    Unit("钱", "", 0.005),
    Unit("担", "", 50.0),
    Unit("英石", "st", 6.35029318),
])

AREA = Category("area", "面积", "平方米 m²", [
    Unit("平方米", "m²", 1.0, common=True),
    Unit("平方厘米", "cm²", 1e-4, common=True),
    Unit("平方千米", "km²", 1e6, common=True),
    Unit("平方英尺", "ft²", 0.09290304, common=True),
    Unit("公顷", "ha", 10000.0, common=True),
    Unit("亩", "", 2000.0 / 3.0, common=True),
    Unit("平方毫米", "mm²", 1e-6),
    Unit("平方英寸", "in²", 0.00064516),
    Unit("平方码", "yd²", 0.83612736),
    Unit("英亩", "acre", 4046.8564224),
    Unit("平方英里", "mi²", 2589988.110336),
])

VOLUME = Category("volume", "体积", "升 L", [
    Unit("升", "L", 1.0, common=True),
    Unit("毫升", "mL", 0.001, common=True),
    Unit("立方米", "m³", 1000.0, common=True),
    Unit("立方厘米", "cm³", 0.001, common=True),
    Unit("美制加仑", "gal(US)", 3.785411784, common=True),
    Unit("英制加仑", "gal(UK)", 4.54609, common=True),
    Unit("立方英寸", "in³", 0.016387064),
    Unit("立方英尺", "ft³", 28.316846592),
    Unit("美制夸脱", "qt", 0.946352946),
    Unit("美制品脱", "pt", 0.473176473),
    Unit("液量盎司", "fl oz", 0.0295735295625),
    Unit("美制杯", "cup", 0.2365882365),
])

PRESSURE = Category("pressure", "压力", "帕 Pa", [
    Unit("帕斯卡", "Pa", 1.0, common=True),
    Unit("千帕", "kPa", 1000.0, common=True),
    Unit("兆帕", "MPa", 1e6, common=True),
    Unit("巴", "bar", 1e5, common=True),
    Unit("标准大气压", "atm", 101325.0, common=True),
    Unit("磅力/平方英寸", "psi", 6894.757293168, common=True),
    Unit("毫巴", "mbar", 100.0),
    Unit("毫米汞柱", "mmHg", 133.322387415),
    Unit("公斤力/平方厘米", "kgf/cm²", 98066.5),
])

POWER = Category("power", "功率", "瓦 W", [
    Unit("瓦", "W", 1.0, common=True),
    Unit("千瓦", "kW", 1000.0, common=True),
    Unit("兆瓦", "MW", 1e6, common=True),
    Unit("英制马力", "hp", 745.6998715823, common=True),
    Unit("公制马力", "PS", 735.49875, common=True),
    Unit("焦耳/秒", "J/s", 1.0),
    Unit("千卡/时", "kcal/h", 1.163),
    Unit("BTU/时", "BTU/h", 0.29307107017),
])

TEMPERATURE = Category("temp", "温度", "开尔文 K", [
    Unit("摄氏度", "°C", common=True,
         to_base=lambda v: v + 273.15,
         from_base=lambda b: b - 273.15),
    Unit("华氏度", "°F", common=True,
         to_base=lambda v: (v + 459.67) * 5.0 / 9.0,
         from_base=lambda b: b * 9.0 / 5.0 - 459.67),
    Unit("开尔文", "K", common=True,
         to_base=lambda v: v,
         from_base=lambda b: b),
    Unit("兰氏度", "°R", common=True,
         to_base=lambda v: v * 5.0 / 9.0,
         from_base=lambda b: b * 9.0 / 5.0),
], note="温度是偏移量换算，不是简单倍数")

TIME = Category("time", "时间", "秒 s", [
    Unit("秒", "s", 1.0, common=True),
    Unit("分钟", "min", 60.0, common=True),
    Unit("小时", "h", 3600.0, common=True),
    Unit("天", "d", 86400.0, common=True),
    Unit("周", "wk", 604800.0, common=True),
    Unit("毫秒", "ms", 0.001),
    Unit("月", "30d", 2592000.0),
    Unit("年", "365d", 31536000.0),
], note="月按 30 天、年按 365 天计")

ANGLE = Category("angle", "角度", "度 °", [
    Unit("度", "°", 1.0, common=True),
    Unit("弧度", "rad", 180.0 / math.pi, common=True),
    Unit("角分", "′", 1.0 / 60.0),
    Unit("角秒", "″", 1.0 / 3600.0),
    Unit("百分度", "grad", 0.9),
    Unit("圈", "turn", 360.0),
])

CAPACITANCE = Category("cap", "电容", "法拉 F", [
    Unit("法拉", "F", 1.0, common=True),
    Unit("毫法", "mF", 1e-3),
    Unit("微法", "μF", 1e-6, common=True),
    Unit("纳法", "nF", 1e-9, common=True),
    Unit("皮法", "pF", 1e-12, common=True),
])

SPEED = Category("speed", "速度", "米/秒 m/s", [
    Unit("米/秒", "m/s", 1.0, common=True),
    Unit("千米/时", "km/h", 1000.0 / 3600.0, common=True),
    Unit("英里/时", "mph", 0.44704, common=True),
    Unit("节", "kn", 1852.0 / 3600.0, common=True),
    Unit("英尺/秒", "ft/s", 0.3048),
    Unit("马赫", "Mach", 340.3),
])

DATA = Category("data", "数据存储", "字节 B", [
    Unit("字节", "B", 1.0, common=True),
    Unit("千字节", "KB", 1024.0, common=True),
    Unit("兆字节", "MB", 1048576.0, common=True),
    Unit("吉字节", "GB", 1073741824.0, common=True),
    Unit("太字节", "TB", 1099511627776.0, common=True),
    Unit("位", "bit", 0.125),
], note="按 1024 进制计算")

# 顺序即界面左侧类目顺序（与 amz123 单位换算工具一致，另补数据存储）
CATEGORIES = [LENGTH, WEIGHT, AREA, VOLUME, PRESSURE, POWER,
              TEMPERATURE, TIME, ANGLE, CAPACITANCE, SPEED, DATA]

_BY_KEY = {c.key: c for c in CATEGORIES}


def by_key(key):
    return _BY_KEY.get(key)


# ---------------------------------------------------------------- 数值处理

def parse_number(text):
    """把用户输入解析成数字；支持千分位逗号、全角数字、简单四则运算。

    返回 (value, error)。成功时 error 为 None。
    """
    if text is None:
        return None, _T("空")
    s = text.strip()
    if not s:
        return None, _T("空")
    s = (s.replace(",", "").replace("，", "")
          .replace("　", "").replace(" ", ""))
    # 全角数字与符号
    table = {}
    for i, ch in enumerate("０１２３４５６７８９"):
        table[ord(ch)] = ord(str(i))
    for a, b in (("．", "."), ("－", "-"), ("＋", "+"), ("＊", "*"),
                 ("／", "/"), ("（", "("), ("）", ")")):
        table[ord(a)] = ord(b)
    s = s.translate(table)
    try:
        v = float(s)
        return v, None
    except ValueError:
        pass
    # 允许输入算式，如 10*2.5（复用计算引擎的 AST 白名单求值，不用 eval）
    try:
        import calc_engine
        v = calc_engine.evaluate(s, {})
        if isinstance(v, bool):
            return None, _T("无效")
        return float(v), None
    except Exception:
        return None, _T("无效")


def fmt_value(v):
    """换算结果的显示格式：够精确又不啰嗦，极端量级用科学计数法。"""
    if v is None:
        return ""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return ""
    if f != f or f in (float("inf"), float("-inf")):
        return ""
    if f == 0:
        return "0"
    a = abs(f)
    if a >= 1e13 or a < 1e-6:
        s = "%.6e" % f
        mant, exp = s.split("e")
        mant = mant.rstrip("0").rstrip(".")
        return "%se%s" % (mant, int(exp))
    s = "%.10g" % f
    if "e" in s or "E" in s:
        return s
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def convert(cat, src_index, value):
    """把 src_index 单位的 value 换算成该类目所有单位的值（列表，同序）。"""
    base = cat.units[src_index].to_base(value)
    return [u.from_base(base) for u in cat.units]
