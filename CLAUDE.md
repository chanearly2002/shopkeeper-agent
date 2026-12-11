# CLAUDE.md

本文件为 Claude Code 在本仓库中工作时提供指引。

## 项目定位

「电商问数」是一个 NL2SQL 智能问数 Agent：用户用自然语言提问，系统先从元数据知识库召回相关字段、指标、字段取值，再由 LLM 分步过滤上下文、生成 SQL、校验、修正并在教学数仓上执行，过程通过 SSE 流式推给前端。同一会话里的追问会先结合上文改写成独立问题再走单轮流程；针对上一轮结果的提问直接基于结果回答，信息不足时先反问用户（多轮会话图）。

- 后端：Python 3.14 + FastAPI + LangGraph + LangChain + SQLAlchemy(async)，依赖用 `uv` 管理
- 前端：React 19 + Vite + Tailwind CSS 3 + TypeScript，依赖用 `pnpm` 管理（位于 `frontend/`）
- 基础设施（`docker/docker-compose.yaml`）：MySQL 8（`meta` 元数据库 + `dw` 教学数仓）、Qdrant、Elasticsearch 8.19 + IK 分词、Kibana、TEI Embedding（`bge-large-zh-v1.5`，1024 维）
- 本仓库基于 `didilili/shopkeeper-agent` 二次开发，只有 `main` 分支；上游的教程章节分支不在这里
- 有单元测试（`tests/`）、业务口径陷阱评测集、多轮追问评测集与评测 runner（`evals/`），还没有 CI；代码注释、日志、Prompt、前端文案全部是中文
- README 架构图：`docs/images/*.svg`
- Agent 代码讲解（学习材料，两份对照看）：`notebooks/agent_walkthrough.ipynb`（动手跑真实问数图和会话图，按 agent = LLM + harness 拆解，对照 Anthropic 官方文档，末尾列出优化点）和图解页 `docs/agent-walkthrough.html`（同样的章节，九张图内嵌，离线可看）；图在 `docs/images/agent/*.svg`，图和 HTML 都由 `docs/agent_walkthrough_src/`（`draw_figures.py` → `build_html.py`，只用标准库）生成，不要手改生成物
- 设计文档：`docs/design/dw-schema-v2.md`（数仓）、`eval-and-multiturn.md`（评测与多轮初版方案）、`borrowing-and-roadmap.md`（开源借鉴评估、多轮 checkpointer 方案与实施进度、后续路线）、`session-and-clarify.md`（会话持久化、前端历史会话、反问能力改进，**最新**）
- 定位是本人本地使用（含 Windows + Docker）：不考虑多用户、账号和权限隔离；会话持久化在本地 SQLite 文件 `data/agent.sqlite`（已 gitignore，删掉即清空全部历史）

## 常用命令

```bash
# 后端
uv sync                                        # 安装依赖（会自动拉取 Python 3.14）
cp .env.example .env                           # 填入 LLM_API_KEY（必需，见下方“陷阱”）
docker compose -f docker/docker-compose.yaml up -d
uv run python -m app.scripts.generate_dw_data  # 重建 dw 的表并写入生成数据（固定种子，约 17 秒；--scale small 更快）
uv run python -m app.scripts.export_dw_sql     # 导出固定 SQL 快照 docker/snapshot/dw_snapshot.sql.gz（不连库；--database 换库名）
gunzip -c docker/snapshot/dw_snapshot.sql.gz | docker exec -i mysql mysql -uroot -pdili123   # 不用 Python 直接导入同样的数据
uv run python -m app.scripts.build_meta_knowledge -c conf/meta_config.yaml   # 构建元数据知识库（幂等，可重复运行；同时写入业务术语和 conf/sql_examples.yaml 的示例）
uv run python -m app.scripts.build_meta_knowledge -c conf/meta_config.yaml --reset  # 先清空全部知识库再构建
uv run fastapi dev main.py                     # 启动后端，POST http://127.0.0.1:8000/api/query；会话列表 GET /api/sessions（首次启动自动建 data/agent.sqlite）

uv run ruff check --fix .                      # lint（规则 E/F/I，忽略 E501）
uv run ruff format .                           # 格式化（行宽 88）
uv run pytest                                  # 单元测试（不依赖外部服务，含评测集静态检查）
uv run python -m evals.check_dataset           # 在数仓上校验评测题与 few-shot 示例：标准 SQL 有结果、错误写法结果不同、示例无泄漏（需 MySQL）
uv run python -m evals.runner                  # 问数 Agent 答题打分（需全部服务和 LLM）；--predictor gold/trap 自检打分逻辑，见 evals/runner.py 文件头
uv run python -m evals.runner --multiturn teacher   # 多轮评测（默认 evals/datasets/multiturn.yaml）；free 为整段自由对话
uv run python -m evals.runner --diagnose       # 答错的单轮作答再做干预实验，推断错在召回、过滤、生成还是偶然（额外调用 LLM）
uv run python -m evals.diagnose evals/results/glm-5.3-flash/evalfix   # 给已有评测结果补错误类型和结构差异（只连 MySQL，不调用 LLM）；--write 写回结果文件（新增变异算子后重新归因）
uv run python -m evals.rescore evals/results/*/*      # 改了判分规则后用当前规则重新判分（只连 MySQL，不调用 LLM，两个方向的变化都列出）；--write 写回结果文件
uv run python -m evals.check_dataset -d evals/datasets/multiturn.yaml --per-category 0   # 校验多轮评测题（每一轮都检查）
uv run python -m evals.runner -d evals/datasets/analytics.yaml --paraphrases   # 复杂分析题（窗口函数、同期群等）；校验用 check_dataset -d ... --per-category 0
LLM_MODEL=glm-4.5-air LLM_THINKING=false uv run python -m evals.runner --llm-cache evals/.cache/glm-4.5-air.sqlite   # 换模型 / 关闭深度思考做对照
LLM_MODEL=glm-4-9b LLM_TEMPERATURE=0.01 uv run python -m evals.runner --llm-cache evals/.cache/glm-4-9b.sqlite   # 小模型对照（glm-4-9b 不接受温度 0）

# 单独调试
uv run python -m app.agent.graph               # 不经 HTTP 跑一遍完整问数图（问题写死在文件末尾）
uv run python -m app.agent.session_graph       # 不经 HTTP 在同一会话里连续问两轮（问题写死在文件末尾）
uv run python -m app.agent.llm                 # 验证 LLM 配置
uv run python -m app.clients.mysql_client_manager      # 各 client manager 都带 __main__ 冒烟脚本
uv run python -m app.clients.embedding_client_manager

# notebook（数仓探查、评测教程）
uv sync --group notebook                       # 安装 pandas、ipykernel、mysql-connector（不在默认的 dev 组里）

# 前端
cd frontend && pnpm install
pnpm dev                                       # http://localhost:5173，/api 代理到 127.0.0.1:8000
pnpm lint                                      # 仅 tsc --noEmit，没有 ESLint
pnpm build
```

Embedding 模型需要先下载到挂载目录（已被 gitignore）：
`uv run hf download BAAI/bge-large-zh-v1.5 --local-dir docker/embedding/bge-large-zh-v1.5`

提交前可选 `pre-commit`（ruff check --fix + ruff format + 基础文件检查）。

## 架构

### 两条主线

| 主线 | 入口 | 核心 |
| --- | --- | --- |
| 离线：元数据知识库构建 | `app/scripts/build_meta_knowledge.py` | `MetaKnowledgeService.build()` 读取 `conf/meta_config.yaml` |
| 在线：自然语言问数 | `main.py` → `app/api/routers/query_router.py` | `QueryService.query()` 按 `thread_id` 驱动 `app/agent/session_graph.py`，其中 `run_pipeline` 调用单轮图 `app/agent/graph.py` |
| 在线：历史会话 | `main.py` → `app/api/routers/session_router.py` | `SessionSQLiteRepository` 读写展示记录，删除时连同检查点一起删 |

离线构建把 `meta_config.yaml` 里声明的表/字段/指标/术语，以及 `conf/sql_examples.yaml` 的已验证问答示例写入三处（构建前先用 `validate_meta_config` 检查：外键必须有 `ref` 且指向存在的字段、指标依赖的字段必须存在，不通过直接报错，不会清库）：

- **Meta MySQL**（`table_info` / `column_info` / `metric_info` / `column_metric`）：权威的结构化元数据。字段的 `type` 和 `examples`（10 个去重样例值，日期转 ISO 字符串、Decimal 转 float）是构建时从 DW 实查补齐的；外键的关联目标存在 `column_info.ref_column`（ORM 属性名 `ref`）
- **Qdrant**：`column_info_collection`、`metric_info_collection`（名字来自配置）。每个字段/指标拆成多个 point（名称、描述、每个别名各一个），payload 是完整实体，point id 由 `实体 id + 文本` 经 uuid5 确定性生成
- **Qdrant** `term_collection` / `sql_example_collection`：业务术语和已验证问答示例，都以配置文件为准整体替换（先删集合再写）；示例的 `tables` 是解析 SQL 得到的物理表
- **Elasticsearch** `value_index`（名字来自配置）：只同步 `sync: true` 的字段的全部去重取值（跳过 NULL 和空串），`value` 用 `ik_max_word` 分词

构建是幂等的：配置里出现的表/指标会整体替换——先删这些表的旧字段、这些指标的旧依赖、对应实体的旧向量点和旧取值，再写入。配置里**整张删掉**的表或指标不会被自动清理，需要 `--reset`。

