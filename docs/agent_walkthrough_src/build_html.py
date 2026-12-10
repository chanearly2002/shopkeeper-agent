"""
生成 docs/agent-walkthrough.html：问数 Agent 的图解讲解，章节与 notebooks/agent_walkthrough.ipynb 对应

九张图从 docs/images/agent/ 读取后内嵌，页面不依赖任何外部资源，离线可看
用法：python docs/agent_walkthrough_src/build_html.py
"""

import re
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIG = ROOT / "docs" / "images" / "agent"


def svg(name: str, caption: str) -> str:
    """内嵌一张图；给 id 加前缀，避免多张图的 marker / filter id 冲突"""
    raw = (FIG / f"{name}.svg").read_text(encoding="utf-8")
    raw = re.sub(r'id="(\w+)"', rf'id="{name}-\1"', raw)
    raw = re.sub(r"url\(#(\w+)\)", rf"url(#{name}-\1)", raw)
    raw = re.sub(r' width="\d+" height="\d+"', "", raw, count=1)
    return f'<figure><div class="fig">{raw}</div><figcaption>{caption}</figcaption></figure>'


def quote(text: str, source: str, url: str) -> str:
    """原文引用块"""
    return f'<blockquote><p>“{escape(text)}”</p><cite><a href="{url}">{escape(source)}</a></cite></blockquote>'


def lab(text: str) -> str:
    """指向 notebook 动手环节的提示框"""
    return f'<p class="lab"><b>在 notebook 里动手</b>{text}</p>'


A1 = (
    "Building effective AI agents",
    "https://www.anthropic.com/engineering/building-effective-agents",
)
A2 = (
    "Effective context engineering for AI agents",
    "https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents",
)
A3 = (
    "Writing effective tools for AI agents",
    "https://www.anthropic.com/engineering/writing-tools-for-agents",
)
B1 = (
    "Effective harnesses for long-running agents",
    "https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents",
)
B2 = (
    "Building agents with the Claude Agent SDK",
    "https://claude.com/blog/building-agents-with-the-claude-agent-sdk",
)
B3 = (
    "Demystifying evals for AI agents",
    "https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents",
)

