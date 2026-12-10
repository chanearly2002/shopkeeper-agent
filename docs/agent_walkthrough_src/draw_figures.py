"""
生成 docs/images/agent/*.svg（问数 Agent 讲解用的九张图）

用法：python docs/agent_walkthrough_src/draw_figures.py
改完图之后再运行 build_html.py，把新图内嵌进 docs/agent-walkthrough.html
"""

from pathlib import Path

from svgkit import WARN, Svg, tw

OUT = Path(__file__).resolve().parents[1] / "images" / "agent"
FIGS = {}


def fig(fn):
    """登记一张图，文件名由函数名把下划线换成连字符得到"""
    FIGS[fn.__name__.replace("_", "-")] = fn
    return fn


@fig
def llm_harness():
    s = Svg("llm-harness", 960, 590)
    s.text(36, 46, "agent = LLM + harness", 22, "#0f172a", weight="700")
    s.text(
        300,
        46,
        "LLM 只读写文字；什么时候调用它、给它看什么、怎么检查它写的东西，都是 harness",
        13,
        "#64748b",
    )
    s.frame(24, 70, 912, 500, fill="#f8fafc")
    s.text(44, 96, "harness（驾驭 LLM 的程序）", 13, "#6366f1", weight="700")
    # 输入、输出
    s.pill(60, 110, 120, 32, "用户的问题", "white")
    s.pill(780, 110, 120, 32, "SQL 与结果", "white")
    s.text(175, 176, "准备输入", 13, "#64748b", "middle", "700")
    s.text(785, 176, "检查输出", 13, "#64748b", "middle", "700")
    s.line([(120, 143), (120, 160)])
    L = [
        ("编排", ["LangGraph 固定流程", "决定何时调用 LLM"]),
        ("上下文", ["召回 · 合并 · 过滤", "只给需要的表"]),
        ("知识与换算", ["指标 · 术语 · 示例", "日期由程序换算"]),
    ]
    R = [
        ("解析", ["JSON 容错 · 清洗 SQL", "失败时降级"]),
        ("验证", ["只读 · EXPLAIN", "语义检查"]),
        ("护栏", ["超时 · 行数上限", "修正次数上限"]),
    ]
    ys = [188, 270, 352]
    for (t, sub), y in zip(L, ys):
        s.box(60, y, 230, 70, t, sub, "core", tsize=15)
    for (t, sub), y in zip(R, ys):
        s.box(670, y, 230, 70, t, sub, "core", tsize=15)
    # LLM
    s.box(
        365,
        215,
        230,
        180,
        "LLM",
        ["读一段文字，写一段文字", "扩写检索词 · 选表 · 写 SQL", "单轮问数调用 6 次"],
        "llm",
        llm=True,
        tsize=26,
        ssize=13,
        center=True,
        gap=26,
    )
    for y in ys:
        s.line(
            [(290, y + 35), (330, y + 35), (330, 305), (361, 305)], arrow=(y == ys[1])
        )
    s.label(330, 205, "提示词", 12)
    for y in ys:
        s.line([(599, 305), (630, 305), (630, y + 35), (666, y + 35)])
    s.label(630, 205, "原始文本", 12)
    s.line([(840, 188), (840, 143)])
    # 反馈
    s.curve("M670,402 C560,470 520,470 480,399", "amber", dashed=True)
    s.label(575, 462, "具体报错 → 修正（最多 2 次）", 12, "#b45309")
    # 底座
    B = [
        ("环境", "MySQL · Qdrant · ES · TEI"),
        ("记忆", "检查点 · 历史 · 上轮结果"),
        ("观测与评测", "SSE · 日志 · evals"),
    ]
    for i, (t, sub) in enumerate(B):
        x = 60 + i * 286
        s.add(
            f'<rect x="{x}" y="500" width="268" height="48" rx="10" fill="#ffffff" stroke="#cbd5e1" stroke-width="1.5"/>'
        )
        s.text(x + 14, 529, t, 14, "#0f172a", weight="700")
        s.text(x + 22 + tw(t, 14), 529, sub, 12, "#475569", maxw=268 - 36 - tw(t, 14))
    s.text(480, 490, "底座：所有节点共用", 12, "#94a3b8", "middle")
    return s