### 分层与依赖方向

```
api (router/schemas/dependencies/lifespan)
  └─ services (QueryService / MetaKnowledgeService)
       ├─ agent (graph / state / context / nodes / llm)
       └─ repositories (mysql/meta, mysql/dw, qdrant, es, sqlite)
            ├─ clients (*_client_manager：模块级单例，显式 init()/close())
            ├─ models (SQLAlchemy ORM，仅 meta 库)  ←mappers→  entities (dataclass 业务实体)
            └─ conf (OmegaConf + dataclass，导入即加载)
```

- Repository 之上只流转 `entities`，ORM 模型不出仓储层，转换走 `repositories/mysql/meta/mappers/`
- 事务边界由 Service 决定（`async with repo.session.begin()`），Repository 的 `save_*` 只 `add_all` / `merge`，不提交
- 客户端是应用级单例（`lifespan` 里 init/close）；MySQL Session 是请求级（`dependencies.py` 用 `Depends` 组装），Repository 每次请求新建
- SQLite（`app/clients/sqlite_client_manager.py`）打开同一个文件的两个连接并开启 WAL：一个给 `AsyncSqliteSaver`（检查点，自己管理事务），一个给 `SessionSQLiteRepository`（展示记录，写完即提交），避免一个连接上交错的事务互相提交对方的半截写入。`lifespan` 里 `init()` → `ensure_schema()` → `use_checkpointer(saver)` 编译带持久化的会话图

### 多轮会话图（`app/agent/session_graph.py`）

```
START ─ contextualize ─┬─(clarify)──────────────── ask_clarification ─(interrupt / resume)─► contextualize
                       ├─(result_qa 且有 last_result)─ answer_from_result ─┬─(答出)───► remember ─ END
                       │                                                  └─(答不了)─► run_pipeline
                       └─(其他)──────────────────────────────────────────────────────► run_pipeline ─► remember
checkpointer 按 thread_id 保存，也是 interrupt 暂停 / 恢复的前提：
HTTP 服务用 AsyncSqliteSaver（data/agent.sqlite），调试脚本和多轮评测用进程内的 InMemorySaver
```

| 节点 | 做什么 |
| --- | --- |
| `contextualize` | 每轮先清空本轮字段（sql / result_preview / error / answer）；结合最近 `conversation.history_turns` 轮历史，把本轮输入改写成独立问题并判断意图（`new` / `followup` / `result_qa` / `clarify`，常量在 `app/core/conversation.py`），非 clarify 时发 `rewrite` 事件；**首轮默认跳过 LLM**，例外是 `needs_first_turn_check`（`app/core/conversation.py`）为真的首轮——有“最近 / 近期 / 这段时间 / 一段时间”这类没给长度的时间说法、又没有任何明确时间（年份、今年 / 去年、本月、N 月、本周、Q1、最近 N 天、近三个月、半年等），才多花一次调用让模型判断要不要反问（`conversation.contextualize_first_turn` 打开后所有首轮都改写）；用户回答过反问时把回答以“（补充：……）”拼在原话后再改写，且不允许再次 clarify，此时即使判为 `new` 也采用模型合并后的问题（`parse_rewrite(..., clarified=True)`，否则“（补充：……）”会原样进入单轮流程）；LLM 输出不合法时退回“原话当新问题”并发 `status: error`，不中断。同时确定会话的 `today` |
| `ask_clarification` | `interrupt({"question", "options"})` 暂停；`Command(resume=回答)` 恢复后写 `clarification`、`clarified=True`，回到 `contextualize`。恢复时本节点会**重新执行**，`interrupt()` 之前的代码跑两次（分属提问和回答两个请求的事件流） |
| `answer_from_result` | `result_qa` 且 `last_result` 存在时，用上一轮完整结果（≤ `conversation.answer_max_rows` 行、未截断）让 LLM 直接回答（JSON `{answerable, answer}`），发 `answer` 事件；答不了、格式不对或报错时 `answer=None`，退回 `run_pipeline` |
| `run_pipeline` | 以 `standalone` 和 `today` 调用单轮图（`stream_mode=["custom","values"]`），原样转发单轮图的事件；`followup` 时把最近一条有 SQL 的轮次的问题和 SQL 作为 `reference` 传给 `generate_sql`；结果不大时整份写进 `last_result`；单轮流程抛异常时发 `error` 事件、把错误记进本轮，**不向外抛**，会话照常进入 `remember` |
| `remember` | 追加一轮 `Turn`（原话、改写、意图、SQL、结果预览、直接回答、反问后的补充、错误、today） |

- **checkpointer 只挂在会话图上**：单轮图用 `compile(checkpointer=False)` 编译，作为子图被调用时也不会继承外层 checkpointer（不写 `run_pipeline:*` 命名空间的检查点）。不要去掉这个参数，否则召回结果、表结构等大对象每一步都会写进检查点
- `SessionState.history` 有 `operator.add` reducer，只追加；其余字段是“本轮”数据，由 `contextualize` 在每轮开头清空（`clarified` / `clarification` 由 `QueryService` 的新一轮输入重置），新增本轮字段时也要每轮清空，否则会串到下一轮；`last_result` 例外，只由 `run_pipeline` 更新，跨轮保留
- 会话历史里每轮只存结果预览（`summarize_result`：列名、行数、前 `conversation.result_preview_rows` 行，值转成基础类型）；完整结果只保留最近一次查库的（`last_result`），给 `answer_from_result` 用
- **参考 SQL 不改变单轮提示词**：`generate_sql.prompt` 里 `{reference}` 紧挨在示例和任务要求之间，为空串时提示词与原来逐字节相同，单轮基线和 LLM 缓存都不受影响（已用缓存验证 52/52 命中）
- 会话停在反问处时：带 `resume` 的请求从暂停处恢复；不带 `resume` 的新问题会丢弃这次反问、从 START 开始新的一轮；没有待回答的反问却带了 `resume` 时，`QueryService` 先用 `aget_state` 检查并返回错误事件（否则图会以空输入运行而报错）
- 客户端中途断开时本轮不会进入 `remember`，检查点停在 `run_pipeline` 之前；下一次带新输入调用会从 START 重新开始，不需要清理；断开的这次请求也不写展示记录
- 反问规则（`prompts/contextualize_question.prompt`）：没给长度的时间说法（“最近”“这段时间”），即使上文有明确时间也要反问；“它 / 这个 / 那个”默认指最近一轮的对象，只有**最近一轮的结果里**有多个候选、用户又没说是哪一个时才反问，更早轮次里出现过的对象不算候选；比较基准不明确时反问。few-shot 统一用 2024 年、与评测题不同的实体

### 会话持久化与历史会话

- **检查点**：`AsyncSqliteSaver` 写在 `conversation.sqlite_path`（默认 `data/agent.sqlite`，相对路径按项目根目录解析，启动时自动建目录）。服务重启后会话还在，停在反问处的会话也能接着回答。没有自动过期，删除会话时用 `adelete_thread` 删掉全部检查点
- **展示记录**：检查点是给图恢复执行用的（序列化二进制、一轮好几份、结果只留 5 行预览），不适合渲染页面。同一个 SQLite 文件里另有两张表，由 `QueryService` 在请求**正常结束**时写入：`chat_session (thread_id, title, created_at, updated_at, exchange_count)`、`chat_exchange (thread_id, seq, user_text, is_resume, payload_json, created_at)`。一次请求 = 一条 exchange，`payload_json` 是这次推给前端的事件序列（`app/core/session_record.py` 的 `compact_events`：去掉 `session` 事件，结果行最多 `conversation.saved_result_rows` 行、超出时加 `saved_truncated: true`，取值按 SSE 同样的 `json.dumps(default=str)` 规则转换，恢复出来的表格与当时逐字相同）。`created_at` 是请求开始的时间，`updated_at` 是写入时间；标题取第一个问题（`exchange_title`）
- **前端恢复**：`frontend/src/lib/messages.ts` 的 `applyEvent` 是实时渲染和历史回放共用的事件处理函数，`restoreMessages` 逐条回放保存的事件，并根据接口返回的 `pending_clarify` 恢复未回答的反问卡片。`localStorage`（键 `shopkeeper.threadId`，读写都包 try/catch）记住当前会话，刷新页面后自动恢复；会话已被删除时回到空白页
- **并发**：`QueryService` 按 `thread_id` 加 `asyncio.Lock`，同一会话的请求排队执行（本地单进程足够）
- 调试脚本 `uv run python -m app.agent.session_graph` 和多轮评测用模块级的 `session_graph`（`InMemorySaver`），不会写进历史会话；HTTP 服务通过 `get_session_graph()` 取持久化版本

### 单轮问数图（`app/agent/graph.py`）

```
extract_keywords ─┬─ recall_column    ─┐
                  ├─ recall_value     ─┤
                  ├─ recall_metric    ─┼─ merge_retrieved_info ─┬─ filter_table  ─┐
                  └─ recall_knowledge ─┘                        └─ filter_metric ─┴─ add_extra_context
  ─ generate_sql ─ validate_sql ─┬─(error is None)─ run_sql ─ END
                    ▲            └─(有 error)─ correct_sql ─┐
                    └───────────────────────────────────────┘   修正次数用完时 validate_sql 抛异常结束
```