SECTIONS = [
    (
        "s1",
        "1. agent = LLM + harness",
        f"""
<p class="lead">LLM 只做一件事：读一段文字，写一段文字。决定什么时候调用它、给它看什么、怎么检查它写的东西、出错了怎么办、记住什么，这些都是 <b>harness</b>（驾驭 LLM 的程序）。</p>
{svg("llm-harness", "全篇的地图。左边三块在调用前准备输入，右边三块在调用后检查输出，底下三块是所有节点共用的底座。橙色虚线是校验失败时把具体报错交回 LLM 修正。")}
<h3>1.1 这个项目是 workflow，不是自主 agent</h3>
<p>Anthropic 把 agentic 系统分成两类：流程由程序写死的 <b>workflow</b>，和由 LLM 自己决定下一步做什么的 <b>agent</b>。本项目属于前者，LangGraph 的节点和边就是写死的流程。问数的步骤很稳定（找表、写 SQL、检查、执行），用 workflow 换来的是可预测、可评测、每一步都能单独调试。</p>
{quote("Workflows are systems where LLMs and tools are orchestrated through predefined code paths.", *A1)}
{quote("we recommend finding the simplest solution possible, and only increasing complexity when needed.", *A1)}
<h3>1.2 LLM 只出现在 7 个文件里</h3>
<p><code>app/agent/</code> 下调用 LLM 的只有 7 个文件、9 种提示词：三种检索词扩展、过滤表、过滤指标、生成 SQL、修正 SQL，再加上多轮的改写和基于结果回答。每个调用都是同一个形状：<code>提示词模板 | llm | 解析器</code>。LLM 前面是 harness 准备的输入，后面是 harness 写的检查。</p>
<h3>1.3 分数由两者一起决定</h3>
{svg("llm-vs-harness", "同一份 LLM 缓存配对回放，只加了“程序换算相对时间”这一个 harness 功能。竖着比是换模型，横着比是换 harness。")}
<p>弱模型常把“今年”写成 2024 年，日期换成程序来算就不会错；强模型本来就不犯这个错，所以没有提升空间。由此得出判断标准：<b>有确定答案、程序能稳定做对的事，交给 harness；需要理解自然语言的事，交给 LLM。</b></p>
<p>《<a href="https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents">Demystifying evals for AI agents</a>》把 agent harness 定义为让模型能作为 agent 行动的系统，并指出评测一个 agent 时，测的是 harness 和模型合在一起。</p>
{lab("第 1 节：用 ast 扫出所有提示词，读评测结果画出这张对比图。")}
""",
    ),
    (
        "s2",
        "2. 单轮问数：完整跑一次",
        f"""
<p class="lead">单轮问数是一张 13 个节点的图，一次问答调用 LLM 6 次。时间几乎都花在这 6 次调用上，程序节点都是毫秒级。</p>
{svg("single-turn", "单轮问数图。橙色圆点表示调用 LLM 的节点。虚线框标出三种 workflow 模式：并行分段（四路召回）、并行（两个过滤）、评估-优化（校验与修正）。")}
<table><thead><tr><th>模式</th><th>在这张图里</th></tr></thead><tbody>
<tr><td>提示链 prompt chaining</td><td>扩写检索词 → 选择表和指标 → 写 SQL，中间夹着程序做的合并、补全</td></tr>
<tr><td>并行 · 分段 sectioning</td><td>四路召回同时进行，合并节点汇总</td></tr>
<tr><td>评估-优化 evaluator-optimizer</td><td>生成 → 校验 → 修正，评估者是程序，不是 LLM</td></tr>
</tbody></table>
<p>在 notebook 里挂一个 LangChain 回调，就能按节点记下每次调用的提示词长度、token 和耗时。录制时有两个发现：</p>
<ul>
<li>检索词扩展只输出几十个字符，但默认开启了深度思考，每次产生上千个输出 token，耗时十几秒；四路召回要等最慢的一路。</li>
<li>过滤表的提示词最长（要看全部候选表结构），生成 SQL 时上下文已经被缩短了。</li>
</ul>
{lab('第 2 节：用 stream_mode=["updates", "custom"] 运行真实的图，记下每个节点的输出、完成时间和 LLM 调用。')}
""",
    ),
    (
        "s3",
        "3. 逐层拆解单轮的 harness",
        f"""
<h3>3.1 抽取关键词：纯程序，而且必须确定</h3>
<p>jieba 分词加词性过滤，再把原问题整句加进去兜底。去重用 <code>dict.fromkeys</code> 而不是 <code>set</code>：<code>set</code> 的顺序随每个进程的哈希种子变化，会让提示词每次启动都不一样，评测不可复现，LLM 缓存也回放不了。<b>凡是进入提示词的东西，顺序都要由程序确定。</b></p>
<h3>3.2 三路召回：程序检索，LLM 只负责扩写检索词</h3>
<p>用户说“卖了多少钱”，库里的字段描述写的是“支付金额”。LLM 把问题扩写成一组检索词，程序拿去查 Qdrant（字段、指标）和 Elasticsearch（取值）。这是 <b>augmented LLM</b> 里的“检索”。</p>
{quote("In certain settings, the most effective agents might employ a hybrid strategy, retrieving some data up front for speed", *A2)}
{quote("Semantic search is usually faster than agentic search, but less accurate, more difficult to maintain, and less transparent.", *B2)}
<p>本项目只做推理前的一次性召回：召回漏掉的字段，后面再也补不回来。要不要让模型自己“再查一次”，见第 7 节。</p>
<h3>3.3 业务知识：术语精确匹配，示例按相似度召回</h3>
<p>术语只有十个，用字符串包含来匹配，命中了什么、为什么命中，一眼就能看清。示例刻意与评测题错开年份和实体，避免评测测成“抄示例”。</p>
{quote("we recommend working to curate a set of diverse, canonical examples", *A2)}
<h3>3.4 合并：把“检索找不到、但必须知道”的东西按规则补上</h3>
<p>补进来的有：指标依赖的字段、命中的真实取值、术语里写到的字段、<b>候选表之间缺的中间表</b>、每张表的主外键。中间表按外键图找带权最短路：从维度表往下展开代价更高，这样就不会选经由店铺扇出的那条路。这是一个有标准答案的问题，交给程序。</p>
<h3>3.5 过滤：LLM 只说“保留哪些名字”，程序负责裁剪</h3>
{svg("context-funnel", "一次运行的实测。召回宁多勿少，合并时还会再加字段，过滤时 LLM 选出真正用到的，程序按名字裁剪。")}
{quote("finding the smallest possible set of high-signal tokens that maximize the likelihood of some desired outcome", *A2)}
<p>让模型重写一份表结构，它可能改错字段名、漏掉 <code>ref</code>；只让它返回名字，最坏情况是选错，结构不会被写坏。输出不是合法 JSON 时保留全部候选、照常往下走，过滤只是锦上添花。</p>
{quote("Tools are a new kind of software which reflects a contract between deterministic systems and non-deterministic agents.", *A3)}
<h3>3.6 补充上下文：模型容易算错的，程序先算好</h3>
<p>今天的日期、“本月”“去年同期”换算成的具体日期范围、数据库版本。“最近卖得怎么样”这种没说长度的不换算，留给多轮反问。提示里不写具体字段名：第一版写了，强模型反而因此用错了日期字段。</p>
<h3>3.7 生成 SQL：所有准备汇进一个提示词</h3>
<p>提示词的【任务要求】只写通用原则（只用给定的表、按 <code>ref</code> 关联、注意表的粒度）；具体口径放在指标定义和术语里，按问题召回。新功能的占位符（参考 SQL、相对时间）为空时，提示词与原来<b>逐字节相同</b>，旧的评测基线和缓存都不受影响。</p>
{quote("The right altitude is the Goldilocks zone between two common failure modes.", *A2)}
<h3>3.8 校验与修正：评估者是程序</h3>
{svg("validate-loop", "三层检查都是程序。不通过时把报错原文写进 State，修正节点带着完整上下文和报错改 SQL，改完再查一遍。")}
{quote("The best form of feedback is providing clearly defined rules for an output, then explaining which rules failed and why.", *B2)}
{quote("This is generally not a very robust method, and can have heavy latency tradeoffs", "Building agents with the Claude Agent SDK（谈 LLM 当裁判）", B2[1])}
<p>局限也很清楚：这个循环只能发现“执行不了”和已知的写法问题，发现不了<b>能执行但数不对</b>的 SQL。</p>
<h3>3.9 执行与护栏</h3>
<p>执行前再做一次只读检查，执行时有超时和行数上限。写操作根本到不了数据库，而不是靠提示词里一句“禁止写操作”。这就是 <b>poka-yoke</b>（防错设计）。但数据库账号本身仍有写权限，护栏只有程序这一层。</p>
{lab("第 3 节：关掉检索词扩展比较召回结果；用中间表算法跑一个例子；还原生成节点实际收到的提示词；给一条有两处错误的 SQL，看校验循环怎么修好它。")}
""",
    ),
    (
        "s4",
        "4. 最小 harness 对比",
        """
<p class="lead">只用同一个 LLM 和向量库写一个 60 行的问数流程：检索字段 → 拼表结构 → 生成 → EXPLAIN 不过就改一次。没有指标定义、术语、中间表、过滤、日期、语义检查。</p>
<p>在三道业务口径陷阱题上和完整版比：“销售额”指什么（术语）、类目销售额会不会重复计算（粒度）、订单到类目要经过哪两张中间表（关联路径）。重点看最小版<b>错在哪</b>：每一种错都对应完整版里的某个 harness 部件。</p>
<p>notebook 里那次运行：最小版 3 题对 1 题，完整版 3 题全对。最小版把“销售额”当成按下单日期筛选的明细金额；毛利题只召回到 <code>dim_sku.cost_price</code>，干脆回答“缺少字段、无法计算”；类目销售额题碰巧答对。同一个类目问题换成“支付金额”的说法，最小版就因为没召回到类目表而放弃：不扩展检索词，召回随措辞摇摆。</p>
<p>还有一个更重要的观察：<b>最小版答错时，SQL 通常也能执行。</b>当前基线里 glm-5.3-flash 的失败全部是“能执行但结果不符”，没有一次是执行不了。这类错误要靠上游的上下文预防，校验循环拦不住。</p>
<p class="lab"><b>在 notebook 里动手</b>第 4 节：跑对比表，然后按练习逐个给最小版加上 harness 部件，记下哪道题在哪一步变对。</p>
""",
    ),
    (
        "s5",
        "5. 多轮问数",
        f"""
<p class="lead">LLM 不记得上一句话。用户说“第一名的按月拆开看”，“第一名”是谁、上一轮查的是什么，都得由 harness 记下来，并在下一轮挑出来交给模型。</p>
{quote("each new session begins with no memory of what came before", *B1)}
{svg("session-graph", "会话图在单轮图外面套了一层：先把输入改写成独立问题并判断意图，再分流。单轮图一行没改，单轮评测基线也不受影响。")}
<p>这是 <b>routing</b>（路由）模式：意图由 LLM 判断，分流由程序的条件边完成。基于结果回答答不了时退回查库，失败时有退路。</p>
<h3>5.1 反问：interrupt 与恢复</h3>
{svg("clarify-sequence", "一次反问跨两个请求。第一个请求停在反问节点，状态存进检查点；第二个请求带着 Command(resume=回答) 进来，这个节点从头再执行一次。")}
<p>写节点时要注意：<code>interrupt()</code> 之前的代码会执行两次。首轮默认不改写，只有“最近”“这段时间”这类没说长度、又没有明确时间的问题，才多花一次调用让模型判断要不要反问。这个粗筛是正则，交给程序。</p>
<h3>5.2 记什么、给模型看什么</h3>
{svg("memory", "左边是检查点里存的，右边是下一轮交给 LLM 的。历史只留结果前 5 行，最近 3 轮进改写提示词。上一轮的完整结果只给“基于结果回答”用。")}
{quote("Structured note-taking, or agentic memory, is a technique where the agent regularly writes notes persisted to memory", *A2)}
<p>history 就是一份结构化笔记：每轮固定记几个字段，而不是把原始对话塞回去。代价是引用“第 8 名”这类预览之外的行会失败。</p>
<p class="lab"><b>在 notebook 里动手</b>第 5 节：手写一个三节点的简化会话图，看 reducer 和 checkpointer 怎么工作；再在真实会话图里连问四句，依次触发追问、基于结果回答、反问和恢复。</p>
""",
    ),
    (
        "s6",
        "6. 总账",
        """
<table><thead><tr><th>harness 部件</th><th>本项目</th><th>对应原则</th><th>现状</th></tr></thead><tbody>
<tr><td>编排</td><td>LangGraph 固定流程</td><td>简单优先</td><td class="ok">可预测、可评测</td></tr>
<tr><td>检索</td><td>推理前一次性召回</td><td>推理前与即时检索可以混用</td><td class="warn">漏掉的补不回来</td></tr>
<tr><td>精简</td><td>LLM 选，程序裁</td><td>最小的高信号集合</td><td class="ok">缩到约四分之一</td></tr>
<tr><td>知识</td><td>指标、术语、示例按需进入</td><td>合适的高度、典型示例</td><td class="ok">提示词保持通用</td></tr>
<tr><td>程序代劳</td><td>日期、关联路径、只读</td><td>确定的事不交给模型</td><td class="ok">弱模型提升明显</td></tr>
<tr><td>验证</td><td>只读、EXPLAIN、语义检查</td><td>规则反馈最好</td><td class="warn">抓不住能执行的错</td></tr>
<tr><td>护栏</td><td>超时、行数、次数上限</td><td>防错设计</td><td class="warn">账号仍有写权限</td></tr>
<tr><td>结构化输出</td><td>宽松解析，失败降级</td><td>可执行的错误信息</td><td class="warn">失败时不重试</td></tr>
<tr><td>记忆</td><td>检查点、结构化历史</td><td>结构化笔记、压缩</td><td class="warn">预览之外引用不到</td></tr>
<tr><td>观测</td><td>SSE 事件、日志</td><td>先看清输出</td><td class="warn">没有调用记录</td></tr>
<tr><td>评测</td><td>执行结果比对、配对回放</td><td>pass^k、读 transcript</td><td class="warn">每题只试一次</td></tr>
</tbody></table>
""",
    ),
    (
        "s7",
        "7. 优化点",
        f"""
{svg("optimizations", "按改动成本和预期收益摆放。左上角的四条证据明确、改动小，先做。")}
<table><thead><tr><th>#</th><th>优化</th><th>依据</th><th>怎么验证</th></tr></thead><tbody>
<tr><td>7.1</td><td>检索词扩展、过滤关掉深度思考或换小模型</td><td>实测扩展只输出几十字符却耗时十几秒；routing 模式</td><td>准确率不降、平均耗时下降</td></tr>
<tr><td>7.2</td><td>三次检索词扩展合并成一次调用</td><td>三次输入完全相同</td><td>平均调用次数 6 → 4，准确率不降</td></tr>
<tr><td>7.3</td><td>结构化输出失败时带错误重试一次，或用 JSON 模式</td><td>现在失败直接降级；可执行的错误信息</td><td>降级事件数接近 0</td></tr>
<tr><td>7.4</td><td>问数用只读数据库账号</td><td>护栏不该只有一层</td><td>写语句被数据库拒绝</td></tr>
<tr><td>7.5</td><td>校验结果是否合理（空结果、整列 NULL、比率越界）</td><td>强模型的失败全是“能执行但数不对”；agent 循环要验证工作</td><td>trap 写法被拦下的比例；标准答案零误报</td></tr>
<tr><td>7.6</td><td>基于结果回答时由程序计算</td><td>与程序换算日期同一条经验</td><td>结果问答按数值判分</td></tr>
<tr><td>7.7</td><td>生成时允许再查表结构、取值（最多 2 次）</td><td>混合检索策略</td><td>只在判为“召回”出错的题上对比</td></tr>
<tr><td>7.8</td><td>记忆补一份实体清单</td><td>结构化笔记</td><td>新增引用预览之外排名的对话</td></tr>
<tr><td>7.9</td><td>评测一题多试，报告 pass^k；作答可投票</td><td>弱模型同配置重跑，十来次作答判定翻转</td><td>pass^k 与单次准确率对比</td></tr>
<tr><td>7.10</td><td>按请求保存调用记录（transcript）</td><td>不读 transcript 就不知道评分是否可靠</td><td>前端能点开每次调用</td></tr>
<tr><td>7.11</td><td>提示词固定部分前置</td><td>平台的前缀缓存</td><td>需要重建基线和缓存</td></tr>
</tbody></table>
{quote("Agents that can check and improve their own output are fundamentally more reliable", *B2)}
{quote("pass@k measures the likelihood that an agent gets at least one correct solution in k attempts", *B3)}
<p><b>不建议</b>把整个流程改成自主 agent：失败主要来自口径和生成，不是流程走不通，自主循环会带来更多调用、更难评测。</p>
""",
    ),
    (
        "s8",
        "8. 参考文献",
        """
<ul class="refs">
<li><a href="https://www.anthropic.com/engineering/building-effective-agents">Building effective AI agents</a> · 2024-12-19 · workflow 与 agent、五种模式、三条原则、poka-yoke</li>
<li><a href="https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents">Effective context engineering for AI agents</a> · 2025-09-29 · 有限的上下文、合适的高度、即时检索、压缩、结构化笔记</li>
<li><a href="https://www.anthropic.com/engineering/writing-tools-for-agents">Writing effective tools for AI agents — with agents</a> · 2025-09-11 · 工具是契约、可执行的错误信息</li>
<li><a href="https://claude.com/blog/building-agents-with-the-claude-agent-sdk">Building agents with the Claude Agent SDK</a> · 2025-09-29 · 收集上下文 → 行动 → 验证、规则反馈</li>
<li><a href="https://www.anthropic.com/engineering/effective-harnesses-for-long-running-agents">Effective harnesses for long-running agents</a> · 2025-11-26 · harness、跨会话没有记忆</li>
<li><a href="https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents">Demystifying evals for AI agents</a> · 2026-01-09 · agent harness 的定义、pass@k 与 pass^k</li>
</ul>
<p class="note">引号内均为原文摘录，2026-12-10 核对。</p>
""",
    ),
]