@fig
def llm_vs_harness():
    s = Svg("llm-vs-harness", 900, 380)
    s.text(
        36,
        44,
        "同一个 harness 改动：弱模型提升大，强模型几乎不变",
        19,
        "#0f172a",
        weight="700",
    )
    s.text(
        36,
        68,
        "原 50 题含换问法，共 100 次作答；同一份 LLM 缓存配对回放，只加了“程序换算相对时间”",
        13,
        "#64748b",
    )
    x0, x1 = 250, 840

    def X(v):
        return x0 + (x1 - x0) * v / 100

    for v in (0, 25, 50, 75, 100):
        s.add(
            f'<line x1="{X(v)}" y1="100" x2="{X(v)}" y2="300" stroke="#e2e8f0" stroke-width="1"/>'
        )
        s.text(X(v), 322, f"{v}%", 12, "#94a3b8", "middle")
    rows = [
        ("glm-5.3-flash", "强", 96, 95),
        ("glm-4.5-air", "中，关闭思考", 37, 61),
        ("glm-4-9b", "小", 23, 36),
    ]
    for i, (m, tag, b, a) in enumerate(rows):
        y = 140 + i * 65
        s.text(36, y + 5, m, 15, "#0f172a", weight="700")
        s.text(36 + tw(m, 15) + 8, y + 5, f"（{tag}）", 12, "#64748b")
        s.add(
            f'<line x1="{X(min(a, b))}" y1="{y}" x2="{X(max(a, b))}" y2="{y}" stroke="#a5b4fc" stroke-width="6" stroke-linecap="round"/>'
        )
        s.add(
            f'<circle cx="{X(b)}" cy="{y}" r="8" fill="#ffffff" stroke="#94a3b8" stroke-width="2.5"/>'
        )
        s.add(f'<circle cx="{X(a)}" cy="{y}" r="8" fill="#6366f1"/>')
        if a >= b:
            s.text(X(b) - 14, y + 5, f"{b}%", 13, "#64748b", "end")
            s.text(X(a) + 14, y + 5, f"{a}%", 14, "#3730a3", "start", "700")
            if a - b > 3:
                s.text(
                    (X(a) + X(b)) / 2,
                    y - 14,
                    f"+{a - b}",
                    13,
                    "#4338ca",
                    "middle",
                    "700",
                )
        else:
            s.text(X(a) - 14, y + 5, f"{a}%", 14, "#3730a3", "end", "700")
            s.text(X(b) + 14, y + 5, f"{b}%", 13, "#64748b", "start")
    s.add(
        '<circle cx="262" cy="352" r="6" fill="#ffffff" stroke="#94a3b8" stroke-width="2.5"/>'
    )
    s.text(276, 357, "改动前", 12, "#64748b")
    s.add('<circle cx="350" cy="352" r="6" fill="#6366f1"/>')
    s.text(364, 357, "改动后（程序把“今年”“本月”换算成日期）", 12, "#4338ca")
    s.text(840, 357, "竖着看是换 LLM，横着看是换 harness", 12, "#94a3b8", "end")
    return s