| 节点 | 做什么 | 依赖 |
| --- | --- | --- |
| `extract_keywords` | jieba TF-IDF + 词性过滤，并把原始问题也加入关键词 | 无 |
| `recall_column` / `recall_metric` | LLM 扩展检索词（`app/agent/keyword_expansion.py`，三个召回节点共用；扩展失败时降级为只用原始关键词，`success` 事件带 `detail` 说明）→ 批量 Embedding → 并发查 Qdrant（余弦阈值、top N 来自配置）→ 按 id 去重 | LLM、TEI、Qdrant |
| `recall_value` | LLM 扩展取值候选 → 并发 ES `match` 检索（BM25 `min_score` 来自配置）→ 按 id 去重 | LLM、ES |
| `recall_knowledge` | 业务术语按名称/别名精确匹配（`scroll_all` 取全部术语）；按问题向量召回已验证问答示例（`knowledge.*` 配置，可关闭） | Qdrant、TEI |
| `merge_retrieved_info` | 以 column_id 合并各路结果；补齐指标依赖字段、术语定义里引用的字段（`columns_in_text`）、把命中取值并入 `examples`、示例 SQL 用到的表；用 `app/agent/join_path.py` 按外键 `ref` 关系图补上候选表之间缺失的中间表；为每张表补齐主外键；产出 `table_infos` / `metric_infos`（外键字段带 `ref`） | Meta MySQL |
| `filter_table` / `filter_metric` | LLM 只返回“保留哪些”（JSON），程序按名字裁剪出新结构；输出格式不对时保留全部候选（`success` 事件带 `detail`），不中断流程 | LLM |
| `add_extra_context` | 日期/星期/季度（季度是整数，和 `dim_date.quarter` 一致；`agent.today` 配置了就用它，否则用真实日期）+ 问题里相对时间的换算结果 `time_ranges`（`app/core/relative_time.py`：今年 / 去年 / 本季度 / 上个月 / 本周 / 昨天 / 最近 N 天 / 去年同期 / 不带年份的 N 月等按今天换算成日期范围，没有相对时间时为空串）+ 数据库方言/版本 | DW MySQL |
| `generate_sql` | 上下文以 YAML 形式塞进 Prompt（含命中的术语和召回的示例；`{time_ranges}` 紧跟日期信息，为空串时提示词与原来逐字节相同，`correct_sql` 同样），`clean_sql` 清洗后写入 `sql`，并把 `correct_attempts` 置 0 | LLM |
| `validate_sql` | 只读校验（sqlglot）+ `EXPLAIN` + 语义检查（`app/core/sql_lint.py`：扇出聚合、关联条件不符合 `ref`、用 `CURDATE()` / `NOW()` 等取数据库当前时间，`agent.semantic_check` 开关）；问题写进 `error` 并发 `status: error`。EXPLAIN 失败且修正次数用完时抛异常；**只剩语义问题时不抛，告警后照常执行**，问题留在 `lint_issues` | DW MySQL、Meta MySQL |
| `correct_sql` | 带完整上下文 + 报错做最小修正，覆盖 `sql`，`correct_attempts + 1`，然后回到 `validate_sql` | LLM |
| `run_sql` | 只读校验后执行，最多 `agent.max_result_rows` 行、超时 `agent.max_execution_ms`；结果写回 `result` / `truncated` 并发 `result` 事件 | DW MySQL |

一次查询约 6 次 LLM 调用（3 次检索词扩展、2 次过滤、1 次生成），每次修正再加 1 次（`recall_knowledge` 不调 LLM）；多轮会话中第 2 轮起再加 1 次改写（首轮只有带模糊时间的问题才改写）；基于上一轮结果直接回答的轮次只有 2 次（改写 + 回答），反问的轮次在用户回答后再改写一次。

`today`：State 里的 `today`（接口可选字段）优先，其次 `agent.today` 配置，最后真实日期。多轮会话里首轮确定后整段会话沿用（存在 `SessionState.today`），请求显式传入时覆盖。

### State 与 Context

- `SessionState` / `Turn`（同在 `state.py`）：会话图的状态，见上一节；`history` 是唯一带 reducer 的字段
- `DataAgentState`（`app/agent/state.py`，TypedDict，**没有任何 reducer**）：单轮图节点间传递的业务数据。并行节点必须写互不相同的 key，否则 LangGraph 会报并发更新冲突；要让多个并行节点写同一个 key，需要给该字段加 `Annotated[..., reducer]`
- `DataAgentContext`（`app/agent/context.py`）：仓储、Embedding 客户端等外部依赖，节点通过 `runtime.context[...]` 取用，不放进 State（也就不进检查点）；会话图和单轮图共用同一个 context。组装统一走 `QueryService.from_sessions(meta_session, dw_session).build_context()`（调试入口和评测 runner 都用它），HTTP 接口走 `api/dependencies.py`
- LLM 是 `app/agent/llm.py` 的模块级单例（`init_chat_model(model_provider="openai")`，`temperature=0`），节点直接 `import llm`；默认是智谱开放平台的 `glm-5.3-flash`（`https://open.bigmodel.cn/api/paas/v4/`），换 OpenAI 兼容平台只改 `conf/app_config.yaml` 的 `llm` 段。`model_name` 可以用环境变量 `LLM_MODEL` 临时覆盖；`llm.thinking`（环境变量 `LLM_THINKING=true/false`）控制智谱的深度思考参数，**不设置时不传这个参数**（平台默认开启），请求和 LLM 缓存键与原来完全相同；设置后会进入缓存键，与默认模式分开缓存；`llm.temperature`（环境变量 `LLM_TEMPERATURE`）默认不设置，即 `temperature=0`，缓存键不变（ChatOpenAI 都序列化成 `0.0`），只给不接受 0 的模型用（`glm-4-9b` 要求 0.01～0.99），不要设成空串（OmegaConf 解码会报错）

### SSE 协议（前后端契约）

节点通过 `runtime.stream_writer` 写 dict，`session_graph.astream(stream_mode=["custom", "updates"])` 取出后由 `QueryService` 包成 `data: {json}\n\n`（单轮图的事件由 `run_pipeline` 转发；`updates` 里的 `__interrupt__` 转成 `clarify` 事件）。请求体 `{"query", "today"?, "thread_id"?, "resume"?}`，`thread_id` 只允许字母数字、`-`、`_`，最长 64，不传则服务端生成；`resume` 是对反问的回答（最长 200，必须同时带 `thread_id`）：

```json
{"type": "session", "thread_id": "..."}
{"type": "progress", "step": "校验SQL", "status": "running|success|error", "detail": "可选，失败原因"}
{"type": "rewrite", "standalone_question": "改写后的独立问题", "intent": "new|followup|result_qa"}
{"type": "clarify", "question": "反问的问题", "options": ["候选回答"]}
{"type": "answer", "text": "基于上一轮结果的直接回答"}
{"type": "result", "data": [{"列名": "值"}], "sql": "最终 SQL", "truncated": false, "max_rows": 1000}
{"type": "error", "message": "..."}
```

`session` 总是第一条；前端收到后保存 `thread_id`（同时写进 `localStorage`），之后的请求都带上它，“新会话”按钮清空它。收到 `clarify` 时前端记下待回答的消息，下一次发送（点选项或直接输入）作为 `resume`；点“跳过”则下一次发送作为新问题。一轮结束时只会有 `result`、`answer`、`clarify`、`error` 之一

历史会话接口（`app/api/routers/session_router.py`，`thread_id` 校验规则同上；前端调用在 `agentApi.ts` 的 `listSessions` / `getSession` / `deleteSession`）：

| 接口 | 返回 |
| --- | --- |
| `GET /api/sessions` | `{"sessions": [{thread_id, title, created_at, updated_at, exchange_count}]}`，按最近更新排序 |
| `GET /api/sessions/{thread_id}` | 会话信息 + `exchanges`（`[{seq, user_text, is_resume, events, created_at}]`）+ `pending_clarify`（停在反问处时为 `{question, options}`，否则 `null`，从检查点判断）；不存在时 404 |
| `DELETE /api/sessions/{thread_id}` | `{"deleted": bool}`，删除展示记录和全部检查点 |

`step` 的**中文名就是协议的一部分**（会话图的步骤是“理解问题”“反问澄清”“基于结果回答”）：`frontend/src/components/StepRail.tsx` 里的 `nodes` 数组按这个字符串匹配节点状态，坐标和连线（`connectors`）也是手写的。前端 `upsertStep` 按步骤名记录最新状态，并统计进入 `running` 的次数（循环中的步骤显示 `×N`）。前端类型定义在 `frontend/src/types/agent.ts`，解析在 `frontend/src/lib/agentApi.ts`。

### 标识与数据约定

