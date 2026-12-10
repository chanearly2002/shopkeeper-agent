<div align="center">

# 电商问数 · shopkeeper-agent

**面向电商数仓的自然语言问数 Agent**

用中文提问，系统自动召回相关的表、字段、指标和取值，生成并校验 SQL，在数仓上执行后流式返回结果。

![Python](https://img.shields.io/badge/Python-3.14-3776AB.svg?logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-Agent%20Workflow-1C3C3C.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-SSE-009688.svg?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB.svg?logo=react&logoColor=black)
![License](https://img.shields.io/badge/License-MIT-green.svg)

</div>

## 项目简介

业务人员通常不会写 SQL，也记不住每张表的结构、字段含义和指标口径。直接把问题交给大模型生成 SQL，容易出现选错表、用错字段、指标口径不一致，甚至编造字段等问题。

shopkeeper-agent 的做法是**先检索、再生成、最后校验执行**：

1. **离线构建元数据知识库**：把数仓中的表、字段、指标及字段真实取值，分别写入 MySQL（结构化元数据）、Qdrant（语义向量）和 Elasticsearch（取值全文索引）。
2. **在线问数**：用 LangGraph 编排多步流程——抽取关键词、四路并行召回（字段、取值、指标、业务知识）、合并与过滤上下文、生成 SQL、只读与语义校验、自动修正、执行查询。每一步的进度都通过 SSE 实时推送到前端。

例如问“2025 年美妆个护的支付金额”，系统会召回取值“美妆个护”所在的 `dim_category.category_l1` 字段，以及“支付金额”指标的口径（只统计 `pay_time` 不为空的订单）；发现订单表和类目表之间还隔着订单明细表和商品表，就自动补上这两张中间表，再按外键关系生成多表 join 查询。

## 核心特性

- **混合检索**：字段和指标用 Qdrant 做语义召回，字段取值用 Elasticsearch + IK 分词做全文召回，再加上业务术语与已验证示例，四路并行；召回结果再从 MySQL 补齐指标依赖字段和主外键。
- **关联路径补全**：元数据中为每个外键声明关联目标（`ref`），系统据此找出候选表之间缺失的中间表，并让模型按 `ref` 编写 JOIN 条件，避免经由维度表关联造成的金额重复计算。
- **分步推理**：检索词扩展、表字段过滤、指标过滤、SQL 生成各由独立节点完成。大模型只负责“选择”，上下文结构的裁剪由程序完成。
- **SQL 语义检查**：EXPLAIN 之后再检查“能执行但算错”的写法：按外键关系发现金额重复计算、关联条件连错列，以及用 `CURDATE()` / `NOW()` 取数据库当前时间（问数的“今天”由上下文给出），发现问题交给模型修正。
- **结构化输出容错**：模型在 JSON 里输出全角引号、逗号时自动修复后再解析；检索词扩展、上下文过滤这类辅助步骤的输出仍不合法时降级处理，不让整条流程中断。
- **业务术语与已验证示例**：术语表把“双11当天 / 双11期间 / 双11活动商品”这类说法映射到确定口径；已验证的问题-SQL 对按相似度召回作为参考写法。
- **多轮追问**：同一会话里的“那华南呢”“按月拆开”“第一名的再看看”会先结合上文改写成独立完整的问题，再走单轮流程，追问时参考上一轮的 SQL 增量修改；“哪个最高”“差多少”这类针对上一轮结果的提问直接基于结果回答、不再查库；“那个品牌呢”“最近怎么样”这类说不清的问题会先反问（首次提问只说“最近”、没说多长时也会问）。前端展示“我理解为：……”，理解有误可以直接改。
- **会话持久化与历史会话**：会话状态（LangGraph 检查点）和界面记录都存在本地 SQLite 文件里，服务重启、刷新页面后都能接着聊，停在反问处的会话重启后也能继续回答；左侧列出历史会话，可以切换和删除。
- **评测体系**：50 道业务口径陷阱题 + 11 道复杂分析题（窗口函数、同期群、帕累托等）+ 28 段多轮追问对话（含结果追问、该反问和不该反问的对话），答题打分 runner 支持基线对比和消融实验。判分比较执行结果，允许列名、行顺序、四舍五入等表示形式不同；只靠“四舍五入后相等”才判对的作答，会去掉 SQL 里只影响表示形式的舍入（舍入后的值只用于输出，不参与筛选、排序、比较、去重）重新执行再判，避免舍入掩盖口径错误；归因时判“相等”也做同样的复核。答错时自动归因：把标准 SQL 改写成各种常见口径错误（漏了已支付过滤、按下单日期筛选、地区角色用错、窗口缺分区、先筛选再开窗……），看模型结果等于哪一种；`--diagnose` 再用“原上下文重答 / 理想上下文 / 不过滤”三组重新生成，判断错在召回、过滤、生成，还是偶然失败。
- **SQL 安全**：执行前用 sqlglot 做程序侧只读校验，只允许单条查询语句，拒绝写入、DDL、加锁和导出；查询有行数上限和执行超时。
- **校验修正闭环**：先用 `EXPLAIN` 校验 SQL，失败时带着数据库报错交给大模型修正，再重新校验，修正次数有上限。
- **指标口径统一**：下单金额、支付金额、客单价、退款率等 13 个指标的计算公式写在元数据配置里，生成 SQL 时严格遵循。
- **过程可观测**：前端实时展示流程图中每个节点的状态、重试次数和失败原因，以及最终执行的 SQL；后端日志按 request_id 串联。
- **构建幂等**：元数据知识库可以重复构建，修改配置后重跑即可，不会产生重复数据。

## 系统架构

下面三张图都是 Mermaid，在 GitHub 上会直接渲染。界面截图还没有按当前实现重新拍。

### 整体架构

前端通过一个 SSE 接口提问，通过会话接口读取和删除历史会话；后端分为 api、services、agent、repositories 几层。agent 层有两张 LangGraph 图：外层的多轮会话图负责理解追问，内层的单轮问数图负责检索、生成和执行 SQL。会话的检查点和界面记录存在本地 SQLite 文件里。

```mermaid
flowchart LR
  subgraph FE["前端 · React 19 + Vite（frontend/）"]
    UI["对话界面<br/>流程图 · 改写横幅 · 反问卡片 · 结果表"]
    SIDE["历史会话侧栏<br/>localStorage 记住当前会话"]
  end

  subgraph BE["后端 · FastAPI（main.py）"]
    API["api：POST /api/query<br/>请求校验 · SSE 封装"]
    SAPI["api：GET / DELETE /api/sessions<br/>会话列表 · 恢复 · 删除"]
    QS["services：QueryService<br/>按 thread_id 加锁驱动会话图<br/>请求结束时保存展示记录"]
    SG["agent：多轮会话图 session_graph<br/>改写 · 反问 · 基于结果回答"]
    PG["agent：单轮问数图 graph<br/>召回 → 过滤 → 生成 → 校验 / 修正 → 执行"]
    REPO["repositories + clients<br/>meta · dw · qdrant · es · embedding"]
  end

  subgraph LOCAL["本地文件"]
    SQLITE[("SQLite data/agent.sqlite<br/>AsyncSqliteSaver 检查点<br/>chat_session · chat_exchange 展示记录")]
  end

  subgraph INFRA["基础设施 · docker compose"]
    META[("MySQL meta<br/>表 / 字段 / 指标元数据")]
    DW[("MySQL dw<br/>教学数仓：4 张事实表 + 7 张维度表")]
    QD[("Qdrant<br/>字段 · 指标 · 术语 · 示例向量")]
    ES[("Elasticsearch + IK<br/>字段取值全文索引")]
    TEI["TEI Embedding<br/>bge-large-zh-v1.5"]
  end

  LLM["大模型<br/>OpenAI 兼容接口<br/>默认 glm-5.3-flash"]

  UI -- "query · thread_id · resume" --> API
  API -- "SSE 事件流" --> UI
  SIDE -- "列表 · 恢复 · 删除" --> SAPI
  API --> QS --> SG
  SG -- "检查点" --> SQLITE
  QS -- "展示记录" --> SQLITE
  SAPI --> SQLITE
  SG -- "run_pipeline" --> PG
  SG -.-> LLM
  PG -.-> LLM
  PG --> REPO
  REPO --> META
  REPO --> DW
  REPO --> QD
  REPO --> ES
  REPO --> TEI
```

### 离线构建与评测

知识库由配置文件和数仓实查数据构建；评测直接调用问数图作答，在数仓上执行标准 SQL 和模型 SQL 并比较结果。

```mermaid
flowchart LR
  subgraph DATA["数仓数据"]
    GEN["dw_generator<br/>固定种子生成"] --> DW[("MySQL dw")]
    GEN --> SNAP["dw_snapshot.sql.gz<br/>SQL 快照"]
  end

  subgraph BUILD["元数据知识库构建（build_meta_knowledge）"]
    CFG["conf/meta_config.yaml<br/>表 · 字段 · 指标 · 术语"] --> SVC["MetaKnowledgeService<br/>先校验配置，再幂等写入"]
    EX["conf/sql_examples.yaml<br/>已验证问答示例"] --> SVC
  end

  DW -- "实查字段类型、样例值、全部取值" --> SVC
  SVC --> META[("MySQL meta")]
  SVC -- "经 TEI 向量化" --> QD[("Qdrant")]
  SVC --> ES[("Elasticsearch")]

  subgraph EVAL["评测（evals/）"]
    DS["traps.yaml：50 道口径陷阱题<br/>analytics.yaml：11 道复杂分析题<br/>multiturn.yaml：28 段多轮对话"] --> RUN["runner / multiturn<br/>答题 · 判分（含舍入复核）· 归因 · 基线比较<br/>会话图用进程内 InMemorySaver"]
    CACHE["LLM 录制缓存<br/>evals/.cache/ 下的 sqlite"] -.-> RUN
    RUN --> REP["reports/ · results/ · baselines/"]
    REP --> RES["diagnose / rescore<br/>给已提交结果重新归因、重新判分<br/>只连 MySQL，不调用 LLM"]
  end

  RUN -- "用单轮图 / 会话图作答<br/>执行标准 SQL 与模型 SQL" --> DW
  RES -- "重新执行标准 SQL 与模型 SQL" --> DW
```

### 问数流程

外层是多轮会话图，按会话 id 把历史保存在 SQLite 检查点里：每一轮先把追问改写成独立问题，再按意图分流。普通问题和追问进入单轮问数流水线，追问时参考上一轮的 SQL。修正次数用完后：语法错误直接返回错误，只剩语义提示时告警后照常执行。

```mermaid
flowchart TD
  IN(["用户本轮输入"]) --> C["contextualize<br/>结合上文改写成独立问题，判断意图<br/>（首轮只在时间说不清时改写）"]
  C -- "clarify" --> Q["ask_clarification<br/>interrupt 暂停，等用户回答"]
  Q -- "resume：用户的补充" --> C
  C -- "result_qa 且有上一轮结果" --> A["answer_from_result<br/>直接基于上一轮结果回答"]

  subgraph P["run_pipeline：单轮问数图"]
    K["extract_keywords"] --> RC["recall_column"]
    K --> RV["recall_value"]
    K --> RM["recall_metric"]
    K --> RK["recall_knowledge"]
    RC --> MG["merge_retrieved_info<br/>补齐依赖字段、中间表、主外键"]
    RV --> MG
    RM --> MG
    RK --> MG
    MG --> FT["filter_table"]
    MG --> FM["filter_metric"]
    FT --> X["add_extra_context"]
    FM --> X
    X --> G["generate_sql<br/>追问时参考上一轮 SQL"]
    G --> V{"validate_sql<br/>只读 · EXPLAIN · 语义检查"}
    V -- "有误" --> CS["correct_sql"]
    CS --> V
    V -- "通过" --> R["run_sql"]
  end

  C -- "new / followup" --> K
  A -- "答不了" --> K
  A -- "答出" --> M["remember<br/>追加本轮记录"]
  R --> M
  M --> OUT(["SSE：result / answer / clarify / error"])
  Q --> OUT
  OUT --> SAVE[("QueryService 保存展示记录<br/>SQLite chat_exchange")]
```

| 节点 | 作用 |
| --- | --- |
| `extract_keywords` | jieba 抽取关键词，原始问题本身也作为检索词保留 |
| `recall_column` / `recall_metric` | 大模型扩展检索词，向量化后在 Qdrant 中召回字段和指标 |
| `recall_value` | 大模型扩展取值候选，在 Elasticsearch 中召回字段真实取值（如“华北”） |
| `recall_knowledge` | 精确匹配业务术语（如“高价值会员”“双11当天”），按问题相似度召回已验证的问题-SQL 示例 |
| `merge_retrieved_info` | 合并四路结果，补齐指标依赖字段、术语引用的字段、示例用到的表、关联路径上的中间表和各表主外键，按表组织上下文 |
| `filter_table` / `filter_metric` | 大模型挑出回答问题真正需要的表、字段和指标 |
| `add_extra_context` | 补充当前日期、季度和数据库版本；问题里的“今年”“上个月”“最近 7 天”等相对时间由程序换算成具体日期范围，一并交给 SQL 生成 |
| `generate_sql` / `correct_sql` | 参考术语和示例生成 SQL；校验失败时根据报错做最小修正 |
| `validate_sql` | 只读校验 + `EXPLAIN` + 语义检查（扇出、关联条件、取数据库当前时间） |
| `run_sql` | 执行查询，返回结果和最终 SQL |

## 技术栈

| 模块 | 技术 |
| --- | --- |
| 智能体编排 | LangGraph、LangChain |
| 大模型 | 任意兼容 OpenAI 接口的模型（默认用智谱开放平台的 glm-5.3-flash） |
| Embedding | TEI + `BAAI/bge-large-zh-v1.5`（1024 维） |
| 向量检索 | Qdrant |
| 全文检索 | Elasticsearch 8.19 + IK 分词 |
| 元数据库 / 数仓 | MySQL 8、SQLAlchemy（async）、asyncmy |
| SQL 解析与校验 | sqlglot |
| 后端接口 | FastAPI、SSE |
| 前端 | React 19、Vite、Tailwind CSS、TypeScript |
| 配置与日志 | OmegaConf、loguru |
| 工程工具 | uv、pnpm、ruff、pytest、Docker Compose |

## 项目结构

```text
shopkeeper-agent/
├── app/
│   ├── agent/            # LangGraph 图、State、Context 和各节点
│   ├── api/              # FastAPI 路由、依赖注入、生命周期、请求结构
│   ├── clients/          # MySQL、Qdrant、Elasticsearch、Embedding、SQLite（会话）客户端
│   ├── conf/             # 配置 dataclass 与加载
│   ├── core/             # 日志、request_id 上下文、SQL 安全校验、多轮与会话记录的纯函数
│   ├── entities/         # 业务实体
│   ├── models/           # SQLAlchemy ORM 模型（元数据库）
│   ├── prompt/           # Prompt 加载工具
│   ├── repositories/     # MySQL、Qdrant、Elasticsearch、SQLite（历史会话）数据访问层
│   ├── scripts/          # 示例数据生成、元数据知识库构建脚本
│   └── services/         # 知识库构建服务、问数查询服务
├── data/                 # 本地会话 SQLite 文件 agent.sqlite（运行时生成，不进仓库）
├── conf/                 # app_config.yaml（运行配置）、meta_config.yaml（元数据与术语）、sql_examples.yaml（已验证示例）
├── docker/               # Docker Compose、MySQL 初始化 SQL、ES IK 插件、数仓 SQL 快照
├── docs/                 # 设计文档
├── evals/                # 评测集、判分、评测 runner
├── notebooks/            # 数仓探查、评测教程、评测代码精读、评测历程复盘 notebook
├── frontend/             # React 前端
├── prompts/              # 各节点的 Prompt 模板
├── tests/                # 单元测试
├── main.py               # FastAPI 应用入口
└── pyproject.toml
```

## 快速开始

### 1. 环境要求

- Python ≥ 3.14 与 [uv](https://docs.astral.sh/uv/)
- Node.js 与 pnpm
- Docker 与 Docker Compose

### 2. 安装依赖并配置大模型

```bash
uv sync
cp .env.example .env
```

在 `.env` 中填入大模型 API Key：

```bash
LLM_API_KEY=your_real_api_key
```

默认使用智谱开放平台的 `glm-5.3-flash`（OpenAI 兼容接口），`LLM_API_KEY` 填智谱的 key。换用其他平台时，修改 `conf/app_config.yaml` 中 `llm` 段的 `model_name` 和 `base_url`。临时换模型可以用环境变量 `LLM_MODEL`（如 `LLM_MODEL=glm-4.5-air`），`LLM_THINKING=false` 关闭深度思考，`LLM_TEMPERATURE` 改采样温度（默认 0；有的模型不接受 0，如 `glm-4-9b` 要求在 0.01～0.99 之间，可设 `LLM_TEMPERATURE=0.01`）。

### 3. 下载 Embedding 模型

模型文件较大，不随仓库提交，需要下载到 Docker 挂载目录：

```bash
uv run hf download BAAI/bge-large-zh-v1.5 --local-dir docker/embedding/bge-large-zh-v1.5
```

### 4. 启动基础服务

```bash
docker compose -f docker/docker-compose.yaml up -d
```

| 服务 | 端口 |
| --- | --- |
| MySQL | 3306 |
| Elasticsearch | 9200 |
| Kibana | 5601 |
| Qdrant | 6333 |
| Embedding (TEI) | 8081 |

MySQL 容器首次启动时，会自动执行 `docker/mysql/meta.sql` 和 `docker/mysql/dw.sql`，创建元数据库和数仓的表结构。

### 5. 生成示例数据

```bash
uv run python -m app.scripts.generate_dw_data
```

用固定随机种子生成两年的电商交易数据并写入数仓（约 6 万订单、20 万条行为，耗时十几秒）。每次运行都会重建数仓的表，得到完全相同的数据。想快速试用可以加 `--scale small`，订单和行为数据量为默认的十分之一。

也可以不跑 Python，直接导入仓库里的固定 SQL 快照 `docker/snapshot/dw_snapshot.sql.gz`（数据完全相同，适合用 MySQL 客户端探查数据结构，导入方法和探查用的 SQL 见 [docker/snapshot/README.md](docker/snapshot/README.md)）：

```bash
gunzip -c docker/snapshot/dw_snapshot.sql.gz | docker exec -i mysql mysql -uroot -pdili123
```

### 6. 构建元数据知识库

```bash
uv run python -m app.scripts.build_meta_knowledge -c conf/meta_config.yaml
```

这一步会把表、字段、指标写入 Meta MySQL，把字段和指标的向量写入 Qdrant，并把字段真实取值写入 Elasticsearch。

构建是幂等的，修改 `conf/meta_config.yaml` 后直接重跑即可。如果在配置中删除了整张表或某个指标，需要加 `--reset` 先清空知识库：

```bash
uv run python -m app.scripts.build_meta_knowledge -c conf/meta_config.yaml --reset
```

### 7. 启动后端和前端

```bash
uv run fastapi dev main.py
```

```bash
cd frontend
pnpm install
pnpm dev
```

打开 <http://localhost:5173> 即可使用。后端首次启动时会自动创建 `data/agent.sqlite`，用来保存会话；想清空全部历史会话，停掉后端后删除 `data/` 下的 `agent.sqlite`（以及开启 WAL 产生的 `agent.sqlite-wal`、`agent.sqlite-shm`）即可。Windows 上后端运行期间这些文件被占用，需要先停掉后端再删。前端开发服务器会把 `/api` 代理到 `http://127.0.0.1:8000`；如需修改，复制 `frontend/.env.example` 为 `frontend/.env` 后调整 `VITE_DEV_PROXY_TARGET`。

## 接口说明

`POST /api/query`

```json
{ "query": "2025 年各大区的支付金额，按从高到低排序" }
```

可选字段：`thread_id`（会话 id，追问时带上，同一会话里的问题会结合上文理解；不传则新建会话），`today`（本次查询的“今天”，`YYYY-MM-DD`），`resume`（回答上一条反问的内容，必须同时带 `thread_id`）。

响应为 SSE 流，每条消息形如 `data: {json}`：

| type | 字段 | 含义 |
| --- | --- | --- |
| `session` | `thread_id` | 每次请求的第一条消息，本轮所属的会话 id |
| `progress` | `step`、`status`（running / success / error）、`detail`（可选） | 节点执行进度；`detail` 携带失败原因，例如 SQL 校验报错 |
| `rewrite` | `standalone_question`、`intent`（new / followup / result_qa） | 结合上文改写后实际查询的问题 |
| `clarify` | `question`、`options` | 信息不足时的反问；回答时把选项或自己写的内容作为 `resume` 发回 |
| `answer` | `text` | 针对上一轮结果的提问，直接基于结果给出的回答（不查库） |
| `result` | `data`、`sql`、`truncated`、`max_rows` | 查询结果、最终执行的 SQL、是否因超过行数上限被截断 |
| `error` | `message` | 整次查询失败 |

历史会话接口（前端侧栏使用）：

| 接口 | 返回 |
| --- | --- |
| `GET /api/sessions` | 会话列表：`thread_id`、标题（第一个问题）、创建 / 更新时间、请求次数，按最近更新排序 |
| `GET /api/sessions/{thread_id}` | 该会话每次请求的用户输入和当时推送的事件序列（结果最多保存 200 行），以及是否停在反问处（`pending_clarify`）；不存在时返回 404 |
| `DELETE /api/sessions/{thread_id}` | 删除该会话的界面记录和全部检查点 |

## 示例数据

示例数仓参考淘宝用户行为数据集、京东 JData、Olist 等公开电商数据集的表结构设计，是一个 4 张事实表 + 7 张维度表的星型模型（类目为雪花结构），覆盖 **2024-01-01 ～ 2025-12-31** 两年。设计说明见 [docs/design/dw-schema-v2.md](docs/design/dw-schema-v2.md)。

| 表 | 粒度 | 行数 |
| --- | --- | --- |
| `fact_order` | 一笔订单：状态、下单与支付时间、优惠、运费、应付金额 | 约 5.9 万 |
| `fact_order_item` | 订单中的一个 SKU：件数、成交单价、分摊优惠、实付金额、参与的活动 | 约 8.6 万 |
| `fact_refund` | 一次退款申请：类型、原因、状态、退款金额 | 约 5.9 千 |
| `fact_user_behavior` | 一次浏览 / 收藏 / 加购行为 | 约 19 万 |
| `dim_date` | 一天，含季度、周、节假日 | 731 |
| `dim_region` | 一个城市，含城市等级和大区 | 44 |
| `dim_user` | 一个用户，含年龄段、会员等级、是否付费会员 | 3,000 |
| `dim_category` | 一个三级类目 | 40 |
| `dim_shop` | 一个店铺：自营 / 旗舰店 / 专卖店 / 专营店 | 49 |
| `dim_sku` | 一个 SKU，含标价和成本价 | 317 |
| `dim_activity` | 一个营销活动：618、双 11 等大促和日常活动 | 14 |

数据保留了真实业务中的口径差异，用来检验 Agent 生成的 SQL 在业务上是否正确：

- 订单有已取消、待支付状态，**下单金额 ≠ 支付金额**；
- 订单头和订单明细各有一份金额，两表关联后对订单金额求和会被放大约 60%；
- 退款单独成表，只有“退款成功”才应扣减；
- 同一张日期表被下单日期、支付日期等多个外键引用，同一张地区表被收货城市和用户常住城市引用；
- 大促期间销量明显上升，各品类的价格带、毛利率和退款率不同。

`conf/meta_config.yaml` 中定义了 13 个指标，例如：

| 指标 | 计算口径 |
| --- | --- |
| 下单金额（GMV） | `SUM(fact_order.order_amount)`，包含未支付和已取消订单 |
| 支付金额（销售额） | `SUM(fact_order.order_amount)`，限 `pay_time IS NOT NULL` |
| 净支付金额 | 支付金额 − 退款成功的 `refund_amount` |
| 客单价 / 笔单价 | 支付金额 ÷ 支付买家数 / 支付订单数 |
| 件单价 | 已支付明细 `SUM(pay_amount) ÷ SUM(quantity)` |
| 毛利 | 已支付明细 `SUM(pay_amount − cost_price × quantity)` |
| 退款率 | 退款成功金额 ÷ 支付金额 |
| 浏览转化率 | 支付买家数 ÷ 浏览用户数 |
| 复购率 | 支付订单数 ≥ 2 的买家数 ÷ 支付买家数 |

`conf/app_config.yaml` 中的 `agent.today` 默认固定为数据的最后一天 `2025-12-31`，这样“本月”“去年同期”这类相对时间的问题也能查到数据。接入真实数仓时，把它设为 `null`，就会使用真实的当前日期。

## 主要配置

运行配置位于 `conf/app_config.yaml`：

| 配置项 | 默认值 | 说明 |
| --- | --- | --- |
| `llm.model_name` / `llm.base_url` | `glm-5.3-flash` / 智谱开放平台 | 大模型，需兼容 OpenAI 接口 |
| `llm.thinking` | 不设置（平台默认） | 是否开启深度思考；可用环境变量 `LLM_THINKING=true/false` 覆盖 |
| `llm.temperature` | 不设置（即 0） | 采样温度；可用环境变量 `LLM_TEMPERATURE` 覆盖。不设置时请求和 LLM 缓存键与原来相同 |
| `qdrant.score_threshold` / `qdrant.limit` | 0.6 / 20 | 字段和指标召回的余弦相似度阈值与条数 |
| `es.min_score` / `es.limit` | 2.0 / 20 | 取值召回的 BM25 得分阈值与条数（未归一化，需按数据标定） |
| `agent.max_correct_attempts` | 2 | SQL 校验失败后的最多修正次数 |
| `agent.max_result_rows` | 1000 | 单次查询最多返回的行数 |
| `agent.max_execution_ms` | 30000 | 单条查询最长执行时间（毫秒） |
| `agent.today` | `2025-12-31` | 注入给模型的“今天”，`null` 表示使用真实日期 |
| `conversation.history_turns` / `conversation.result_preview_rows` | 3 / 5 | 追问改写时参考的最近轮数，以及每轮结果在会话记忆中保留的行数 |
| `conversation.answer_max_rows` | 200 | 上一轮结果不超过这么多行时，针对结果的提问直接回答、不再查库 |
| `conversation.enable_clarify` / `conversation.contextualize_first_turn` | `true` / `false` | 信息不足时是否反问；是否所有首轮都经过改写（关闭时只有“最近卖得怎么样”这类没说时间长度的首轮才改写、可能反问，其余首轮不多花 LLM 调用） |
| `conversation.sqlite_path` | `data/agent.sqlite` | 会话检查点和历史会话记录的 SQLite 文件，相对路径按项目根目录解析 |
| `conversation.saved_result_rows` | 200 | 历史会话里每次查询保存的结果行数上限 |
| `api.cors_origins` | `localhost:5173` | 允许跨域访问的前端地址 |

要接入自己的数仓，需要修改 `conf/meta_config.yaml`：声明要纳入的表（描述中写明粒度）和字段（角色、描述、别名、是否同步取值，外键还要写明关联目标 `ref`），以及指标（描述、计算公式、依赖字段），然后重新构建知识库。构建前会自动检查 `ref` 和指标依赖的字段是否都存在。

## 开发

```bash
uv run ruff check --fix .   # 代码检查
uv run ruff format .        # 格式化
uv run pytest               # 单元测试
uv run python -m evals.check_dataset   # 在数仓上校验评测集与示例
uv run python -m evals.runner          # 问数 Agent 答题打分（需要 LLM）
uv run python -m evals.runner --multiturn teacher   # 多轮追问评测（free 为整段自由对话）
uv run python -m evals.runner --llm-cache evals/.cache/glm-5.3-flash.sqlite   # 回放仓库里的录制缓存，不调用 LLM
uv run python -m evals.runner --diagnose               # 答错的题再做干预实验，判断错在哪一环（额外调用 LLM）
uv run python -m evals.diagnose evals/results/glm-5.3-flash/evalfix   # 给已有评测结果补错误类型（不调用 LLM；--write 写回结果文件）
uv run python -m evals.rescore evals/results/*/*      # 改了判分规则后，用当前规则给已提交结果重新判分（不调用 LLM；--write 写回）
cd frontend && pnpm lint    # 前端类型检查
```

`notebooks/` 下有四本 notebook，依赖不在默认安装里，先运行 `uv sync --group notebook`：

- `dw_explore.ipynb`：探查数仓，包括表与字段、指标口径速算、对账与外键自检、常见分析写法
- `eval_tutorial.ipynb`：评测教程，讲评测的思路、判分规则、归因和回归门禁，并解读 `evals/results/glm-5.3-flash/` 里的真实评测结果
- `eval_code_walkthrough.ipynb`：评测代码精读，逐个文件讲 `evals/` 的设计和工程手法，带着问题重读真实结果（置信区间、配对比较、失败是否独立、分数是否依赖运行日期），并列出精读中发现的评测代码问题和练习；不需要 LLM key
- `eval_journey.ipynb`：评测历程复盘，按“遇到的问题 → 分析原因 → 解决方案”串起评测 rubric 的设计思路、尺子（判分规则、门禁、执行环境）的每次调整、题目的扩展、三个模型的单轮对照（含程序换算相对时间的配对回放、门禁复核，修复舍入规则误判后的重判，以及舍入复核的第二轮：按数据流判断哪些舍入可以去掉、归因与判分用同一把尺子）、复杂分析题和多轮评测，最后整理成一份 rubric 设计清单；只读已提交的结果，不需要 LLM key 和数据库

架构说明、开发约定和已知问题见 [CLAUDE.md](CLAUDE.md)。

## 当前限制与规划

- **会话只面向本地单人使用**：会话存在本地 SQLite 文件里，没有账号和权限隔离，也没有自动过期清理；多 worker 部署时同一会话的锁不起作用。首轮问题只对“最近”这类说不清时间长度的说法反问，其他首轮歧义不会反问。
- **评测**：glm-5.3-flash 最初的基线是单轮 91%（原问法 96%、换问法 86%），多轮自由对话的追问轮 96%、整段对话成功率 91%。修复评测工具并做了几项快速修复（JSON 容错、“销量”术语、浏览转化率口径、禁止取数据库当前时间）后，单轮 98%（后来上线舍入复核重判为 97%）、多轮自由对话全部轮次 98%（结果在 `evals/results/glm-5.3-flash/quickfix`；这几项修复针对的就是评测里的失败题，提升幅度偏乐观）。28 段多轮对话上，改进反问规则并让首轮“最近卖得怎么样”这类问题也能反问之后，teacher / free 两种模式都从 58～59/61 提升到 61/61，该问没问、不该问却问都降到 0（`evals/results/glm-5.3-flash/mt_*_clarify_*`，同样是针对失败题做的改进）。11 道复杂分析题上 `glm-5.3-flash` 为 81.8%；换成不开深度思考的 `glm-4.5-air`，原 50 题只有 38%、复杂题 13.6%，失败里很大一部分是把“今年”理解成 2024 年；小模型 `glm-4-9b`（`LLM_TEMPERATURE=0.01`）原 50 题 23%、复杂题 0%，主要错在把日期键当日期用和金额口径，结果和解读见 `notebooks/eval_tutorial.ipynb` 和 `notebooks/eval_journey.ipynb` 第 3 节。把问题里的相对时间改由程序换算成日期范围之后（同一份 LLM 缓存配对回放），`glm-4.5-air` 原 50 题 37% → 61%（把年份写成 2024 年 28 → 3 次）、`glm-4-9b` 23% → 36%，没有相对时间的作答基本不变；`glm-5.3-flash` 看不出效果（97% → 95%，逐条复核后真正由对变错的只有 1 次，与时间无关，另有 1 次是改动前被判分的舍入规则误判为对），门禁当时判为退化，逐条复核后看不出改动的效果（`evals/results/<模型>/*_rt_before`、`*_rt`）；回归门禁的基线已更新为相对时间换算之后的 `quickfix_rt`（95%，`evals/baselines/glm-5.3-flash.json`）；还没有接入 CI。评测工具已修复精读发现的问题：基线门禁给出“退化 / 需人工确认 / 通过”三档结论，只把新增的必过题失败当退化、只在共同作答上比较准确率；执行 SQL 时固定为题目的“今天”、显式设定超时上限，分数不再随跑评测的日期和数据库连接池的状态变化（详见 `notebooks/eval_code_walkthrough.ipynb` 第 11 节）。判分接受“四舍五入后相等”曾放过影响小于舍入精度的口径错误，现在只靠这条规则才判对的作答会去掉 SQL 里只影响表示形式的舍入重新执行再判（`evals/rounding.py`，变异匹配和干预实验也用同样的复核），已提交结果已用 `evals.rescore` 重判（`quickfix` 98% → 97%）。仍未解决：生成数据里没有跨年支付的订单，按年筛选的题测不出日期角色错误（见 `notebooks/eval_journey.ipynb` 3.5～3.7 节）。
- **生产化能力**：权限控制、多租户、查询缓存、限流、监控告警等暂未涉及。

开源项目借鉴评估、多轮问数（基于 LangGraph checkpointer）方案和后续路线见 [docs/design/borrowing-and-roadmap.md](docs/design/borrowing-and-roadmap.md)。

## 致谢与许可证

本项目基于 [didilili/shopkeeper-agent](https://github.com/didilili/shopkeeper-agent) 二次开发。

以 [MIT License](LICENSE) 开源。