@fig
def single_turn():
    s = Svg("single-turn", 960, 720)
    s.text(36, 44, "单轮问数图：13 个节点，6 次 LLM 调用", 20, "#0f172a", weight="700")
    s.text(
        36,
        68,
        "app/agent/graph.py · 橙色圆点＝这一步调用 LLM · 虚线框标出它对应的 workflow 模式",
        13,
        "#64748b",
    )
    cy = 230
    s.box(36, cy - 32, 128, 64, "抽取关键词", ["jieba"], "plain", tsize=14)
    rec = [
        ("召回字段", "Qdrant", True),
        ("召回取值", "Elasticsearch", True),
        ("召回指标", "Qdrant", True),
        ("召回业务知识", "术语 · 示例", False),
    ]
    ry = [cy - 111, cy - 55, cy + 1, cy + 57]
    s.frame(194, cy - 140, 182, 260, fill="none", stroke="#c7d2fe", rx=12, dash=True)
    s.text(285, cy + 140, "并行 · 分段", 12, "#6366f1", "middle", "700")
    for (t, sub, is_llm), y in zip(rec, ry):
        s.box(
            206,
            y,
            158,
            50,
            t,
            [sub],
            "llm" if is_llm else "plain",
            llm=is_llm,
            tsize=14,
            gap=17,
        )
        s.line([(164, cy), (185, cy), (185, y + 25), (202, y + 25)], arrow=True)
        s.line([(364, y + 25), (382, y + 25), (382, cy), (400, cy)], arrow=(y == ry[0]))
    s.box(404, cy - 32, 124, 64, "合并补全", ["主外键 · 中间表"], "core", tsize=14)
    s.frame(552, cy - 82, 178, 164, fill="none", stroke="#c7d2fe", rx=12, dash=True)
    s.text(641, cy + 102, "并行", 12, "#6366f1", "middle", "700")
    for t, y in [("过滤表", cy - 70), ("过滤指标", cy + 8)]:
        s.box(564, y, 154, 62, t, ["LLM 选，程序裁"], "llm", llm=True, tsize=14)
        s.line([(528, cy), (540, cy), (540, y + 31), (560, y + 31)], arrow=True)
        s.line(
            [(718, y + 31), (738, y + 31), (738, cy), (756, cy)], arrow=(y == cy - 70)
        )
    s.box(
        760,
        cy - 32,
        164,
        64,
        "补充上下文",
        ["日期 · 相对时间 · 版本"],
        "plain",
        tsize=14,
    )
    # 第二行
    by = 500
    s.line([(842, cy + 32), (842, 400), (120, 400), (120, by - 36)])
    s.label(
        480,
        405,
        "生成前的上下文：表结构 · 指标 · 术语 · 示例 · 日期（YAML）",
        12,
        "#64748b",
    )
    s.box(
        36,
        by - 32,
        168,
        64,
        "生成 SQL",
        ["唯一“写答案”的一步"],
        "llm",
        llm=True,
        tsize=15,
    )
    s.line([(204, by), (276, by)])
    s.box(
        280,
        by - 44,
        190,
        88,
        "校验 SQL",
        ["① 只读检查", "② EXPLAIN  ③ 语义检查"],
        "core",
        tsize=15,
        gap=20,
    )
    s.box(
        280,
        by + 84,
        190,
        56,
        "修正 SQL",
        ["带着具体报错改"],
        "llm",
        llm=True,
        tsize=14,
        gap=17,
    )
    s.line([(340, by + 44), (340, by + 80)], "amber")
    s.label(318, by + 66, "有问题", 12, "#b45309", "end", bg=False)
    s.line([(410, by + 84), (410, by + 48)])
    s.text(420, by + 70, "改完再查", 12, "#64748b")
    s.line([(470, by), (556, by)])
    s.label(513, by - 8, "通过", 12)
    s.box(560, by - 32, 150, 64, "执行 SQL", ["超时 · 行数上限"], "green", tsize=15)
    s.line([(710, by), (750, by)])
    s.pill(754, by - 18, 90, 36, "结果", "green")
    s.frame(258, by - 70, 470, 238, fill="none", stroke="#fcd34d", rx=12, dash=True)
    s.text(
        716,
        by - 50,
        "评估-优化：评估者是程序，最多修正 2 次",
        12,
        "#b45309",
        "end",
        "700",
    )
    s.text(
        36,
        692,
        "提示链：扩写检索词 → 选择表和指标 → 写 SQL，中间夹着程序做的合并、补全、校验",
        13,
        "#6366f1",
        weight="700",
    )
    return s