- 表 id = 表名；字段 id = `表名.字段名`；指标 id = 指标名；取值 id = `表名.字段名.取值`
- 字段 `role`：`primary_key` / `foreign_key` / `dimension` / `measure`；表 `role`：`fact` / `dim`
- 教学数仓（`docker/mysql/dw.sql` 只建表，数据由 `app/scripts/dw_generator.py` 用固定种子生成）：4 张事实表 + 7 张维度表，覆盖 **2024-01-01 ～ 2025-12-31**（所以 `agent.today` 默认 `2025-12-31`）。设计说明见 `docs/design/dw-schema-v2.md`
  - 事实表：`fact_order`（订单粒度，约 5.9 万）、`fact_order_item`（订单行粒度，约 8.6 万）、`fact_refund`（退款申请粒度）、`fact_user_behavior`（浏览/收藏/加购，**没有“下单”**，下单看订单表）
  - 维度表：`dim_date`（`quarter` 是整数 1-4）、`dim_region`（城市级，`area` 是大区）、`dim_user`、`dim_category`（三级类目，经 `dim_sku.category_id` 关联，雪花）、`dim_shop`、`dim_sku`、`dim_activity`
  - 角色扮演维度：`dim_date` 被 `order_date_id` / `pay_date_id` / `apply_date_id` / `date_id` 引用；`dim_region` 被 `fact_order.receiver_region_id`（收货城市）和 `dim_user.region_id`（常住城市）引用
  - 已支付 = `fact_order.pay_time IS NOT NULL`；订单状态不随退款变化，退款只看 `fact_refund.refund_status = '退款成功'`
  - 金额：订单头 `order_amount = total_amount − discount_amount + freight_amount`；明细 `pay_amount = item_amount − discount_amount`（不含运费）；订单头与明细关联后对订单头金额求和会扇出
- 浏览转化率按“支付买家数 ÷ 浏览用户数”分别统计（访购率）；问题明确限定人群（“浏览过某类商品的用户中有多少比例买了”）时按问题取交集，`funnel_02` / `funnel_03` 是这一类
- 指标口径（`conf/meta_config.yaml` 的 13 个指标，description 里写明公式，会原样进入 SQL 生成 Prompt）：下单金额（GMV，含未支付）、支付金额（销售额的默认口径）、净支付金额、下单/支付订单数、支付买家数、客单价、笔单价（AOV）、件单价（ASP）、毛利、退款率、浏览转化率、复购率
- 生成器内部金额按“分”做整数运算，保证订单头与明细严格对平；`tests/test_dw_generator.py` 校验这些不变式和可复现性。**改生成器会改变数据，未来评测集的标准答案要随之重算**
- `docker/snapshot/dw_snapshot.sql.gz`：同一份数据的自包含 SQL 快照（建库 + 建表 + 数据，约 5 MB，解压 34 MB），由 `export_dw_sql` 从生成器直接渲染，字节级可复现；导入后与 `generate_dw_data` 写入的逐表 `CHECKSUM TABLE` 一致。`tests/test_export_dw_sql.py` 会检查它是否过期（约 5 秒）。导入方法和探查用 SQL 见 `docker/snapshot/README.md`

## 开发约定

- **每次改动都要同步更新 `CLAUDE.md` 和 `README.md`**：新增或改名的命令、配置项、目录、接口、已知问题，都在同一个提交里写进文档
- README「系统架构」一节有三张手绘 SVG 图（`docs/images/architecture.svg` 整体架构、`offline-eval.svg` 离线构建与评测、`query-flow.svg` 问数流程），细节放在每张图下面的表格里：新增或删除服务、存储、图节点、评测入口时同步修改 SVG 和表格。风格约定：每个方框只写名称 + 2～3 个关键词，正文字号不小于 12px（README 里按 880px 宽显示）；只有核心环节用靛蓝突出；橙色圆点 / 虚线表示调用大模型；保留白底矩形，深色模式下也能看。改完用 Playwright 截图检查文字有没有溢出方框
- 每个 `.py` 文件以中文模块 docstring 开头说明职责，函数有一句话 docstring，行内注释解释“为什么”。新代码保持这个风格
- 节点统一写法：`async def node(state: DataAgentState, runtime: Runtime[DataAgentContext])`；开头发 `running`，成功发 `success`，`except` 里 `logger.error` + 发 `error` 后 `raise`；返回只包含本节点更新的 key 的 dict
- 日志统一 `from app.core.log import logger`（loguru，自动带 request_id），不要用 `print` 或标准库 `logging`
- Prompt 放 `prompts/<name>.prompt`，用 `load_prompt("<name>")` 读取、`PromptTemplate` 渲染。模板里的字面量花括号要写成 `{{ }}`（见 `filter_table_info.prompt`）
- `meta_config.yaml`：表描述写明粒度（一行代表什么）；外键必须写 `ref: 表名.字段名`；只对取值有限的文本字段开 `sync: true`；`tests/test_meta_config.py` 会检查它和 `dw.sql` 的表字段完全一致
- 业务术语写在 `meta_config.yaml` 的 `terms`：定义里涉及的字段必须写成 `表名.字段名`（构建时校验存在，问数时补进候选）；只放必须靠业务约定才能确定的口径。因为写出的字段会被补进候选上下文，不想让模型用的字段（如“不要用 X 字段”）不要写出字段名；别名只放通用说法，不要为某道评测题专门加词
- 已验证问答示例写在 `conf/sql_examples.yaml`：每条都要在数仓上执行过；覆盖“写法模式”，年份、实体、问法要与评测题不同（`evals/dataset.py` 会做相似度检查）
- 需要结构化输出的节点用 `app/core/json_repair.py` 的 `LenientJsonOutputParser`（先按标准 JSON 解析，失败后把结构位置上的全角引号、逗号、冒号换成半角再解析，字符串内容不动），Prompt 里明确“仅输出 JSON”；让 LLM 只做选择，结构裁剪由程序完成；输出仍不合法时节点要有降级（不扩展、保留全部候选、退回原问题），不要让整条流程中断
- 给 LLM 的结构化上下文一律 `yaml.dump(..., allow_unicode=True, sort_keys=False)`
- 任何要在数仓上执行的 SQL 都必须经过 `app/core/sql_safety.py` 的 `ensure_readonly`（`DWMySQLRepository.validate/run` 已内置）；LLM 产出的 SQL 先过 `clean_sql`
- 检索阈值、集合/索引名、SQL 闭环参数等可调项放进 `conf/app_config.yaml`，不要在代码里写死
- 改了 `app/core/` 下的纯函数要补 `tests/` 里的 pytest 用例
- 配置项要同时改 `conf/app_config.yaml` 和 `app/conf/app_config.py` 的 dataclass（OmegaConf 结构化校验，缺字段或多字段都会在导入时报错）；敏感值走 `.env` + `${oc.env:VAR}`
- 前端：函数组件 + hooks，无状态管理库和路由；样式只用 Tailwind 工具类，主题色（`parchment` / `ink` / `moss` / `brass` / `tomato`）定义在 `tailwind.config.ts`

## 常见改动要动哪些文件

- **新增图节点**：`app/agent/nodes/<node>.py` → `graph.py` 注册节点和边 → 需要的新状态加到 `state.py` → 新外部依赖加到 `context.py`、`api/dependencies.py`、`services/query_service.py`，以及 `graph.py` 末尾的本地调试代码 → `StepRail.tsx` 的 `nodes` / `connectors` 加上同名步骤（否则前端不显示该步骤）。要在 `run_sql` 之后接节点（总结、图表等），直接读 `state["result"]`
- **新增 SSE 事件类型**：节点里 `writer({...})` → `frontend/src/types/agent.ts` 的 `AgentEvent` → `App.tsx` 的 `onEvent`（未识别的事件类型会被忽略，只有 `type: error` 才显示为失败）
- **会话图加节点 / 分支**：`app/agent/nodes/<node>.py`（参数类型是 `SessionState`）→ `session_graph.py` 的 `build_session_graph` → 新的本轮字段加到 `SessionState` 并保证每轮覆盖 → `StepRail.tsx`。意图取值改动同步 `app/core/conversation.py` 的 `INTENTS`、`prompts/contextualize_question.prompt`、`frontend/src/types/agent.ts` 的 `Intent` 和 `MessageBubble.tsx` 的 `intentLabels`
- **新增多轮评测题**：加到 `evals/datasets/multiturn.yaml`（第 2 轮起必须有 `gold_intent`、`gold_standalone`，`trap_sql` 一般是“没有正确承接上文”的写法）→ `uv run python -m evals.check_dataset -d evals/datasets/multiturn.yaml --per-category 0` → `uv run pytest`（`tests/test_eval_dataset.py` 固定了 28 段对话）。首轮也可以标注 `gold_intent: clarify`（首轮反问，要同时给 `clarify_reply`）。改写 Prompt 的 few-shot 示例与评测题不要用相同的实体和年份（示例用 2024 年）
- **历史会话 / 展示记录**：要保存的新事件类型不用改后端（事件序列原样保存）；前端 `applyEvent`（`frontend/src/lib/messages.ts`）同时负责实时渲染和回放，新事件只改这一处。展示表的结构在 `app/repositories/sqlite/session_sqlite_repository.py` 的 `SCHEMA`（`create table if not exists`，没有迁移；改表结构时要么兼容旧文件，要么提示删掉 `data/agent.sqlite`）
- **数仓加表/字段/指标**：改 `docker/mysql/dw.sql` → 改 `app/scripts/dw_generator.py` 生成对应数据 → 改 `conf/meta_config.yaml`（外键加 `ref`）→ 跑 `generate_dw_data`（会按 dw.sql 重建表）→ 重跑知识库构建（删除了表或指标时加 `--reset`）→ `export_dw_sql` 重新导出快照（同步更新 `docker/snapshot/README.md` 的关系表）→ `uv run pytest`
- **新增复杂分析题**：加到 `evals/datasets/analytics.yaml`（字段同 traps.yaml，每类 1 题，不按类别固定题数）→ `uv run python -m evals.check_dataset -d evals/datasets/analytics.yaml --per-category 0` → `uv run pytest`（`tests/test_eval_dataset.py` 固定了 11 题；`tests/test_sql_lint.py` 要求全部评测集的标准 SQL 都不被语义检查误报）
- **新增评测题**：加到 `evals/datasets/traps.yaml`（字段说明见文件头）→ 每题必须有 `gold_sql` 和一条典型错误写法 `trap_sql` → `uv run python -m evals.check_dataset` 确认错误写法的结果与标准答案不同、保留两位小数后仍可区分 → `uv run pytest`（每类题数在 `tests/test_eval_dataset.py` 里固定为 5，增加题数时同步修改）
- **新增业务术语 / 问答示例**：改 `meta_config.yaml` 的 `terms` 或 `conf/sql_examples.yaml` → `uv run python -m evals.check_dataset`（示例能执行、不泄漏）→ 重跑知识库构建
- **新增变异算子（失败归因）**：`evals/mutations.py` 的 `OPERATORS` 加一个原地改写语法树、返回是否改动的函数和中文错误类型 → `tests/test_mutations.py` 加用例（`test_every_gold_sql_mutates_cleanly` 会检查全部标准 SQL 的变异都能重新解析）→ `--predictor trap` 自检：每次失败都应归到具体错误类型 → `uv run python -m evals.diagnose evals/results/<模型>/<实验名> --write` 给已提交的结果重新归因（评测集取 summary.json 里记录的；原来的统计记在 `meta.error_types_before`，报告末尾以“> ”开头的说明保留）
- **新增语义检查规则**：`app/core/sql_lint.py` 加纯函数规则 → `tests/test_sql_lint.py` 必须保持“评测集全部标准 SQL 零误报”
- **新增配置项**：`conf/app_config.yaml` + `app/conf/app_config.py` 的 dataclass 两处同时改
- **Meta 库加表/加列**：`docker/mysql/meta.sql` + `app/models/` + `app/entities/` + mapper + `MetaMySQLRepository`。没有迁移工具，`meta.sql` 只在 MySQL 卷首次初始化时执行，已有数据卷需要 `docker compose -f docker/docker-compose.yaml down -v` 重建或手动 `ALTER TABLE`（例如 `ref_column` 列：`ALTER TABLE meta.column_info ADD COLUMN ref_column VARCHAR(128)`）
- **新增接口**：`app/api/routers/` 新建 router，在 `main.py` `include_router`
- **notebook**：放 `notebooks/`，依赖加到 `pyproject.toml` 的 `notebook` 组（不要加进 `dev`）；提交前 `uv run ruff check notebooks` 和 `uv run ruff format notebooks`（ruff 会检查 `.ipynb`），草稿类 notebook 清空输出再提交

