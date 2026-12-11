# 评测报告 20261205-162834

- 答题方式：`agent`；评测集：`evals/datasets/traps.yaml`；题目数：100
- 配置：few-shot 示例 开；SQL 语义检查 开
- **准确率：91.0%**（91/100）
- 必过题失败：activity_01
- 平均 LLM 调用 6.05 次、19636.9 tokens、耗时 16.75 秒；最终 SQL 仍有语义检查提示的题 1 道

## 与基线比较

- 结论：**需人工确认**
- 比较范围：全部 100 次作答；准确率 91.0% → 92.0%
- 由对变错：funnel_04#question
- 由错变对：relative_time_02#paraphrase_1, relative_time_04#paraphrase_1
- 基线里就失败的必过题（仍未修复，不算退化）：activity_01
- 准确率没有超过阈值，但有作答由对变错：确认是改动的副作用还是噪声后，再决定是否用 --save-baseline 更新基线

## 分类别

| 类别 | 题数 | 通过 | 准确率 |
| --- | --- | --- | --- |
| activity | 10 | 8 | 80% |
| date_role | 10 | 10 | 100% |
| distinct | 10 | 10 | 100% |
| fanout | 10 | 7 | 70% |
| funnel | 10 | 8 | 80% |
| order_vs_pay | 10 | 10 | 100% |
| refund | 10 | 10 | 100% |
| region_role | 10 | 10 | 100% |
| relative_time | 10 | 9 | 90% |
| snowflake | 10 | 9 | 90% |

## 失败环节分布

| 环节 | 题数 |
| --- | --- |
| 结果不符 | 6 |
| 过滤误删 | 2 |
| 流程异常 | 1 |

## 舍入复核

只靠“接受四舍五入”才判对的作答，去掉 SQL 输出列上的舍入函数重新执行再判（evals/rounding.py）。

| 结论 | 次数 |
| --- | --- |
| 只靠舍入规则判对：去掉舍入后仍与标准答案相等 | 8 |
| 只靠舍入规则判对：去掉舍入后与标准答案不等，判错 | 1 |

## 按错误类型统计

| 错误类型 | 次数 |
| --- | --- |
| 下单口径（不限已支付、按下单日期） | 4 |
| 未匹配（见结构差异） | 2 |
| 漏了已支付过滤 | 1 |
| 流程异常 | 1 |
| 日期角色：按下单日期筛选 | 1 |

## 失败明细

| 题目 | 问法 | 环节 | 错误类型 | 干预推断 | 说明 |
| --- | --- | --- | --- | --- | --- |
| fanout_04 | question | 结果不符 | 下单口径（不限已支付、按下单日期） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 下单（order_date_id），标准 支付（pay_date_id） |
| fanout_04 | paraphrase_1 | 结果不符 | 下单口径（不限已支付、按下单日期） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 下单（order_time），标准 支付（pay_date_id） |
| fanout_05 | paraphrase_1 | 结果不符 | 下单口径（不限已支付、按下单日期） | - | 只靠舍入规则判对：去掉舍入后与标准答案不等，判错；缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 下单（order_time），标准 支付（pay_date_id） |
| snowflake_03 | paraphrase_1 | 结果不符 | 下单口径（不限已支付、按下单日期） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 下单（order_date_id），标准 支付（pay_date_id） |
| activity_01 | question | 过滤误删 | 漏了已支付过滤 | - | 缺少已支付过滤（pay_time IS NOT NULL）; 少了表：fact_order |
| activity_01 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 少了表：fact_order; 多了表：dim_sku; 多了分组：sku_id、sku_name |
| relative_time_05 | paraphrase_1 | 流程异常 | 流程异常 | - | OutputParserException: Invalid json output: [   “销售额”，   “销售额同比增长率”，   “同比增长率”，   “同比增速”，   “同比增幅”，   “销售收入”，   “销售金额”，   “营业额”，   “销售额同比增速”，   “YoY增长率” ] For t |
| funnel_03 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - |  |
| funnel_04 | question | 结果不符 | 日期角色：按下单日期筛选 | - | 时间筛选的日期角色不同：模型 下单（order_time），标准 支付（pay_date_id） |