@fig
def context_funnel():
    s = Svg("context-funnel", 920, 470)
    s.text(
        36,
        44,
        "先放宽，再收紧：交给生成 SQL 的上下文是这样筛出来的",
        19,
        "#0f172a",
        weight="700",
    )
    s.text(
        36,
        68,
        "一次运行的实测：“2025 年各一级类目的支付金额，按从高到低排序”",
        13,
        "#64748b",
    )
    x0, maxw = 300, 420
    rows = [
        ("知识库里全部", "11 张表 · 94 个字段 · 13 个指标", 94, "muted", None),
        (
            "三路召回",
            "35 个字段 · 18 个取值 · 10 个指标",
            35,
            "plain",
            "LLM 扩展检索词，程序检索",
        ),
        (
            "合并补全",
            "10 张表 · 54 个字段 · 表结构 1.7 万字符",
            54,
            "core",
            "程序补主外键、中间表、依赖字段",
        ),
        (
            "过滤",
            "5 张表 · 11 个字段 · 1 个指标 · 3.9 千字符",
            11,
            "llm",
            "LLM 选名字，程序裁剪结构",
        ),
    ]
    for i, (name, desc, n, kind, note) in enumerate(rows):
        y = 100 + i * 82
        fill, stroke, tc, sc = {
            "muted": ("#f1f5f9", "#cbd5e1", "#334155", "#64748b"),
            "plain": ("#e2e8f0", "#94a3b8", "#0f172a", "#475569"),
            "core": ("#c7d2fe", "#818cf8", "#3730a3", "#4338ca"),
            "llm": ("#fde68a", "#f59e0b", "#78350f", "#92400e"),
        }[kind]
        w = maxw * n / 94
        s.text(36, y + 26, name, 15, "#0f172a", weight="700")
        if note:
            s.text(36, y + 46, note, 12, "#64748b", maxw=250)
        s.add(
            f'<rect x="{x0}" y="{y + 8}" width="{w:.1f}" height="34" rx="6" fill="{fill}" stroke="{stroke}"/>'
        )
        if w > 300:
            s.text(x0 + 14, y + 30, desc, 13, tc, maxw=w - 28)
        else:
            s.text(x0 + w + 12, y + 30, desc, 13, tc, maxw=920 - x0 - w - 20)
        if kind == "llm":
            s.dot(x0 + w + 2, y + 8)
    s.curve("M296,215 C270,240 270,262 296,280", "indigo")
    s.text(
        300 + 420 * 36 / 94 + 20,
        245,
        "+19 个字段：宁多勿少",
        12,
        "#4338ca",
        weight="700",
    )
    s.curve("M296,297 C270,322 270,344 296,362", "amber")
    s.text(
        300 + 420 * 9 / 94 + 30,
        327,
        "−80%：只留真正用到的",
        12,
        "#b45309",
        weight="700",
    )
    s.frame(36, 418, 848, 36, fill="#fffbeb", stroke="#fde68a", rx=8)
    s.text(
        52,
        441,
        "生成 SQL 的提示词共约 5.3 千字符；过滤节点自己的提示词最长（要看全部候选），约 1.8 万字符",
        13,
        "#92400e",
    )
    return s