## 评测集（`evals/`）

- `evals/datasets/traps.yaml`：10 类业务口径陷阱 × 5 题（下单与支付口径、订单头/明细扇出、退款扣减、日期角色、地区角色、雪花关联、去重计数、活动归因、相对时间、漏斗分母），“今天”统一是 2025-12-31。每题有标准 SQL `gold_sql`、典型错误写法 `trap_sql` 及其说明、用于归因的 `expect`（表 / 指标 / 取值）
- 题目口径以 `meta_config.yaml` 的指标定义为准：“销售额”= 支付金额（`pay_time IS NOT NULL`，按 `pay_date_id` 筛时间）；按商品/类目/品牌/活动拆分金额用明细 `pay_amount`；退款只认“退款成功”
- `evals/compare.py`：结果等价判定（忽略列名和列顺序、允许多出列、数值相对误差 1e-9、接受预测值四舍五入到 1~4 位小数、比率列（标准值都在 [-1, 1] 内且不全是整数）允许 ×100、只有 `order_matters` 才比较行顺序，否则按二分图匹配比较多重集合，判定与行顺序无关；时间标签换算：年月标签的各种写法（`'2025-01'`、`202501`、`'2025年1月'`）互认，只涉及一个年份时年月标签与月份数字 1～12 双向互认，跨年时只按（年, 月）比较；日期 `'2025-12-25'` 与日期键 `20251225` 互认；标准值是 MySQL 定点数时（整列最多 d 位小数、d ≥ 4，即除法和 `AVG` 的结果），接受落在舍入区间 ±0.5×10^-d 内的更精确预测值，比率 ×100 时区间同步 ×100，按整列算位数是为了不漏掉末尾是 0 的值），`tests/test_compare.py` 覆盖每条规则。`results_equal(..., allow_rounding=False)` 关掉“接受四舍五入”
- `evals/rounding.py`：舍入复核。“接受四舍五入”会放过影响小于舍入精度的口径错误（`fanout_05` 换问法漏了已支付过滤，平均件数 2.1573，`ROUND(...,2)` 后 2.16 恰好等于标准值 2.1588 的舍入）。`judge` 在作答只靠这条规则才判对时，用 sqlglot 去掉只影响表示形式的 `ROUND` / `TRUNCATE` / `FORMAT` / `CAST AS DECIMAL`，以及用乘除写的舍入（先放大 10 的幂、再 `FLOOR` / `CEIL` / 转成整数的 `CAST`、再缩小同样倍数，如 `FLOOR(x * 100) / 100`、`FLOOR(x * 100 + 0.5) / 100`，只去掉取整和 `+ 0.5`；`FLOOR(pay_date_id / 100)`、分桶不算）（`strip_rounding`：按舍入后的值流向哪里判断，只流向输出的去掉；WHERE、JOIN、GROUP BY 里的，输出列里比较和窗口 PARTITION BY / ORDER BY 里的，被同一层 GROUP BY 引用的输出列，被外层用来筛选 / 关联 / 分组 / 排序的 CTE、派生表输出列（用 sqlglot 的作用域解析列的来源：带表名的只看那张表，不带表名的算本层所有有同名输出列的 CTE / 派生表，`SELECT *` 和 UNION 按位置继续往里追），条件里的子查询，SELECT DISTINCT 和去重 UNION 里的都不动；输出列被同一层 HAVING / ORDER BY 按别名或位置引用时，先把舍入后的表达式写进 HAVING / ORDER BY 再去掉）重新执行，不舍入的结果仍相等才判对；没有可去掉的舍入或去掉后执行失败时沿用原判定。结论记在 `CaseResult.rounding_check`，报告里有“舍入复核”一节。runner 和多轮评测都用它判分；失败归因判“相等”也用同一把尺子：变异匹配（`diagnose.error_type` 给 `classify_error` 传 `pred_equal=recheck_equal`）、干预实验（`intervene` 用 `judge`）。`tests/test_rounding.py` 覆盖每类写法
- 改了判分规则（放宽或收紧）后：重跑 `check_dataset`（三份评测集）和 `--predictor gold` / `--predictor trap`（应为 100% / 0%），再用 `uv run python -m evals.rescore evals/results/*/*` 看已提交结果的判定变化，逐条核对由对变错、由错变对的作答，确认无误后 `--write` 写回（重算 summary.json，原准确率记在 `meta.accuracy_before_rescore`，`summary.md` 保留原来的“与基线比较”一节和末尾“> ”说明）；变异匹配也用判分规则，`rescore` 只给判定翻转的作答重算错误类型，所以还要用 `uv run python -m evals.diagnose <目录>` 看错误类型的变化，有变化时 `--write` 写回
- `evals/dataset.py`：不连库的静态检查（pytest 会跑；含标准 SQL 和错误写法不得使用 `CURDATE()` 等当前时间函数）；`evals/check_dataset.py`：连数仓执行标准 SQL 和错误写法
- 评测题依赖生成数据：**改了 `dw_generator.py` 或数据规模后必须重跑 `check_dataset`**，个别题的区分度可能因此消失（例如 `date_role_01` 只差 1 单）
- `evals/runner.py`：答题打分。`--predictor agent` 用问数图答题，并通过 `graph.astream(stream_mode=["updates", "custom"])` 捕获每个节点的输出做归因（召回遗漏 → 过滤误删 → SQL 不可执行 → 结果不符，`evals/scoring.py`）；`gold` / `trap` 用标准 SQL / 错误写法作答，应分别为 100% / 0%，用来自检打分逻辑。支持 `--paraphrases`、`--no-examples`、`--no-semantic-check`、`--llm-cache`（`evals/llm_cache.py`，sqlite 录制回放，录制好的 `evals/.cache/glm-5.3-flash.sqlite` 随仓库提交，可直接回放，其余缓存文件仍忽略）、`--baseline` / `--save-baseline`。与基线比较（`compare_with_baseline`）给出三档结论：**退化**（出现基线里没有的必过题失败、在两次评测共同的作答上准确率下降超过 `--max-accuracy-drop`、没有共同作答、平均调用次数上升超过 30%，退出码 1）、**需人工确认**（没退化但有作答由对变错，退出码 0）、**通过**；基线里就失败的必过题只提醒不算退化。执行标准 SQL 和模型 SQL 时用 `SET TIMESTAMP` 把会话时间固定为题目 `today` 的 23:59:59（`execute(sql, today)`，结束后恢复，避免连接池复用时泄漏），同时显式设定超时上限 `EVAL_MAX_EXECUTION_MS`（300 秒，比问数流程的 `agent.max_execution_ms` 宽松），模型 SQL 里的 `CURDATE()` / `NOW()` 按题目的“今天”计算，分数不随跑评测的日期变化（`SYSDATE()` 不受影响）。报告在 `evals/reports/`（已 gitignore）
- 失败归因分两个维度（`CaseResult.error_type` / `diff_facts` / `diagnosis` / `diagnosed_stage`，报告里的“按错误类型统计”“干预实验推断的出错环节”两节）：
  - **错成什么样**（不调用 LLM，答错时自动做）：`evals/mutations.py` 在标准 SQL 的语法树上注入常见错误（漏了已支付过滤、按下单日期筛选、下单口径、退款不限状态、去重计数写成普通计数、订单头扇出、地区角色用错；窗口函数类：窗口缺分区、累计窗口缺排序（只改 SUM / AVG / COUNT / MIN / MAX 窗口，排名和 LAG 不动）、移动窗口帧宽度差一、先筛选再开窗导致取数范围不够），执行后模型结果等于哪个变异就归为哪种错误，都不匹配时再看本题的 `trap_sql`；变异结果与标准答案相同（这份数据测不出）时跳过。仍不匹配时，`evals/sql_diff.py` 列出结构差异事实（已支付过滤、日期角色、表、分组、取值、求和字段、去重计数、窗口函数、当前时间函数），只作线索。变异结果按（题目, 轮次）缓存
  - **错在哪一环**（`--diagnose`，只对答错的单轮作答，答题全部结束后串行做，每次失败多 3 次以上 LLM 调用）：`evals/diagnose.py` 从生成节点开始重新生成三次——对照（原上下文、临时关掉全局 LLM 缓存）、理想上下文（标准 SQL 用到的表的全部字段 + 题目标注的指标）、不过滤（合并节点的全部候选）；`infer_stage`：对照答对为“不稳定”，否则理想上下文答错为“生成”，理想上下文答对时不过滤也对为“过滤”、仍错为“召回”。局限：每组只采样一次；理想上下文来自标准 SQL，本身带有答案的信息（如没有商品表就不会按商品拆分），对有歧义的题会偏向判成“过滤 / 召回”
  - 原来的 `stage`（召回遗漏 → 过滤误删 → SQL 不可执行 → 结果不符）保留，只作参考：它依赖 `expect` 标注，`expect` 标的是某一种写法需要的表，会误报
