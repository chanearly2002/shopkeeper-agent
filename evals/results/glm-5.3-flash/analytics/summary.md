# 评测报告 20261205-174243

- 答题方式：`agent`；评测集：`evals/datasets/analytics.yaml`；题目数：22
- 配置：few-shot 示例 开；SQL 语义检查 开
- **准确率：68.2%**（15/22）
- 必过题失败：无
- 平均 LLM 调用 6.0 次、21885.6 tokens、耗时 114.47 秒；最终 SQL 仍有语义检查提示的题 0 道

## 分类别

| 类别 | 题数 | 通过 | 准确率 |
| --- | --- | --- | --- |
| cohort | 2 | 0 | 0% |
| consecutive | 2 | 2 | 100% |
| first_purchase | 2 | 2 | 100% |
| interval | 2 | 1 | 50% |
| median | 2 | 2 | 100% |
| moving_window | 2 | 1 | 50% |
| pareto | 2 | 2 | 100% |
| period_compare | 2 | 1 | 50% |
| running_total | 2 | 0 | 0% |
| share | 2 | 2 | 100% |
| topn_group | 2 | 2 | 100% |

## 失败环节分布

| 环节 | 题数 |
| --- | --- |
| 结果不符 | 5 |
| 过滤误删 | 2 |

## 按错误类型统计

| 错误类型 | 次数 |
| --- | --- |
| 未匹配（见结构差异） | 6 |
| 本题陷阱（period_compare） | 1 |

## 干预实验推断的出错环节

原上下文不用缓存重新生成就答对记为“不稳定”；否则理想上下文答错记为“生成”，理想上下文答对时，跳过过滤也答对记为“过滤”，否则记为“召回”。

| 环节 | 次数 |
| --- | --- |
| 生成 | 3 |
| 不稳定 | 3 |
| 召回 | 1 |

## 失败明细

| 题目 | 问法 | 环节 | 错误类型 | 干预推断 | 说明 |
| --- | --- | --- | --- | --- | --- |
| mom_01 | paraphrase_1 | 结果不符 | 本题陷阱（period_compare） | 生成 | 多了分组：month_id; 少了分组：FLOOR(pay_date_id / 100) |
| moving_avg_01 | question | 结果不符 | 未匹配（见结构差异） | 不稳定 | 时间筛选的日期角色不同：模型 支付（pay_date_id），标准 date_id、支付（pay_date_id）; 求和字段不同：模型 day_sales、order_amount，标准 order_amount; 多了分组：d; 少了分组：pay_date_id; 窗口函数不同：模型 SUM，标准 AVG |
| running_total_01 | question | 结果不符 | 未匹配（见结构差异） | 不稳定 | 求和字段不同：模型 monthly_sales、order_amount，标准 order_amount、sales; 多了分组：(pay_date_id DIV 100) % 100; 少了分组：FLOOR(pay_date_id / 100) |
| running_total_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 召回 | 时间筛选的日期角色不同：模型 date_id、支付（pay_date_id），标准 支付（pay_date_id）; 多了表：dim_date; 求和字段不同：模型 order_amount，标准 order_amount、sales; 多了分组：month; 少了分组：FLOOR(pay_date_id / 100) |
| cohort_01 | question | 结果不符 | 未匹配（见结构差异） | 生成 | 多了分组：pay_month、user_cnt; 少了分组：FLOOR(pay_date_id / 100) |
| cohort_01 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | 生成 | 时间筛选的日期角色不同：模型 date_id、first_pay_time、month、year、支付（pay_date_id），标准 支付（pay_date_id）; 多了表：dim_date; 标准答案对 user_id 去重计数，模型没有去重; 多了分组：month、month_no; 少了分组：FLOOR(pa |
| interval_01 | question | 过滤误删 | 未匹配（见结构差异） | 不稳定 | 求和字段不同：模型 无，标准 gap |