@fig
def validate_loop():
    s = Svg("validate-loop", 920, 440)
    s.text(
        36,
        44,
        "校验 · 修正循环：评估者是程序，反馈是具体的报错",
        19,
        "#0f172a",
        weight="700",
    )
    s.text(
        36,
        68,
        "validate_sql → correct_sql → validate_sql …，通过后才执行",
        13,
        "#64748b",
    )
    s.box(36, 150, 150, 70, "生成 SQL", ["generate_sql"], "llm", llm=True)
    s.line([(186, 185), (236, 185)])
    s.frame(240, 100, 300, 170, fill="#eef2ff", stroke="#a5b4fc", rx=12)
    s.text(258, 126, "校验 SQL（全是程序）", 15, "#3730a3", weight="700")
    checks = [
        ("① 只读检查", "sqlglot：只许单条 SELECT"),
        ("② EXPLAIN", "数据库判断能不能执行"),
        ("③ 语义检查", "扇出、关联方式、当前时间"),
    ]
    for i, (t, sub) in enumerate(checks):
        y = 140 + i * 42
        s.add(
            f'<rect x="256" y="{y}" width="268" height="36" rx="8" fill="#ffffff" stroke="#c7d2fe"/>'
        )
        s.text(268, y + 23, t, 13, "#3730a3", weight="700")
        s.text(358, y + 23, sub, 12, "#4338ca", maxw=160)
    s.line([(540, 185), (640, 185)])
    s.label(590, 177, "通过", 12)
    s.box(644, 150, 130, 70, "执行 SQL", ["run_sql"], "green")
    s.line([(774, 185), (806, 185)])
    s.pill(810, 167, 80, 36, "结果", "green")
    s.box(
        240,
        330,
        300,
        70,
        "修正 SQL",
        ["原问题 + 完整上下文 + 原 SQL + 报错原文"],
        "llm",
        llm=True,
    )
    s.line([(330, 270), (330, 326)], "amber")
    s.line([(450, 330), (450, 274)])
    s.label(322, 300, "error 写进 State", 12, "#b45309", "end", bg=False)
    s.text(460, 306, "改后的 SQL 再查一遍", 12, "#64748b")
    s.frame(586, 300, 304, 116, fill="#f8fafc", stroke="#e2e8f0", rx=10)
    s.text(602, 326, "修正次数用完（默认 2 次）时", 13, "#0f172a", weight="700")
    s.text(602, 352, "执行不了（EXPLAIN 失败）→ 结束并报错", 12, "#991b1b")
    s.text(602, 376, "只剩语义问题 → 告警后照常执行", 12, "#92400e")
    s.text(602, 400, "（语义检查可能误报，宁可给出结果）", 12, "#64748b")
    s.text(36, 300, "例：", 12, "#64748b")
    s.text(36, 320, "Unknown column", 12, "#991b1b")
    s.text(36, 338, "'fo.is_paid'", 12, "#991b1b")
    s.text(36, 368, "订单头金额关联", 12, "#92400e")
    s.text(36, 386, "明细后求和会扇出", 12, "#92400e")
    return s