- `evals/datasets/analytics.yaml`：11 道复杂分析题（帕累托累计占比、分组 Top N、环比、7 日移动平均、年内累计、类目占比、首购用户贡献、同期群逐月复购、连续 3 天支付、订单金额中位数、相邻两次支付间隔），都要用到窗口函数、CTE 或子查询；错误写法是分析师常犯的（窗口没分区、取数范围不够让 LAG / 移动平均缺数据、同期群混入老用户、只数天数不判断连续、用平均值代替中位数）。与 traps.yaml 分开，原有基线不受影响。窗口函数类的通用变异算子覆盖其中 4 题（`pareto_01`、`topn_group_01` 窗口缺分区，`mom_01`、`moving_avg_01` 先筛选再开窗）：`--predictor trap` 时 22 次失败有 8 次归到窗口类错误类型，其余仍是“本题陷阱”（同期群、中位数、连续天数这类错误没有通用写法）。用新算子给已提交的复杂题结果重新归因（`--write`），真实模型的失败只有 3 次由“本题陷阱”改归“先筛选再开窗”（都是 `mom_01`；glm-4-9b 的 `mom_01` 原问法在规则 6 推广后补算时也归到这一类），其余仍是“未匹配”：模型往往同时犯几种错，单个变异复现不了
- `evals/datasets/multiturn.yaml`：28 段对话（省略、追加条件、换维度 / 下钻、引用上一轮结果、纠正口径、新话题，5 段该反问 `clarify`、3 段不该反问 `no_clarify`），61 轮；第 2 轮起标注 `gold_intent` / `gold_standalone`，首轮该反问时也标注（`mt_clarify_03`）。该反问的 5 段：追问里“最近”替换上文的明确时间（`01`、`04`）、最近一轮结果里有多个候选时说“那个”（`02`、`05`）、首轮“最近卖得怎么样”（`03`）；不该反问的 3 段：历史里先后出现两个品牌时说“它”（默认最近一轮）、“同比”（基准明确）、“只看本月”（时间明确）。`result_qa` 轮另有 `gold_answer_contains`（直接回答时回答里必须出现的内容，`check_dataset` 会确认它们出现在标准结果里），Agent 退回查库时仍按 `gold_sql` 判分；`clarify` 轮另有 `clarify_reply`（扮演用户回答反问），`gold_standalone` / `gold_sql` 是澄清之后的问题和答案
- `evals/multiturn.py`（`--multiturn teacher|free`）：用会话图逐轮作答，`subgraphs=True` 捕获单轮图节点输出做归因，意图判断错误归为“意图错误”（意图按第一次判断计，衡量该不该反问）。会话停在反问处时用 `clarify_reply` 恢复（不该问却问了时用默认回答“按你的理解直接查询”）。`teacher` 每轮新开会话、用标准答案（含标准 SQL 执行结果的预览，以及上一轮完整结果 `last_result`）填充历史；`free` 用同一个 thread_id。汇总 `summarize_dialogs`：意图准确率（第 2 轮起的全部轮次，加上首轮里该反问或实际反问了的轮次）、意图混淆（`clarify→followup` / `clarify→new` 是该问没问，`followup→clarify` 是不该问却问了）、追问轮准确率、整段对话成功率，`accuracy` / `per_case`（`id#轮次`）与单轮同名，可复用基线比较
- 单轮 runner 仍直接调用单轮图（不经过会话图），单轮基线不受多轮改造影响；单轮模式会跳过多轮题
- `notebooks/eval_tutorial.ipynb`：评测教程（思路、判分规则演示、在库自检、单题追踪、归因、真实结果解读、Windows 差异附录）。第 9～10 节读取 `evals/results/glm-5.3-flash/`
- `notebooks/eval_code_walkthrough.ipynb`：评测代码精读（逐文件讲设计取舍、用小实验找判分器漏洞、带着问题重读真实结果、问题清单与练习）。用 `ast` 从源文件取代码展示，不导入 `app.conf.app_config`、不需要 LLM key；第 4 节和 10.5 节连数仓，连不上时跳过。改了 `evals/` 的函数名要同步检查它
- `notebooks/agent_walkthrough.ipynb`：问数 Agent 代码讲解（agent = LLM + harness → 单轮图逐节点拆解与动手实验 → 最小可用版本与完整图对比 → 多轮会话图、反问的 interrupt / resume、记忆 → LLM / harness 分工账本 → 优化点 P0～P2 → 练习）。直接跑真实图：需要 Docker 全部服务、知识库和 LLM key（约 60 次 LLM 调用、15～20 分钟）；引用的官方文档原文都核对过（附录 B 列出链接和日期）。提交时带输出。**改了节点名、提示词名、`app/agent/` 的函数签名或 SSE 步骤名后要重新执行它，并检查 `docs/agent-walkthrough.html` 的描述是否过期（改图先改 `draw_figures.py` 再重新生成）**
- `notebooks/eval_journey.ipynb`：评测历程复盘（rubric 设计 → glm-5.3-flash 单轮历程与尺子的每次调整 → 换模型与程序换算相对时间的配对回放、门禁复核、舍入复核与重判、舍入复核第二轮、补上最后两个局限 → 复杂分析题 → 多轮 → rubric 设计清单、未解决问题、思考题）。只读 `evals/results/`、`evals/datasets/` 和 `git show` 的历史结果，导入 `evals/` 和 `app/core/relative_time.py` 的纯函数，不需要 LLM key 和数据库。提交时带输出（成品教程，不是草稿）；改了结果目录名或 `evals/` 的函数名要重新执行它
- `evals/results/<模型>/<实验名>/`：提交进仓库的真实评测结果（从 `evals/reports/<时间戳>/` 复制的 `summary.json`、`results.jsonl`、`summary.md`），实验名为 `baseline`（含换问法）、`no_examples`、`no_lint`、`mt_teacher`、`mt_free`，多轮第一阶段代码的 `mt_teacher_phase1`、`mt_free_phase1`（对照用），以及单轮质量优化的前后对照：`evalfix` / `mt_free_evalfix`（修复评测工具之后、快速修复之前）、`quickfix` / `mt_free_quickfix`（JSON 容错、“销量”术语、浏览转化率口径、禁止取数据库当前时间之后），两组用相同命令在同一环境回放；以及复杂题 `analytics`；反问改进的前后对照 `mt_teacher_clarify_before` / `mt_free_clarify_before`（28 段对话、当时的提示词）和 `mt_teacher_clarify_after` / `mt_free_clarify_after`（新反问规则 + 首轮模糊时间检测之后），用相同命令在同一环境回放；弱模型对照在 `evals/results/glm-4.5-air/`（`nothink_traps`、`nothink_analytics`，`LLM_MODEL=glm-4.5-air LLM_THINKING=false`；`nothink_traps_rerun`、`nothink_analytics_rerun` 是同样配置的第二次独立调用，用作相对时间换算的“改动前”）和 `evals/results/glm-4-9b/`（`traps`、`analytics`，`LLM_MODEL=glm-4-9b LLM_TEMPERATURE=0.01`，带 `--diagnose`）；程序换算相对时间的前后对照在三个模型目录下都是 `*_rt_before` / `*_rt`（`glm-5.3-flash` 的 `quickfix_rt*`、`analytics_rt*`，`glm-4.5-air` 的 `nothink_traps_rt*`、`nothink_analytics_rt*`，`glm-4-9b` 的 `traps_rt*`、`analytics_rt*`）：`_before` 是用改动前的代码（提交 `3927c70`，`git worktree`）在**同一份 LLM 缓存**上回放，与改动后严格配对，提示词没变的作答 SQL 逐字相同；`*_rt_v1` 是第一版提示（举例写了字段名）的结果，只作历史记录。`quickfix`、`analytics` 和两组弱模型结果已用当前判分规则重判（meta 里有 `rescored` 说明）：只有 `analytics` 的 3 次作答由错变对（年月标签写法不同），其余判定不变。舍入复核（`evals/rounding.py`）上线后，用 `evals.rescore` 重判了全部已提交结果：只有 `fanout_05` 换问法在 `quickfix`、`evalfix`、`quickfix_rt_before` 里由对变错（98% → 97%、92% → 91%、97% → 96%），两个弱模型的 22 个结果目录零变化；`glm-5.3-flash` 的其余目录只补了 `rounding_check`（“去掉舍入后仍相等”），meta 里有 `accuracy_before_rescore` 和 `rescored_rounding`。`baseline` 目录有意保留最初的判定、没有写回（重判会使 `fanout_05` 换问法由对变错、`relative_time_02` / `_04` 换问法由错变对），`eval_code_walkthrough.ipynb` 用它演示门禁。`evals/baselines/<模型>.json` 是回归门禁用的基线：`glm-5.3-flash.json` 已换成重判后的 `quickfix_rt`（95%，程序换算相对时间之后；必过题 `activity_01` 换问法已知失败，只提醒不算退化；meta 里有 `baseline_from` 说明），由 `quickfix_rt/summary.json` 直接复制、没有重跑；此前依次是 `quickfix`（98%）和最初的 `baseline`（91%）。`eval_code_walkthrough.ipynb` 6.3 节的门禁演示仍用最初的 `baseline` 结果（91%），与讲解里的算例对应。
  - 模型对照（重判后）：原 50 题含换问法 `glm-5.3-flash` 98%（舍入复核重判后 97%）、`glm-4.5-air`（关闭思考）38%（原问法 56%、换问法 20%）；11 道复杂题含换问法 81.8% 对 13.6%。弱模型 62 次失败里有 24 次把“今年 / 2025 年”写成 2024 年（23 次在换问法里），即不会结合注入的“今天”换算相对时间；其余集中在漏已支付过滤、日期角色和表的选择。`glm-4.5-air` 同样配置重跑一次是 37%，但有 11 次作答判定翻转（5 次由错变对、6 次由对变错）：温度 0 的弱模型两次独立调用也不稳定，前后对比要用同一份缓存配对回放
  - 小模型 `glm-4-9b`：原 50 题含换问法 23%（原问法 36%、换问法 10%），复杂题 0/22；相对时间、漏斗、雪花关联三类全错。它很少把年份写错，错法更基础：把日期键 `pay_date_id` 当日期用（`YEAR(pay_date_id)`、`DATE(pay_date_id)`）、把“今年”理解成今天、按明细金额求整体销售额；干预实验把 77 次失败里的 68 次推断为“生成”环节。变异归因对弱模型基本失效（单个变异解释不了同时犯的几种错误，67 次落在“未匹配”）
  - 程序换算相对时间（配对回放，按作答里有没有能换算的相对时间分组；原 50 题含换问法共 100 次作答，其中 55 次有提示）：`glm-4.5-air` 37% → 61%，有提示的作答 10 → 33（由错变对 24、由对变错 1），把年份写成 2024 年 28 → 3 次，相对时间类 1/10 → 7/10；`glm-4-9b` 23% → 36%，有提示的作答 5 → 18（+15、−2），把日期键当日期用 16 → 6 次；没有提示的 45 次作答两个模型都基本不变（27 → 28、18 → 18）。复杂题 `glm-4.5-air` 1 → 4/22、`glm-4-9b` 0 → 1/22、`glm-5.3-flash` 18 → 19/22。`glm-5.3-flash` 原 50 题 97% → 95%，门禁（与 `quickfix` 基线比，98% → 95%）判为**退化**，逐条复核后看不出改动的效果：`distinct_05` 换问法在提示词相同的两次采样里一对一错，`fanout_05` 换问法改动前的“答对”是尺子误判（同样漏了已支付过滤、按下单日期筛选，`ROUND(...,2)` 后 2.16 恰好等于标准值 2.1588 的舍入），真正由对变错的只有 `snowflake_04` 换问法（`item_amount` 代替 `pay_amount`，与时间无关）；没有提示的 45 次作答 44 → 44、SQL 逐字相同。复核记录在 `quickfix_rt/summary.json` 的 `meta.gate_review`。随后上线的舍入复核把 `fanout_05` 换问法在改动前的“答对”纠正为错，重判后改动前 96%、改动后 95%，有提示的作答 52 → 51；基线随之更新为 `quickfix_rt`。注意 `quickfix` 本身用现在的缓存已无法逐字复现（改动前回放的 `distinct_05` 换问法不同）
  - 单轮快速修复的结果（`quickfix`）：98%（98/100，`evalfix` 为 92%；舍入复核重判后分别是 97%、91%，`fanout_05` 换问法原来的“对”是误判）。当前基线是程序换算相对时间之后的 `quickfix_rt`（95%）。`quickfix` 的剩余失败：`funnel_04` 原问法按下单时间 `order_time` 筛选（日期角色错误，录制进缓存后回放会稳定复现）、`activity_01` 换问法有歧义（按商品拆分）。注意：这几项修复都是看了评测失败后做的，又在同一批题上验证，提升幅度偏乐观；`funnel_03` 换问法改过措辞，前后不完全可比
  - 多轮当前结果（`mt_*_clarify_after`，28 段 61 轮）：teacher 和 free 都是 61/61、意图准确率 100%（34 个计入意图的轮次）、整段对话 28/28，5 段该反问的都问了、没有不该问却问的。改动前：teacher 59/61、free 58/61，意图准确率都是 91.2%，该问没问 2 次（`mt_clarify_01` 第 2 轮“那最近的呢”、`mt_clarify_03` 首轮“最近卖得怎么样”），不该问却问 1 次（teacher 是 `mt_ellipsis_03` 第 3 轮、free 是 `mt_no_clarify_01` 第 3 轮，都是历史里先后出现两个品牌时说“它”）；平均 LLM 调用次数不变（约 6.5 次 / 轮）。同样要注意：规则是看了这些失败之后写的，又在同一批对话上验证，提升幅度偏乐观

