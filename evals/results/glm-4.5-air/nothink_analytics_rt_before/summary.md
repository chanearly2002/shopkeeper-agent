# 评测报告 20261206-131946

- 答题方式：`agent`；评测集：`evals/datasets/analytics.yaml`；题目数：22
- 配置：few-shot 示例 开；SQL 语义检查 开
- **准确率：4.5%**（1/22）
- 必过题失败：无
- 平均 LLM 调用 7.0 次、15062.6 tokens、耗时 26.06 秒；最终 SQL 仍有语义检查提示的题 1 道

## 分类别

| 类别 | 题数 | 通过 | 准确率 |
| --- | --- | --- | --- |
| cohort | 2 | 0 | 0% |
| consecutive | 2 | 0 | 0% |
| first_purchase | 2 | 0 | 0% |
| interval | 2 | 0 | 0% |
| median | 2 | 0 | 0% |
| moving_window | 2 | 0 | 0% |
| pareto | 2 | 0 | 0% |
| period_compare | 2 | 0 | 0% |
| running_total | 2 | 0 | 0% |
| share | 2 | 1 | 50% |
| topn_group | 2 | 0 | 0% |

## 失败环节分布

| 环节 | 题数 |
| --- | --- |
| 结果不符 | 13 |
| SQL不可执行 | 4 |
| 过滤误删 | 3 |
| 召回遗漏 | 1 |

## 按错误类型统计

| 错误类型 | 次数 |
| --- | --- |
| 未匹配（见结构差异） | 15 |
| SQL不可执行 | 4 |
| 先筛选再开窗，取数范围不够 | 1 |
| 本题陷阱（consecutive） | 1 |

## 失败明细

| 题目 | 问法 | 环节 | 错误类型 | 干预推断 | 说明 |
| --- | --- | --- | --- | --- | --- |
| pareto_01 | question | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'f.pay_time' in 'where clause'") |
| pareto_01 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'cumulative_ratio' in 'field list'") |
| topn_group_01 | question | 结果不符 | 未匹配（见结构差异） | - | 窗口函数不同：模型 无，标准 ROWNUMBER; 多了 LIMIT |
| topn_group_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 窗口函数不同：模型 无，标准 ROWNUMBER; 多了 LIMIT |
| mom_01 | question | 结果不符 | 先筛选再开窗，取数范围不够 | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 date_id、year、支付（pay_date_id），标准 支付（pay_date_id）; 多了表：dim_date; 求和字段不同：模型 无，标准 order_amount; 多了分组：month; 少了分组：FLOOR |
| mom_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 date_id、year、支付（pay_date_id），标准 支付（pay_date_id）; 多了表：dim_date; 多了分组：month; 少了分组：FLOOR(pay_date_id / 100) |
| moving_avg_01 | question | SQL不可执行 | SQL不可执行 | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(3593, "You cannot use the window function 'sum' in this context.'") |
| moving_avg_01 | paraphrase_1 | SQL不可执行 | SQL不可执行 | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(3593, "You cannot use the window function 'sum' in this context.'") |
| running_total_01 | question | 结果不符 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 date_id、year、支付（pay_date_id），标准 支付（pay_date_id）; 多了表：dim_date; 求和字段不同：模型 无，标准 order_amount、sales; 多了分组：month、year; |
| running_total_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 date_id、year、支付（pay_date_id），标准 支付（pay_date_id）; 多了表：dim_date; 求和字段不同：模型 order_amount，标准 order_amount、sales; 多了分组： |
| share_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 窗口函数不同：模型 无，标准 SUM |
| first_purchase_01 | question | 结果不符 | 未匹配（见结构差异） | - | 多了表：dim_user |
| first_purchase_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 支付（pay_time）、注册（register_date），标准 支付（pay_date_id）; 多了表：dim_user、fact_order_item; 求和字段不同：模型 pay_amount，标准 order_amount; 少了分组：user_id |
| cohort_01 | question | 结果不符 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 date_id、full_date、支付（pay_date_id），标准 支付（pay_date_id）; 多了表：dim_date; 多了分组：full_date; 少了分组：FLOOR(pay_date_id / 100)、 |
| cohort_01 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1111, 'Invalid use of group function') |
| consecutive_01 | question | 结果不符 | 本题陷阱（consecutive） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 支付（pay_date_id），标准 date_id、支付（pay_date_id）; 少了表：dim_date; 少了分组：g; 窗口函数不同：模型 无，标准 ROWNUMBER |
| consecutive_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 date_id、month、下单（order_date_id），标准 date_id、支付（pay_date_id）; 少了分组：g; 窗口函数不同：模型 无，标准 ROWNUMBER |
| median_01 | question | SQL不可执行 | SQL不可执行 | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1064, "You have an error in your SQL syntax; check the manual that corresponds to your MySQL server version for the righ |
| median_01 | paraphrase_1 | SQL不可执行 | SQL不可执行 | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1064, "You have an error in your SQL syntax; check the manual that corresponds to your MySQL server version for the righ |
| interval_01 | question | 召回遗漏 | 未匹配（见结构差异） | - | OperationalError: (asyncmy.errors.OperationalError) (3024, 'Query execution was interrupted, maximum statement execution time exceeded') [SQL: SELECT AVG(DATEDI |
| interval_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 求和字段不同：模型 无，标准 gap; 窗口函数不同：模型 LEAD，标准 LAG |