@fig
def session_graph():
    s = Svg("session-graph", 960, 590)
    s.text(
        36,
        44,
        "多轮会话图：先理解问题，再分流；单轮图原样复用",
        19,
        "#0f172a",
        weight="700",
    )
    s.text(
        36,
        68,
        "app/agent/session_graph.py · 检查点按 thread_id 保存会话",
        13,
        "#64748b",
    )
    s.add('<g transform="translate(0,30)">')
    s.pill(36, 222, 96, 36, "本轮输入", "white")
    s.line([(132, 240), (168, 240)])
    s.box(
        172,
        190,
        186,
        100,
        "理解问题",
        ["结合历史改写成独立问题", "判断意图（首轮通常跳过）"],
        "llm",
        llm=True,
        tsize=16,
    )
    # 分支
    s.box(470, 92, 200, 64, "反问澄清", ["interrupt() 暂停等回答"], "plain", tsize=15)
    s.box(
        470,
        208,
        200,
        64,
        "基于结果回答",
        ["用上一轮完整结果"],
        "green",
        llm=True,
        tsize=15,
    )
    s.box(
        470,
        330,
        200,
        76,
        "执行单轮问数",
        ["单轮图 13 个节点", "追问时附上一轮 SQL"],
        "core",
        tsize=15,
    )
    s.curve("M358,214 C410,214 420,124 466,124")
    s.label(412, 150, "clarify", 12)
    s.line([(358, 240), (466, 240)])
    s.label(412, 233, "result_qa", 12)
    s.curve("M358,266 C410,266 420,368 466,368")
    s.label(412, 330, "new / followup", 12)
    s.curve("M470,108 C400,60 300,90 290,186", "amber", dashed=True)
    s.label(380, 82, "用户回答后重新理解（每轮最多反问一次）", 12, "#b45309")
    s.line([(570, 272), (570, 326)], dashed=True)
    s.text(580, 304, "答不了 → 退回查库", 12, "#64748b")
    s.box(760, 230, 160, 64, "记住本轮", ["追加一条历史"], "plain", tsize=15)
    s.curve("M670,240 C720,240 720,262 756,262")
    s.label(712, 236, "答出", 12)
    s.curve("M670,368 C720,368 720,280 756,280")
    s.pill(800, 330, 80, 34, "END", "muted")
    s.line([(840, 294), (840, 326)])
    # 检查点
    s.frame(36, 440, 884, 96, fill="#f5f3ff", stroke="#ddd6fe", rx=12)
    s.text(56, 468, "检查点（checkpointer，按 thread_id）", 14, "#5b21b6", weight="700")
    s.text(56, 494, "history：每轮的问题、改写、SQL、结果前 5 行、回答", 12, "#6d28d9")
    s.text(
        56,
        516,
        "last_result：最近一次查库的完整结果（≤ 200 行）   today：整段会话共用的“今天”",
        12,
        "#6d28d9",
    )
    s.text(900, 494, "单轮图编译时 checkpointer=False：", 12, "#64748b", "end")
    s.text(900, 516, "召回结果、表结构等中间状态不进检查点", 12, "#64748b", "end")
    s.line([(840, 294), (880, 294), (880, 436)], "indigo", dashed=True, arrow=True)
    s.add("</g>")
    return s


@fig
def clarify_sequence():
    s = Svg("clarify-sequence", 960, 520)
    s.text(
        36,
        44,
        "反问是怎么暂停和恢复的：两次请求，中间靠检查点衔接",
        19,
        "#0f172a",
        weight="700",
    )
    s.text(
        36,
        68,
        "ask_clarification 里的 interrupt()；恢复时这个节点会从头再执行一次",
        13,
        "#64748b",
    )
    lanes = [("用户 / 前端", 130), ("会话图", 480), ("检查点", 830)]
    for name, x in lanes:
        s.pill(x - 70, 86, 140, 32, name, "white")
        s.add(
            f'<line x1="{x}" y1="118" x2="{x}" y2="500" stroke="#cbd5e1" stroke-width="1.5" stroke-dasharray="4 4"/>'
        )
    y = 150
    s.line([(130, y), (476, y)])
    s.label(300, y - 6, "“那最近呢”", 12, "#334155")
    s.box(
        390,
        y + 12,
        180,
        40,
        "理解问题 → clarify",
        [],
        "llm",
        tsize=13,
        center=True,
        shadow=False,
    )
    s.box(
        390,
        y + 60,
        180,
        40,
        "反问澄清：interrupt()",
        [],
        "plain",
        tsize=13,
        center=True,
        shadow=False,
    )
    s.line([(570, y + 80), (826, y + 80)], "indigo")
    s.label(693, y + 74, "保存状态，停在反问节点", 12, "#4338ca")
    s.line([(390, y + 104), (134, y + 104)], "amber")
    s.label(267, y + 98, "clarify 事件：要看多长时间？", 12, "#b45309")
    s.add(
        f'<line x1="40" y1="{y + 128}" x2="920" y2="{y + 128}" stroke="#e2e8f0" stroke-width="1.5"/>'
    )
    s.label(480, y + 133, "第一次请求结束 · 第二次请求开始", 12, "#94a3b8")
    y2 = y + 160
    s.line([(130, y2), (476, y2)])
    s.label(300, y2 - 6, "Command(resume=“最近 3 个月”)", 12, "#334155")
    s.line([(826, y2 + 24), (564, y2 + 24)], "indigo")
    s.label(693, y2 + 18, "恢复状态", 12, "#4338ca")
    s.box(
        380,
        y2 + 36,
        200,
        40,
        "反问澄清：从头再执行",
        [],
        "plain",
        tsize=13,
        center=True,
        shadow=False,
    )
    s.text(590, y2 + 61, "这次 interrupt() 直接返回用户的回答", 12, "#64748b")
    s.box(
        380,
        y2 + 84,
        200,
        40,
        "理解问题（不再反问）",
        [],
        "llm",
        tsize=13,
        center=True,
        shadow=False,
    )
    s.text(590, y2 + 109, "原话 +“（补充：最近 3 个月）”一起改写", 12, "#64748b")
    s.box(
        380,
        y2 + 132,
        200,
        40,
        "执行单轮问数 → 记住本轮",
        [],
        "core",
        tsize=13,
        center=True,
        shadow=False,
    )
    s.line([(380, y2 + 152), (134, y2 + 152)], "green")
    s.label(257, y2 + 146, "result 事件", 12, "#166534")
    return s