## 已知问题与陷阱

改动相关代码前先了解这些，它们是现状而不是设计目标：

**运行环境（暂不处理）**
- 没有 `LLM_API_KEY` 时，任何 `import app.conf.app_config` 的模块（几乎全部）都会在导入阶段报 OmegaConf 插值错误。只做静态检查时可临时 `LLM_API_KEY=dummy uv run ...`；`tests/` 下的测试刻意不导入配置
- 所有服务地址、MySQL 账号密码都硬编码在 `conf/app_config.yaml` 和 compose 文件里；MySQL 地址是 `127.0.0.1`（避免 `localhost` 解析到 IPv6 或走 socket），其余服务是 `localhost`；MySQL 账号 `early`（密码 `dili123`）对 `dw` 和 `meta` 有全部权限，只读完全靠程序侧的 `ensure_readonly`
- 改了 MySQL 账号（compose 的 `MYSQL_USER`、`dw.sql` / `meta.sql` 的 GRANT、`app_config.yaml` 三处要一致）后，已有数据卷要 `docker compose -f docker/docker-compose.yaml down -v` 重建，初始化脚本只在卷第一次创建时执行

**SQL 闭环**
- `ensure_readonly` 基于 sqlglot 的 MySQL 方言解析，sqlglot 解析不了的合法 MySQL 语法会被当作“无法解析”拒绝，然后进入修正流程
- 超时上限用 `set session max_execution_time` 实现，执行完恢复为默认值（以前不恢复，会话变量跟着连接回到连接池，之后借到这条连接的查询——包括评测判分——都被限制在 30 秒，慢 SQL 的判定随拿到哪条连接而变）
- 行数上限用 `fetchmany` 实现，asyncmy 默认缓冲整个结果集，超大结果仍会先完整读进内存；靠 `max_execution_ms` 兜底

**检索**
- ES `min_score` 是 BM25 原始得分，2.0 是在教学数仓上实测标定的（正确命中最低约 3.8），数据量或取值分布变化后需要重新标定；共享词造成的噪声命中（“金卡会员”命中“普通会员”、“2025年”命中各活动名）得分也很高，阈值挡不住，只能靠过滤节点；Qdrant 余弦阈值 0.6 没有标定过（本地测试拿不到真实 bge 模型）
- 提示词必须逐字节确定，评测才可复现、LLM 缓存才能回放：`extract_keywords` 和三个 `recall_*` 节点用 `dict.fromkeys` 保序去重（原来用 `set`，每次启动顺序都可能不同，换进程后缓存只能命中检索词扩展那 3 次调用）。新增节点时不要用 `set` 决定任何进入提示词的顺序

**评测代码（精读发现，复现见 `eval_code_walkthrough.ipynb` 第 11 节）**
- 已修复：失败归因从单一的 `stage` 改为“错误类型（变异匹配）+ 结构差异 + 干预实验”，在已提交结果上与人工分析一致（见上面“失败归因”）
- 已修复：基线门禁只把新增的必过题失败当退化、准确率只在共同作答上比较；评测执行 SQL 时固定当前日期；×100 规则只对比率列生效；多重集合比较改为二分图匹配。用新逻辑重判已提交的 7 组结果（334 次作答），只有 `relative_time_02` / `_04` 换问法两次 `CURDATE()` 作答由错变对，其余判定不变
- 未修复（多轮）：直接回答只做子串匹配；free 模式下前一轮失败后改为查库，意图会被记为错误

