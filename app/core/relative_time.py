"""
相对时间换算的纯函数

问题里的“今年”“上个月”“最近 7 天”这类说法，要结合“今天”才能确定日期范围。原来全靠模型自己推算，
弱模型经常算错（把“今年”写成 2024 年）。这里用程序先换算成具体日期，作为提示交给 SQL 生成节点：

- resolve_relative_times：找出问题里的相对时间说法，换算成闭区间 [开始, 结束]
- format_time_ranges：整理成提示词里的一段文字；没有相对时间时返回空串，提示词与原来逐字节相同

只换算以“今天”为基准、含义没有争议的说法。相对其他日期的说法不换算：
“截至当天的近 7 天”（移动窗口，相对每一天）、“当月”“年初”（相对问题里的月份、年份）。
不依赖项目配置和外部服务，方便单元测试
"""

import re
from dataclasses import dataclass
from datetime import date, timedelta

# 中文数字：一～九十九，以及“两”“半”以外的常见写法
_CN_DIGITS = {"一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6}
_CN_DIGITS |= {"七": 7, "八": 8, "九": 9}
_NUM = r"\d{1,3}|[一二两三四五六七八九十]{1,3}"
# “近 N 天”前面出现这些词时，说的是相对每一天的移动窗口，不是相对今天
_WINDOW_HINTS = ("当天", "截至", "截止", "每天", "每日")
# “相比上个月”“较上周”：说的是相对每一期的上一期（环比），不是相对今天
_COMPARE_HINTS = ("比", "较")


@dataclass(frozen=True)
class TimeRange:
    """一个相对时间说法及其换算结果（闭区间）"""

    phrase: str
    start: date
    end: date


def parse_number(text: str) -> int | None:
    """解析阿拉伯数字或一～九十九的中文数字，解析不了返回 None"""
    if text.isdigit():
        return int(text)
    if text == "十":
        return 10
    if "十" in text:
        tens, _, ones = text.partition("十")
        high = _CN_DIGITS.get(tens, 0) if tens else 1
        low = _CN_DIGITS.get(ones, 0) if ones else 0
        if (tens and not high) or (ones and not low):
            return None
        return high * 10 + low
    return _CN_DIGITS.get(text) if len(text) == 1 else None


def _month_end(year: int, month: int) -> date:
    """某月最后一天"""
    first_next = date(year + month // 12, month % 12 + 1, 1)
    return first_next - timedelta(days=1)


def _quarter(year: int, q: int) -> tuple[date, date]:
    """某年第 q 季度的首尾两天"""
    first = 3 * (q - 1) + 1
    return date(year, first, 1), _month_end(year, first + 2)


def _shift_year(d: date, years: int) -> date:
    """日期平移若干年；2 月 29 日落到平年时取 2 月 28 日"""
    try:
        return d.replace(year=d.year + years)
    except ValueError:
        return d.replace(year=d.year + years, day=28)


def _cap(start: date, end: date, today: date) -> tuple[date, date]:
    """“本月”“今年”这类进行中的区间截至今天"""
    return start, min(end, today)


_YEAR_OFFSET = {"今年": 0, "本年": 0, "去年": -1, "前年": -2}


def _year_part(m: re.Match, today: date) -> tuple[date, date] | None:
    """今年 / 去年 / 前年 + 第 N 季度、QN、上半年、下半年"""
    year = today.year + _YEAR_OFFSET[m["year"]]
    if m["half"]:
        start, end = (
            (date(year, 1, 1), date(year, 6, 30))
            if m["half"] == "上"
            else (date(year, 7, 1), date(year, 12, 31))
        )
    else:
        q = parse_number(m["q"] or m["qq"])
        if q is None or not 1 <= q <= 4:
            return None
        start, end = _quarter(year, q)
    if start > today:
        return None
    return _cap(start, end, today)


def _year(m: re.Match, today: date) -> tuple[date, date]:
    """今年（截至今天）、去年、前年"""
    year = today.year + _YEAR_OFFSET[m[0]]
    return _cap(date(year, 1, 1), date(year, 12, 31), today)


def _this_quarter(m: re.Match, today: date) -> tuple[date, date]:
    """本季度（截至今天）"""
    return _cap(*_quarter(today.year, (today.month - 1) // 3 + 1), today)


def _last_quarter(m: re.Match, today: date) -> tuple[date, date]:
    """上季度"""
    q = (today.month - 1) // 3 + 1
    return _quarter(today.year, q - 1) if q > 1 else _quarter(today.year - 1, 4)


def _this_month(m: re.Match, today: date) -> tuple[date, date]:
    """本月（截至今天）"""
    return today.replace(day=1), today


def _last_month(m: re.Match, today: date) -> tuple[date, date]:
    """上个月"""
    end = today.replace(day=1) - timedelta(days=1)
    return end.replace(day=1), end


def _this_week(m: re.Match, today: date) -> tuple[date, date]:
    """本周：周一到今天"""
    return today - timedelta(days=today.weekday()), today


def _last_week(m: re.Match, today: date) -> tuple[date, date]:
    """上周：上周一到上周日"""
    monday = today - timedelta(days=today.weekday() + 7)
    return monday, monday + timedelta(days=6)


def _day(offset: int):
    """今天、昨天、前天"""

    def resolve(m: re.Match, today: date) -> tuple[date, date]:
        d = today - timedelta(days=offset)
        return d, d

    return resolve


def _recent(m: re.Match, today: date) -> tuple[date, date] | None:
    """最近 / 近 / 过去 N 天、N 周：含今天在内往前数"""
    n = parse_number(m["n"])
    if not n:
        return None
    days = n if m["unit"] in ("天", "日") else n * 7
    return today - timedelta(days=days - 1), today


# 按优先级排列：长的说法先匹配，匹配过的位置不再参与后面的规则（“今年第三季度”不会再被当成“今年”）
_RULES = [
    (
        re.compile(
            r"(?P<year>今年|本年|去年|前年)\s*的?\s*"
            r"(?:第\s*(?P<q>[一二三四1-4])\s*季度|[Qq]\s*(?P<qq>[1-4])|(?P<half>[上下])半年)"
        ),
        _year_part,
    ),
    (re.compile(r"今年|本年|去年|前年"), _year),
    (re.compile(r"本季度|这个?季度|本季"), _this_quarter),
    (re.compile(r"上一?个?季度"), _last_quarter),
    (re.compile(r"本月|这个?月"), _this_month),
    (re.compile(r"上一?个?月"), _last_month),
    (re.compile(r"本周|这周|这个?星期|本星期"), _this_week),
    (re.compile(r"上一?周|上一?个?星期"), _last_week),
    (re.compile(r"今天|今日"), _day(0)),
    (re.compile(r"昨天|昨日"), _day(1)),
    (re.compile(r"前天"), _day(2)),
    (
        re.compile(
            rf"(?:最近|近|过去)\s*(?P<n>{_NUM})\s*(?:个)?\s*(?P<unit>天|日|周|星期)"
        ),
        _recent,
    ),
]
# 相对“上一期”的说法，前面紧挨着“比”“较”时是环比，不换算
_PREVIOUS_PERIOD = {_last_quarter, _last_month, _last_week}
# “去年同期”：把问题里另一个时间范围往前平移一年；单独说“去年同期”而没有基准时不换算
_SAME_PERIOD = re.compile(r"去年同期|上年同期")
# 不带年份的月份（“11 月浏览过……”）：按今天往前最近的那个月；问题里写了年份时不换算
_BARE_MONTH = re.compile(
    rf"(?P<n>{_NUM})\s*月(?!份?\s*(?:底|初|末))(?!\s*\d{{1,2}}\s*[日号])"
)
_EXPLICIT_YEAR = re.compile(r"\d{4}\s*年")


def resolve_relative_times(question: str, today: date) -> list[TimeRange]:
    """找出问题里以今天为基准的相对时间说法并换算成日期范围，按在问题里出现的顺序返回"""
    text = question or ""
    taken: list[tuple[int, int]] = []
    found: list[tuple[int, TimeRange]] = []

    def free(span: tuple[int, int]) -> bool:
        return all(span[1] <= a or span[0] >= b for a, b in taken)

    same_period = [m for m in _SAME_PERIOD.finditer(text)]
    # 先占住“去年同期”的位置，免得其中的“去年”被换算成去年全年
    taken.extend(m.span() for m in same_period)

    for pattern, resolve in _RULES:
        for m in pattern.finditer(text):
            if not free(m.span()):
                continue
            before = text[max(0, m.start() - 6) : m.start()]
            if (resolve is _recent and any(h in before for h in _WINDOW_HINTS)) or (
                resolve in _PREVIOUS_PERIOD
                and any(h in before[-3:] for h in _COMPARE_HINTS)
            ):
                # 移动窗口、环比：占住位置但不换算
                taken.append(m.span())
                continue
            span = resolve(m, today)
            taken.append(m.span())
            if span:
                found.append((m.start(), TimeRange(m[0].strip(), *span)))

    if not _EXPLICIT_YEAR.search(text):
        for m in _BARE_MONTH.finditer(text):
            before = text[: m.start()].rstrip()
            n = parse_number(m["n"])
            # “2025 年 12 月”“去年 11 月”“3 个月”这类不是单独的月份
            if not free(m.span()) or before.endswith(("年", "个")) or not n or n > 12:
                continue
            year = today.year if n <= today.month else today.year - 1
            start, end = _cap(date(year, n, 1), _month_end(year, n), today)
            taken.append(m.span())
            found.append((m.start(), TimeRange(m[0].strip(), start, end)))

    found.sort(key=lambda item: item[0])
    ranges = [r for _, r in found]
    for m in same_period:
        # 以问题里第一个不是“去年”的时间范围为基准
        base = next((r for r in ranges if r.phrase not in ("去年", "前年")), None)
        if base:
            ranges.append(
                TimeRange(m[0], _shift_year(base.start, -1), _shift_year(base.end, -1))
            )
    # 同一个说法出现多次只保留一条
    unique: dict[str, TimeRange] = {}
    for r in ranges:
        unique.setdefault(r.phrase, r)
    return list(unique.values())


def format_time_ranges(ranges: list[TimeRange], today: date) -> str:
    """
    整理成 SQL 生成提示词里的一段文字

    没有相对时间时返回空串：模板里放在日期信息之后，为空时提示词与原来逐字节相同，
    不含相对时间的问题，提示词和 LLM 缓存都不受影响。
    不写具体的字段名：第一版举例写了 pay_date_id、order_date_id，glm-5.3-flash 有两次因此改按
    下单日期、退款完成时间筛选，回归门禁判为退化（写出的字段名会把模型引向它）
    """
    if not ranges:
        return ""
    lines = []
    for r in ranges:
        if r.start == r.end:
            lines.append(
                f"- {r.phrase}：{r.start.isoformat()}（日期键 {r.start:%Y%m%d}）"
            )
        else:
            lines.append(
                f"- {r.phrase}：{r.start.isoformat()} 至 {r.end.isoformat()}"
                f"（日期键 {r.start:%Y%m%d} 至 {r.end:%Y%m%d}）"
            )
    return (
        f"\n问题里的相对时间已按今天（{today.isoformat()}）换算成具体日期范围（含首尾两天），"
        "不要自己推算。这里只换算日期范围，按哪个日期字段筛选仍以指标口径和问题为准；"
        "日期键字段是 yyyymmdd 格式的整数。"
        "需要更早的数据做对比时（如环比要用到上一期、移动平均要用到前几天），取数范围按需要往前扩展；"
        "某个说法在问题里不是相对今天的时间范围时，以问题为准：\n"
        + "\n".join(lines)
        + "\n"
    )