@fig
def memory():
    s = Svg("memory", 940, 470)
    s.text(
        36,
        44,
        "多轮的记忆：存下什么，下一轮又给模型看什么",
        19,
        "#0f172a",
        weight="700",
    )
    s.text(
        36,
        68,
        "harness 决定记住哪些字段、取最近几轮、保留几行；模型只读到递给它的那一段",
        13,
        "#64748b",
    )
    s.frame(36, 90, 410, 350, "检查点里存的", fill="#f5f3ff", stroke="#ddd6fe")
    for i, t in enumerate(["第 1 轮", "第 2 轮", "第 3 轮", "第 4 轮"]):
        y = 140 + i * 44
        s.add(
            f'<rect x="56" y="{y}" width="370" height="36" rx="8" fill="#ffffff" stroke="#ddd6fe"/>'
        )
        s.text(70, y + 23, t, 13, "#5b21b6", weight="700")
        s.text(
            130, y + 23, "问题 · 改写 · 意图 · SQL · 结果前 5 行 · 回答", 12, "#6d28d9"
        )
    s.text(56, 332, "history（只追加，operator.add）", 12, "#5b21b6", weight="700")
    s.add(
        '<rect x="56" y="346" width="370" height="36" rx="8" fill="#ffffff" stroke="#ddd6fe"/>'
    )
    s.text(70, 369, "last_result", 13, "#5b21b6", weight="700")
    s.text(170, 369, "最近一次查库的完整结果（≤ 200 行）", 12, "#6d28d9")
    s.add(
        '<rect x="56" y="392" width="370" height="36" rx="8" fill="#f8fafc" stroke="#e2e8f0" stroke-dasharray="4 4"/>'
    )
    s.text(70, 415, "单轮中间状态：召回结果、表结构 —— 不存", 12, "#94a3b8")
    s.text(496, 116, "下一轮交给 LLM 的", 15, "#0f172a", weight="700")
    s.box(
        496,
        136,
        410,
        80,
        "理解问题的提示词",
        ["最近 3 轮，每轮的问题、SQL、前 5 行", "“第一名”就从这 5 行里找"],
        "llm",
        llm=True,
    )
    s.box(
        496,
        236,
        410,
        70,
        "基于结果回答的提示词",
        ["last_result 全部行（不超过 200 行）"],
        "llm",
        llm=True,
    )
    s.box(
        496,
        326,
        410,
        70,
        "生成 SQL 的提示词（追问时）",
        ["最近一条有 SQL 的轮次：问题 + SQL"],
        "llm",
        llm=True,
    )
    s.curve("M426,184 C460,184 460,176 492,176", "indigo")
    s.curve("M426,364 C460,364 460,271 492,271", "indigo")
    s.curve("M426,228 C470,240 460,361 492,361", "indigo", dashed=True)
    s.text(496, 430, "限制：引用“第 8 名”这类预览之外的行会改写失败", 12, "#991b1b")
    return s