**相对时间换算**
- `relative_time.py` 只换算以今天为基准、含义没有争议的说法：“截至当天的近 7 天”（移动窗口）、“相比上个月”（环比）、“当月”“年初”（相对问题里的日期）不换算；“最近”“近 3 个月”“最近一个月”这类长度或含义有争议的不换算（留给反问或模型）；问题里写了 4 位年份时，不带年份的“N 月”不换算。规则是正则，没覆盖到的说法仍由模型自己推算
- 提示里**不写具体字段名**：第一版举例写了 `pay_date_id、order_date_id`，glm-5.3-flash 有两次因此改按下单日期、退款完成时间筛选，回归门禁判为退化；改成“按哪个日期字段筛选仍以指标口径和问题为准”。`tests/test_relative_time.py` 检查提示里没有 `date_id`
- 改版后对两个弱模型提升明显，对 `glm-5.3-flash` 看不出效果（结果见上面评测集一节）；门禁当时判为退化，复核并上线舍入复核之后基线更新为 `quickfix_rt`

**判分（尺子）**
- 已修复：“接受四舍五入到 1～4 位小数”会放过影响小于舍入精度的口径错误（`fanout_05` 换问法），现在只靠这条规则才判对的作答由 `evals/rounding.py` 去掉舍入重新执行再判。第一版复核把 `mom_01`、`refund_03` 两次正确作答误判为错：标准答案是 MySQL 定点数（环比、退款率保留 6 位小数），去掉 `ROUND` 后模型的值更精确、超出了原来只认“正好 4 位小数”的容差，于是把 `compare.py` 规则 6 推广为按整列小数位数 d（≥ 4）的舍入区间判断
- 已修复：舍入复核第一版按位置判断（输出列上的舍入一律去掉），会把输出列里的比较、窗口排序、去重、被外层筛选的 CTE 列上的舍入也去掉（复核执行的已是另一个答案），HAVING 按别名引用时又整列不动；归因内部也没有做复核。现在按数据流判断，归因与判分共用复核。在全部已提交结果的 983 条不同 SQL 上，新旧规则只有 10 条不同，都是 ORDER BY 按别名引用带舍入的输出列（`refund_03`、`funnel_05`、`share_01` 等），用新规则重判后，写回过的结果判定和舍入复核说明零变化（只有有意不写回的 `baseline` 目录与当前规则不一致，差异同上一轮）。重新做变异匹配时另发现 9 个目录共 17 次错误类型已过期（由“未匹配”变为具体类型），都不是这次修改造成的（`recheck_equal` 只会比 `results_equal` 更严）：glm-4-9b 复杂题的 `mom_01` 要等规则 6 推广后才匹配“先筛选再开窗”，但上一轮 `rescore` 只给判定翻转的作答重算错误类型；glm-5.3-flash 的 `evalfix`、`no_examples`、`no_lint`、`*_phase1` 提交时还没有变异归因、一直没补算。已用 `evals.diagnose --write` 补算写回（`meta.rediagnosed`、`meta.error_types_before`）；`diagnose --write` 原来写多轮结果会报错（`intent_correct` 不是构造参数）、重写报告时会丢掉“与基线比较”一节，已修复
- 已修复：舍入复核第二轮按列名追踪 CTE / 派生表的引用（外层筛选物理表的 `g.s` 也会让 CTE 里的 `s` 不去舍入），也认不出用乘除写的舍入。这两处看似“保守”，其实是放松：复核拿不准时沿用原判定，等于退回“接受四舍五入”。现在按作用域解析列的来源、认出“放大—取整—缩小”的写法。在全部已提交结果的 983 条不同 SQL 上新旧规则零差异（用到 `FLOOR` / `CEIL` 的 15 条都是日期键取年月和中位数行号，不是舍入），不需要重判；尺子自检 gold 100% / trap 0% 不变
- 舍入复核仍有的边界：只认上面列出的舍入写法（倍数不是 10 的幂、字符串截断不算）；不带表名的列算作所有同名来源的引用（MySQL 对有歧义的列会报错，所以只会多算）；sqlglot 建不出作用域的 SQL 不做复核、沿用原判定

**其他**
- JSON 容错只修全角标点；其他格式错误（缺括号、输出了解释文字）仍会触发降级：检索词扩展失败时召回只用原始关键词，过滤失败时上下文变长，两者都可能影响准确率，但不会中断流程。没有重试
- 语义检查只看同一层 SELECT 里直接出现的物理表（CTE 的名字不算物理表，不按外键检查它的关联条件），派生表 / CTE 内部的扇出不会被发现；它是提示而非硬约束，修正次数用完仍会执行
- 已验证问答示例会显著影响评测分数：衡量模型本身的能力时用 `--no-examples` 做对照；示例与评测题的相似度检查是文本层面的，不能完全排除“写法模式”层面的提示
- 关联路径补全只在候选表“不连通”时才加表；若召回已经带进了经由维度表的关联（如同时召回了 `dim_shop` 和 `dim_sku`），是否扇出取决于模型按 `ref` 写 JOIN 的质量
- 生成数据的用户只有 3000 个，人均订单多，浏览转化率、复购率明显高于真实业务，只适合检验 SQL 写法，不代表真实水平
- 生成数据里订单都在下单后 20 分钟内支付，没有跨年的订单：按年筛选时下单日期和支付日期查出的结果完全相同，这类题测不出日期角色错误（如 `snowflake_04` 换问法按 `order_date_id` 筛选也判对），只有按月、按日筛选的题才可能测出
- 请求级 `AsyncSession` 不支持并发使用。目前并行的 `recall_*` 节点不碰 MySQL 所以没问题；新增会访问 MySQL 的并行节点时要注意
**多轮（步骤 1～5 见 `borrowing-and-roadmap.md` 4.9、4.10；持久化、历史会话、反问改进见 `session-and-clarify.md`）**
- 会话持久化在本地 SQLite（`data/agent.sqlite`）：每轮会写几份包含完整历史的检查点，文件只增不减，没有自动过期，靠前端删除会话或直接删文件清理。`AsyncSqliteSaver` 和展示表都只适合单进程（本地就是单进程）；`thread_id` 锁是进程内的 `asyncio.Lock`，多 worker 部署时不起作用
- 检查点和展示记录分开写：检查点每一步都写，展示记录在请求正常结束时才写。客户端中途断开时检查点停在本轮之前、展示记录也没有这一轮，两者一致；但如果服务在写展示记录前崩溃，可能出现检查点里有这一轮、页面上看不到的情况（下一轮改写仍会引用它）
- 展示记录只保存每次结果的前 `conversation.saved_result_rows`（200）行；恢复后基于结果的直接回答仍用检查点里的 `last_result`，不受这个上限影响
- 直接回答里的计算（差值、占比）由 LLM 完成，没有程序校验，可能算错；评测只检查回答里有没有关键内容
- 首轮是否走改写节点由 `needs_first_turn_check` 的正则粗筛决定：只认时间类的模糊说法，其他首轮的歧义（如“那个品牌”）仍不会反问；正则没覆盖到的明确时间写法会多一次 LLM 调用（只是多花钱，模型仍可判断为不反问）
- 前端没有在窄屏（< lg）下显示历史会话侧栏
- 改写只看最近 3 轮且结果只有前 5 行：引用“第 8 名”这类预览之外的行会改写失败
- 改写失败（LLM 输出不是 JSON）时按原话当新问题处理，追问会被当作独立问题查询，可能查出与预期不同的结果；前端“理解问题”步骤会显示失败原因
- 权限控制、多租户、查询缓存、限流、监控告警等生产化能力尚未涉及（README“当前限制与规划”一节）

## 本地完整联调的注意事项

- Docker Hub 偶尔限流，可改用 `mirror.gcr.io/library/<image>` 拉取后 `docker tag` 成 compose 里的名字
- ES 节点磁盘使用率超过 90% 时会拒绝分配分片（集群 red，构建报 503）；本地开发可执行
  `curl -XPUT localhost:9200/_cluster/settings -H 'content-type: application/json' -d '{"persistent":{"cluster.routing.allocation.disk.threshold_enabled":false}}'`
- ES 的 IK 插件 zip 必须和 ES 版本完全一致（当前 8.19.10）
- TEI：`bge-large-zh-v1.5` 只有 `pytorch_model.bin`、没有 ONNX，启动日志里的 `Could not start ORT backend` 是正常的，会退回 candle 后端（一批最多 4 条）。`MAX_CONCURRENT_REQUESTS` 不能设太小：原来的 16 会在知识库构建一次发 20 条时让 TEI 队列溢出 panic 并重启（构建报 `Server disconnected`），现为 512。单次请求最多 32 条（TEI 默认），超过返回 413
- 模型下载：`hf download` 的大文件走 `us.aws.cdn.hf.co`，网络有白名单时要一并放行
- 会话 SQLite 开了 WAL，`data/` 下除了 `agent.sqlite` 还会有 `agent.sqlite-wal` / `-shm`，清空历史时三个一起删。Windows 上服务运行期间文件被占用删不掉，要先停掉后端；`aiosqlite` 和 `langgraph-checkpoint-sqlite` 是纯 Python，Windows 可用
