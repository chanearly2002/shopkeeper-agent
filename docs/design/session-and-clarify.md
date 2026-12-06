# 会话持久化、前端会话体验与反问能力改进方案

适用范围：本人本地使用（含 Windows + Docker），**不考虑多用户、账号和权限隔离**；目标是本地用起来顺畅：服务重启不丢会话、刷新页面能接着聊、历史会话能找回、该问时会问、不该问时不打扰。

## 一、会话持久化：SQLite checkpointer

### 1.1 现状

会话图 `app/agent/session_graph.py` 用 `InMemorySaver` 作为 LangGraph 的 checkpointer，会话状态（历史轮次、上一轮结果、停在反问处的暂停点）存在 FastAPI 进程的内存里：服务重启即丢失，内存只增不减。

### 1.2 方案

把 checkpointer 换成官方的 `AsyncSqliteSaver`（`langgraph-checkpoint-sqlite`，依赖 `aiosqlite`），会话图和节点代码都不变。

| 项 | 做法 |
| --- | --- |
| 文件位置 | `data/agent.sqlite`（项目根目录下，`data/` 加入 `.gitignore`），配置项 `conversation.sqlite_path`，相对路径按项目根目录解析，启动时自动建目录 |
| 生命周期 | 新增 `app/clients/sqlite_client_manager.py`（与其他 client manager 同样的 `init()` / `close()` 写法），在 `lifespan` 里打开连接、`await saver.setup()`（自动建检查点表）、编译会话图；`QueryService` 从这里取会话图 |
| 调试脚本与评测 | `uv run python -m app.agent.session_graph` 和 `evals/multiturn.py` 仍用 `InMemorySaver`，不会把评测会话写进你的历史 |
| 同一会话的并发 | `QueryService` 里按 `thread_id` 加 `asyncio.Lock`：同一个会话的两次请求排队执行，解决“两个请求交错让历史错乱”的已知问题（单进程足够，本地就是单进程） |
| 客户端中途断开 | 与现在一致：本轮没进入 `remember`，检查点停在本轮之前，下次提问从头开始；断开的这一轮也不写入展示表 |
| 体积 | 每轮会写几份带完整历史的检查点，本地单人使用一段对话通常几十 KB～几 MB。前端可以删除会话（同时删检查点）；不做自动过期 |

### 1.3 为什么还要两张展示表

检查点是给图“恢复执行”用的：序列化的二进制、一轮好几份、只保留结果的前 5 行预览，不适合拿来渲染页面。前端要恢复的是“当时看到的样子”（结果表、SQL、改写横幅、流程图状态、反问卡片），所以在**同一个 SQLite 文件**里再建两张表，由 `QueryService` 在每次请求正常结束时写入：

```sql
chat_session (thread_id PK, title, created_at, updated_at, exchange_count)
chat_exchange (thread_id, seq, user_text, is_resume, payload_json, created_at, PK (thread_id, seq))
```

- 一次请求 = 一条 `chat_exchange`：用户这条消息 + 助手这条回复（与前端的消息结构一一对应）
- `payload_json` 就是前端渲染助手消息需要的全部内容：状态、正文、改写、反问、结果行（最多 `conversation.saved_result_rows` = 200 行，超出标记截断）、SQL、各步骤最终状态、错误
- `title` 取会话第一个问题；`updated_at` 用于按最近使用排序

### 1.4 新增接口

| 接口 | 返回 |
| --- | --- |
| `GET /api/sessions` | 会话列表：`thread_id`、标题、更新时间、轮数，按最近更新排序 |
| `GET /api/sessions/{thread_id}` | 该会话的全部 exchange（用于渲染），以及是否停在反问处（从检查点判断，用来恢复反问卡片） |
| `DELETE /api/sessions/{thread_id}` | 删除展示记录和全部检查点（`adelete_thread`） |

## 二、前端会话体验