@fig
def optimizations():
    s = Svg("optimizations", 940, 520)
    s.text(36, 44, "优化点地图：先做左上角", 19, "#0f172a", weight="700")
    s.text(
        36,
        68,
        "编号对应 notebook 第 7 节；橙色＝改 LLM 的用法，靛蓝＝加强 harness；收益是估计",
        13,
        "#64748b",
    )
    x0, y0, W, H = 90, 96, 800, 370
    s.add(f'<rect x="{x0}" y="{y0}" width="{W / 2}" height="{H / 2}" fill="#f0fdf4"/>')
    s.add(
        f'<rect x="{x0}" y="{y0}" width="{W}" height="{H}" fill="none" stroke="#cbd5e1"/>'
    )
    s.add(
        f'<line x1="{x0 + W / 2}" y1="{y0}" x2="{x0 + W / 2}" y2="{y0 + H}" stroke="#e2e8f0" stroke-dasharray="4 4"/>'
    )
    s.add(
        f'<line x1="{x0}" y1="{y0 + H / 2}" x2="{x0 + W}" y2="{y0 + H / 2}" stroke="#e2e8f0" stroke-dasharray="4 4"/>'
    )
    s.text(x0 + 12, y0 + 22, "先做：成本低、收益明确", 12, "#166534", weight="700")
    s.text(x0 + W - 12, y0 + 22, "值得做，需要实验", 12, "#64748b", "end", "700")
    s.text(x0 + W - 12, y0 + H - 12, "成本高或收益未知", 12, "#64748b", "end", "700")
    s.text(x0 + W / 2, y0 + H + 30, "改动成本 →", 13, "#475569", "middle")
    s.add(
        f'<text x="{x0 - 30}" y="{y0 + H / 2}" font-size="13" fill="#475569" text-anchor="middle" transform="rotate(-90 {x0 - 30} {y0 + H / 2})">预期收益 →</text>'
    )
    P = [  # 编号, 成本 0-1, 收益 0-1, 标签, llm?
        ("7.1", 0.12, 0.80, "简单任务关深度思考 / 换小模型", True),
        ("7.2", 0.25, 0.62, "三次扩展合并成一次", True),
        ("7.3", 0.18, 0.47, "结构化输出失败重试一次", True),
        ("7.4", 0.32, 0.33, "只读数据库账号", False),
        ("7.5", 0.58, 0.86, "校验结果是否合理", False),
        ("7.6", 0.62, 0.66, "结果问答让程序计算", False),
        ("7.7", 0.84, 0.74, "生成时可再查表结构", False),
        ("7.8", 0.62, 0.40, "记忆补实体清单", False),
        ("7.9", 0.86, 0.48, "一题多试 / 投票", False),
        ("7.10", 0.70, 0.22, "保存调用记录", False),
        ("7.11", 0.90, 0.13, "提示词固定部分前置", True),
    ]
    for n, cx, cy, lab, is_llm in P:
        x, y = x0 + W * cx, y0 + H * (1 - cy)
        c = "#f59e0b" if is_llm else "#6366f1"
        s.add(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="15" fill="{c}"/>')
        s.text(x, y + 4.5, n, 11 if len(n) > 3 else 12, "#ffffff", "middle", "700")
        right = cx < 0.75
        s.text(
            x + (22 if right else -22),
            y + 5,
            lab,
            12,
            "#334155",
            "start" if right else "end",
        )
    return s


for name, fn in FIGS.items():
    svg = fn()
    title = next(
        p
        for p in svg.parts
        if 'font-size="19"' in p or 'font-size="20"' in p or 'font-size="22"' in p
    )
    aria = title.split(">", 1)[1].rsplit("<", 1)[0]
    (OUT / f"{name}.svg").write_text(svg.render(aria), encoding="utf-8")
print("\n".join(WARN) or "无溢出警告", "\n生成", len(FIGS), "张")