nav = "".join(f'<a href="#{sid}">{escape(t)}</a>' for sid, t, _ in SECTIONS)
body = "".join(
    f'<section id="{sid}"><h2>{escape(t)}</h2>{html}</section>'
    for sid, t, html in SECTIONS
)

PAGE = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>问数 Agent 图解</title>
<meta name="claude:search" content="电商问数 NL2SQL Agent 的图解讲解页，从 agent = LLM + harness 的角度拆解单轮问数和多轮会话。九张流程图配文字说明，引用 Anthropic 官方文章，最后列出按优先级排序的优化点。与 notebook 代码精读配套阅读。">
<style>
/* VOICE 工作文档，供自学对照
   IDEA 一份把机器拆开讲的技术说明书：每节一句结论、一张图、几段话
   PICTURE 九张流程图，每节一张，白底卡片
   COLOUR 羊皮纸底、墨色字、苔绿强调、黄铜点缀（项目前端的主题色）
   TYPE 系统中文黑体，代码用等宽
   LAYOUT 宽屏左侧目录固定、右侧正文；窄屏目录变成横向滚动条 */
:root{{color-scheme:light dark;--bg:light-dark(#f7f1e8,#1d1b18);--ink:light-dark(#20201d,#ece6dc);--soft:light-dark(#5b5750,#b9b2a6);--moss:light-dark(#2f6b4f,#7fc4a0);--brass:light-dark(#b48638,#d9b26a);--card:light-dark(#fffdf9,#26231f);--line:light-dark(#e4dccf,#3a352f);--tomato:#d64e3a}}
:root[data-theme=light]{{color-scheme:light}}:root[data-theme=dark]{{color-scheme:dark}}
*{{box-sizing:border-box;min-width:0}}
html{{scroll-behavior:smooth}}
body{{margin:0;background:var(--bg);color:var(--ink);font:16px/1.7 "PingFang SC","Microsoft YaHei","Noto Sans CJK SC","Noto Sans SC",system-ui,sans-serif;overflow-x:clip}}
header{{padding:clamp(28px,5vw,56px) max(5vw,16px) 24px;border-bottom:1px solid var(--line)}}
header h1{{font-size:clamp(30px,4.6vw,46px);line-height:1.08;letter-spacing:-.02em;margin:0 0 14px}}
header p{{max-width:62em;margin:0;color:var(--soft)}}
header .pair{{margin-top:14px;color:var(--ink)}}
.wrap{{display:grid;grid-template-columns:minmax(0,1fr);max-width:1240px;margin:0 auto;padding:0 max(4vw,16px)}}
nav{{display:flex;gap:6px;overflow-x:auto;padding:12px 0;position:sticky;top:0;background:var(--bg);border-bottom:1px solid var(--line);z-index:2}}
nav a{{flex:none;white-space:nowrap;color:var(--soft);text-decoration:none;font-size:14px;padding:4px 10px;border-radius:999px}}
nav a:hover{{color:var(--ink);background:var(--card)}}
@media(min-width:1000px){{.wrap{{grid-template-columns:200px minmax(0,1fr);gap:40px}}nav{{flex-direction:column;align-self:start;top:16px;border:0;padding-top:32px}}nav a{{white-space:normal}}}}
main{{max-width:960px;padding-bottom:64px}}
section{{padding-top:36px;border-bottom:1px solid var(--line);padding-bottom:28px}}
h2{{font-size:28px;line-height:1.2;margin:0 0 12px;letter-spacing:-.01em}}
h3{{font-size:19px;margin:28px 0 6px;color:var(--moss)}}
p,li{{max-width:46em}}
.lead{{font-size:18px}}
code{{font:14px/1.4 ui-monospace,Consolas,"SF Mono",monospace;background:var(--card);border:1px solid var(--line);border-radius:4px;padding:0 4px;overflow-wrap:anywhere}}
figure{{margin:20px 0}}
.fig{{background:#fff;border-radius:14px;border:1px solid var(--line);overflow-x:auto}}
.fig svg{{display:block;width:100%;height:auto;min-width:560px}}
figcaption{{font-size:14px;color:var(--soft);margin-top:8px;max-width:56em}}
blockquote{{margin:16px 0;padding:10px 16px;border-left:3px solid var(--brass);background:var(--card);border-radius:0 8px 8px 0;max-width:46em}}
blockquote p{{margin:0;font-style:italic}}
cite{{display:block;font-size:13px;font-style:normal;margin-top:4px}}
a{{color:var(--moss)}}
.lab{{border:1px dashed var(--moss);border-radius:10px;padding:10px 14px;background:var(--card)}}
.lab b{{color:var(--moss);margin-right:8px}}
.scroll{{overflow-x:auto}}
table{{border-collapse:collapse;width:100%;margin:16px 0;font-size:15px;background:var(--card)}}
th,td{{border-bottom:1px solid var(--line);padding:8px 10px;text-align:left;vertical-align:top}}
th{{font-size:14px;color:var(--soft);font-weight:600}}
td.ok{{color:var(--moss)}}td.warn{{color:var(--brass)}}
.refs li{{margin-bottom:6px}}
.note{{font-size:14px;color:var(--soft)}}
@media(max-width:600px){{table{{font-size:13px}}th,td{{padding:6px 4px}}.lead{{font-size:17px}}}}
</style>
</head>
<body>
<header>
<h1>问数 Agent 图解：agent = LLM + harness</h1>
<p>拆解 <code>app/agent/</code> 的单轮问数和多轮会话：每一步是 LLM 在做，还是程序在做，为什么这样分工；对照 Anthropic 官方文章的理论，最后给出按优先级排序的优化点。</p>
<p class="pair">配套 notebook：<code>notebooks/agent_walkthrough.ipynb</code>，章节编号一一对应。这里看图建立直观印象，那里运行真实的图动手验证。</p>
</header>
<div class="wrap">
<nav>{nav}</nav>
<main>{body.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")}</main>
</div>
</body>
</html>
"""

(ROOT / "docs" / "agent-walkthrough.html").write_text(PAGE, encoding="utf-8")
print("写出", ROOT / "docs" / "agent-walkthrough.html", len(PAGE), "字符")