1. **左侧“历史会话”列表**：标题、相对时间、轮数；点击切换，悬停出现删除按钮；流式输出期间禁止切换和删除
2. **刷新 / 重启后自动恢复**：`localStorage` 记住当前会话 id（读写都包 try/catch），页面加载时调用 `GET /api/sessions/{id}` 恢复全部消息，包括结果表、SQL、改写横幅、流程图和未回答的反问卡片；会话已被删除时回到空白页
3. **新会话**：沿用现有按钮，同时清掉本地记住的 id；第一轮结束后列表自动刷新
4. **历史结果**：只保存前 200 行，表格下方说明“历史记录只保存了前 200 行，重新提问可查看完整结果”
5. **后端不可用时**：列表加载失败不影响提问，只在列表区域显示一行提示

## 三、反问能力

### 3.1 现状问题（来自多轮评测）

| 问题 | 例子 | 原因 |
| --- | --- | --- |
| 该问没问 | `mt_clarify_01`：上文是“2025 年 12 月华南大区”，用户问“那最近的呢？” | 规则只写了“时间范围完全没有给出”，模型认为上文有时间可以承接，直接把“最近”塞进问题 |
| 不该问却问 | `mt_ellipsis_03`：上文先问小米、再问耐克，用户问“它的件单价” | 规则“指代对象有多个候选”太宽，模型把“历史里出现过多个品牌”当成了多个候选 |
| 首轮不会问 | 首次提问“最近卖得怎么样” | 首轮默认跳过改写节点（省一次 LLM 调用），根本没有机会反问 |
| 测不出改进 | 需要反问的对话只有 2 段 | 样本太少 |

### 3.2 改法

1. **先补评测题**（改提示词之前）：在 `multiturn.yaml` 新增 6 段对话，3 段该问、3 段不该问：
   - 该问：首轮“最近”没有时间范围（首轮反问）、追问里“最近”替换掉上文的明确时间、同一轮结果里有多个候选时说“那个”
   - 不该问：历史里先后出现两个对象时说“它”（默认最近一轮）、“和去年比”（基准明确）、“最近一个月”（时间明确）
   - 评测集允许首轮标注 `clarify`（目前校验只允许首轮是 `new`）
2. **改写提示词的反问规则**：
   - “最近”“近期”“这段时间”这类没有具体范围的说法，即使上文有明确时间，也要反问（因为用户在主动换时间范围，但没说多长）
   - “它 / 这个 / 那个”默认指最近一轮的对象；只有**最近一轮结果里**有多个候选、而且用户没有说是哪一个时才反问
   - few-shot 各加一个正例和反例（统一用 2024 年、与评测题不同的实体）
3. **首轮反问，不增加普通首轮的成本**：新增纯函数 `needs_first_turn_check(question)`，首轮问题里有模糊时间词、又没有任何明确时间表达时，才让首轮走改写节点（可能反问）；其他首轮仍然跳过 LLM。保留 `conversation.contextualize_first_turn` 开关（打开后所有首轮都走改写）

### 3.3 验证

- 多轮评测 teacher / free 改动前后对比：意图准确率、意图混淆（该问没问 `clarify→followup`、不该问却问 `followup→clarify` 分开统计）、反问类对话成功率
- 新增题先跑 `check_dataset` 和 gold 100% / trap 0% 自检
- 单轮评测不受影响（单轮 runner 不经过会话图）

## 四、实施顺序

1. 本文档
2. 反问评测题 → 提示词与首轮检测 → 多轮评测前后对比
3. SQLite 持久化 + 展示表 + 三个接口（单元测试：展示记录的读写、会话列表排序、删除；集成验证：重启服务后继续追问、在反问处重启后回答）
4. 前端会话列表、自动恢复、删除
5. 文档：CLAUDE.md、README（新目录 `data/`、新配置、新接口、Windows 说明）

## 五、对你本地环境的影响

- 新增依赖 `langgraph-checkpoint-sqlite`，`uv sync` 会自动安装，纯 Python，Windows 可用
- 新增 `data/agent.sqlite`（不进仓库）；想清空所有历史时删掉这个文件即可
- 不改动 MySQL、Qdrant、ES，不需要重建知识库
