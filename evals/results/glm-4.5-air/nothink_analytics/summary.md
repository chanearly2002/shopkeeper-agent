# 评测报告 20261205-181727

- 答题方式：`agent`；评测集：`evals/datasets/analytics.yaml`；题目数：22
- 配置：few-shot 示例 开；SQL 语义检查 开
- **准确率：13.6%**（3/22）
- 必过题失败：无
- 平均 LLM 调用 6.95 次、14942.5 tokens、耗时 51.17 秒；最终 SQL 仍有语义检查提示的题 0 道

## 分类别

| 类别 | 题数 | 通过 | 准确率 |
| --- | --- | --- | --- |
| cohort | 2 | 0 | 0% |
| consecutive | 2 | 0 | 0% |
| first_purchase | 2 | 0 | 0% |
| interval | 2 | 1 | 50% |
| median | 2 | 0 | 0% |
| moving_window | 2 | 0 | 0% |
| pareto | 2 | 0 | 0% |
| period_compare | 2 | 0 | 0% |
| running_total | 2 | 1 | 50% |
| share | 2 | 1 | 50% |
| topn_group | 2 | 0 | 0% |

## 失败环节分布

| 环节 | 题数 |
| --- | --- |
| 结果不符 | 8 |
| SQL不可执行 | 6 |
| 过滤误删 | 3 |
| 流程异常 | 1 |
| 召回遗漏 | 1 |

## 按错误类型统计

| 错误类型 | 次数 |
| --- | --- |
| 未匹配（见结构差异） | 11 |
| SQL不可执行 | 6 |
| 流程异常 | 1 |
| 本题陷阱（period_compare） | 1 |

## 干预实验推断的出错环节

原上下文不用缓存重新生成就答对记为“不稳定”；否则理想上下文答错记为“生成”，理想上下文答对时，跳过过滤也答对记为“过滤”，否则记为“召回”。

| 环节 | 次数 |
| --- | --- |
| 生成 | 17 |
| 过滤 | 1 |

## 失败明细

| 题目 | 问法 | 环节 | 错误类型 | 干预推断 | 说明 |
| --- | --- | --- | --- | --- | --- |
| pareto_01 | question | 过滤误删 | 未匹配（见结构差异） | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'f.pay_time' in 'where clause'") |
| pareto_01 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 无，标准 支付（pay_date_id）; 少了表：fact_order; 求和字段不同：模型 pay_amount、total_sales_amount，标准 pay_amount、sales; 少了分组：sku_id |
| topn_group_01 | question | 流程异常 | 流程异常 | - | InternalServerError: upstream request failed |
| topn_group_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 窗口函数不同：模型 无，标准 ROWNUMBER; 多了 LIMIT |
| mom_01 | question | 结果不符 | 本题陷阱（period_compare） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 date_id、year、支付（pay_date_id），标准 支付（pay_date_id）; 多了表：dim_date; 求和字段不同：模型 无，标准 order_amount; 多了分组：month; 少了分组：FLOOR |
| mom_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 date_id、year、支付（pay_date_id），标准 支付（pay_date_id）; 多了表：dim_date; 多了分组：month; 少了分组：FLOOR(pay_date_id / 100) |
| moving_avg_01 | question | SQL不可执行 | SQL不可执行 | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(3593, "You cannot use the window function 'sum' in this context.'") |
| moving_avg_01 | paraphrase_1 | SQL不可执行 | SQL不可执行 | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(3593, "You cannot use the window function 'sum' in this context.'") |
| running_total_01 | paraphrase_1 | SQL不可执行 | SQL不可执行 | 过滤 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1055, "Expression #3 of SELECT list is not in GROUP BY clause and contains nonaggregated column 'dw.fact_order.pay_time' |
| share_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 窗口函数不同：模型 无，标准 SUM |
| first_purchase_01 | question | 结果不符 | 未匹配（见结构差异） | 生成 | 多了表：dim_user |
| first_purchase_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 时间筛选的日期角色不同：模型 支付（pay_time）、注册（register_date），标准 支付（pay_date_id）; 多了表：dim_user、fact_order_item; 求和字段不同：模型 pay_amount，标准 order_amount; 少了分组：user_id |
| cohort_01 | question | 结果不符 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 date_id、full_date、支付（pay_date_id），标准 支付（pay_date_id）; 多了表：dim_date; 多了分组：full_date; 少了分组：FLOOR(pay_date_id / 100)、 |
| cohort_01 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1111, 'Invalid use of group function') |
| consecutive_01 | question | SQL不可执行 | SQL不可执行 | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：SQL 无法解析：Invalid expression / Unexpected token. Line 1, Col: 568.   3.date BETWEEN '2025-11-01' AND '2025-11-30' GROUP BY |
| consecutive_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 时间筛选的日期角色不同：模型 下单（order_date_id），标准 date_id、支付（pay_date_id）; 少了表：dim_date; 少了分组：g; 窗口函数不同：模型 无，标准 ROWNUMBER |
| median_01 | question | SQL不可执行 | SQL不可执行 | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1064, "You have an error in your SQL syntax; check the manual that corresponds to your MySQL server version for the righ |
| median_01 | paraphrase_1 | SQL不可执行 | SQL不可执行 | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1064, "You have an error in your SQL syntax; check the manual that corresponds to your MySQL server version for the righ |
| interval_01 | question | 召回遗漏 | 未匹配（见结构差异） | 生成 | 求和字段不同：模型 无，标准 gap; 窗口函数不同：模型 无，标准 LAG |

> 2026-12-06 用当前 evals/compare.py 重判（年月标签双向互认、4 位小数标准值精度规则）；重判前准确率 13.6%
