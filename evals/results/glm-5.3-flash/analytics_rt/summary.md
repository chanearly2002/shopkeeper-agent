# 评测报告 20261206-124846

- 答题方式：`agent`；评测集：`evals/datasets/analytics.yaml`；题目数：22
- 配置：few-shot 示例 开；SQL 语义检查 开
- **准确率：86.4%**（19/22）
- 必过题失败：无
- 平均 LLM 调用 6.0 次、21741.8 tokens、耗时 82.7 秒；最终 SQL 仍有语义检查提示的题 0 道

## 分类别

| 类别 | 题数 | 通过 | 准确率 |
| --- | --- | --- | --- |
| cohort | 2 | 1 | 50% |
| consecutive | 2 | 2 | 100% |
| first_purchase | 2 | 2 | 100% |
| interval | 2 | 1 | 50% |
| median | 2 | 2 | 100% |
| moving_window | 2 | 1 | 50% |
| pareto | 2 | 2 | 100% |
| period_compare | 2 | 2 | 100% |
| running_total | 2 | 2 | 100% |
| share | 2 | 2 | 100% |
| topn_group | 2 | 2 | 100% |

## 失败环节分布

| 环节 | 题数 |
| --- | --- |
| 过滤误删 | 2 |
| 结果不符 | 1 |

## 舍入复核

只靠“接受四舍五入”才判对的作答，去掉 SQL 输出列上的舍入函数重新执行再判（evals/rounding.py）。

| 结论 | 次数 |
| --- | --- |
| 只靠舍入规则判对：去掉舍入后仍与标准答案相等 | 5 |

## 按错误类型统计

| 错误类型 | 次数 |
| --- | --- |
| 未匹配（见结构差异） | 3 |

## 失败明细

| 题目 | 问法 | 环节 | 错误类型 | 干预推断 | 说明 |
| --- | --- | --- | --- | --- | --- |
| moving_avg_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 求和字段不同：模型 daily_amt、order_amount，标准 order_amount |
| cohort_01 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | - | 标准答案对 user_id 去重计数，模型没有去重; 多了分组：DATE_FORMAT(pay_time, '%Y-%m')、month_no; 少了分组：FLOOR(pay_date_id / 100) |
| interval_01 | question | 过滤误删 | 未匹配（见结构差异） | - | 求和字段不同：模型 无，标准 gap |
