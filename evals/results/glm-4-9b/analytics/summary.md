# 评测报告 20261206-115240

- 答题方式：`agent`；评测集：`evals/datasets/analytics.yaml`；题目数：22
- 配置：few-shot 示例 开；SQL 语义检查 开
- **准确率：0.0%**（0/22）
- 必过题失败：无
- 平均 LLM 调用 7.27 次、16329.2 tokens、耗时 22.86 秒；最终 SQL 仍有语义检查提示的题 3 道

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
| share | 2 | 0 | 0% |
| topn_group | 2 | 0 | 0% |

## 失败环节分布

| 环节 | 题数 |
| --- | --- |
| 结果不符 | 10 |
| SQL不可执行 | 6 |
| 过滤误删 | 5 |
| 召回遗漏 | 1 |

## 按错误类型统计

| 错误类型 | 次数 |
| --- | --- |
| 未匹配（见结构差异） | 15 |
| SQL不可执行 | 6 |
| 先筛选再开窗，取数范围不够 | 1 |

## 干预实验推断的出错环节

原上下文不用缓存重新生成就答对记为“不稳定”；否则理想上下文答错记为“生成”，理想上下文答对时，跳过过滤也答对记为“过滤”，否则记为“召回”。

| 环节 | 次数 |
| --- | --- |
| 生成 | 21 |
| 召回 | 1 |

## 失败明细

| 题目 | 问法 | 环节 | 错误类型 | 干预推断 | 说明 |
| --- | --- | --- | --- | --- | --- |
| pareto_01 | question | 结果不符 | 未匹配（见结构差异） | 生成 | 求和字段不同：模型 pay_amount，标准 pay_amount、sales; 少了分组：sku_id; 窗口函数不同：模型 无，标准 SUM |
| pareto_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 时间筛选的日期角色不同：模型 无，标准 支付（pay_date_id）; 求和字段不同：模型 item_amount，标准 pay_amount、sales; 少了分组：sku_id; 窗口函数不同：模型 无，标准 SUM |
| topn_group_01 | question | 过滤误删 | 未匹配（见结构差异） | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'd2.brand_name' in 'field list'") |
| topn_group_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 求和字段不同：模型 item_amount，标准 pay_amount; 窗口函数不同：模型 无，标准 ROWNUMBER; 使用了当前时间函数：CURRENT_DATE; 多了 LIMIT |
| mom_01 | question | 结果不符 | 先筛选再开窗，取数范围不够 | 生成 | 时间筛选的日期角色不同：模型 date_id、year、支付（pay_date_id），标准 支付（pay_date_id）; 多了表：dim_date; 多了分组：month; 少了分组：FLOOR(pay_date_id / 100) |
| mom_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 时间筛选的日期角色不同：模型 date_id、支付（pay_date_id），标准 支付（pay_date_id）; 多了表：dim_date; 多了分组：DATE_FORMAT(date_id, '%Y-%m'); 少了分组：FLOOR(pay_date_id / 100) |
| moving_avg_01 | question | SQL不可执行 | SQL不可执行 | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order_item.pay_date_id' in 'on clause'") |
| moving_avg_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 date_id、month、支付（pay_date_id），标准 date_id、支付（pay_date_id）; 多了表：dim_date; 多了分组：day; 少了分组：pay_date_id |
| running_total_01 | question | SQL不可执行 | SQL不可执行 | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1055, "Expression #3 of SELECT list is not in GROUP BY clause and contains nonaggregated column 'dw.f.order_amount' whic |
| running_total_01 | paraphrase_1 | SQL不可执行 | SQL不可执行 | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1055, "Expression #3 of SELECT list is not in GROUP BY clause and contains nonaggregated column 'dw.fact_order_item.item |
| share_01 | question | 结果不符 | 未匹配（见结构差异） | 生成 | 求和字段不同：模型 item_amount，标准 pay_amount |
| share_01 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | 召回 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1055, "Expression #3 of SELECT list is not in GROUP BY clause and contains nonaggregated column 'dw.o.pay_time' which is |
| first_purchase_01 | question | 结果不符 | 未匹配（见结构差异） | 生成 | 多了表：fact_order_item; 求和字段不同：模型 pay_amount，标准 order_amount; 少了分组：user_id |
| first_purchase_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 下单（order_date_id），标准 支付（pay_date_id）; 多了表：dim_user; 少了分组：user_id; 多了取值条件：已支付; 使用了当前时间函数：CURRENT_DATE |
| cohort_01 | question | SQL不可执行 | SQL不可执行 | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1052, "Column 'year' in field list is ambiguous") |
| cohort_01 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(3593, "You cannot use the window function 'count' in this context.'") |
| consecutive_01 | question | 过滤误删 | 未匹配（见结构差异） | 生成 | 时间筛选的日期角色不同：模型 支付（pay_time），标准 date_id、支付（pay_date_id）; 少了表：dim_date; 少了分组：g; 窗口函数不同：模型 无，标准 ROWNUMBER |
| consecutive_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 时间筛选的日期角色不同：模型 下单（order_date_id），标准 date_id、支付（pay_date_id）; 少了表：dim_date; 少了分组：g; 窗口函数不同：模型 无，标准 ROWNUMBER |
| median_01 | question | SQL不可执行 | SQL不可执行 | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1064, "You have an error in your SQL syntax; check the manual that corresponds to your MySQL server version for the righ |
| median_01 | paraphrase_1 | SQL不可执行 | SQL不可执行 | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1064, "You have an error in your SQL syntax; check the manual that corresponds to your MySQL server version for the righ |
| interval_01 | question | 召回遗漏 | 未匹配（见结构差异） | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1582, "Incorrect parameter count in the call to native function 'DATEDIFF'") |
| interval_01 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1582, "Incorrect parameter count in the call to native function 'DATEDIFF'") |
