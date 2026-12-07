# 评测报告 20261206-123737

- 答题方式：`agent`；评测集：`evals/datasets/traps.yaml`；题目数：100
- 配置：few-shot 示例 开；SQL 语义检查 开
- **准确率：95.0%**（95/100）
- 必过题失败：activity_01
- 平均 LLM 调用 6.0 次、19585.5 tokens、耗时 35.99 秒；最终 SQL 仍有语义检查提示的题 0 道

## 与基线比较

- 结论：**退化**
- 共同的 100 次作答上准确率下降 3.0%（98.0% → 95.0%）
- 比较范围：全部 100 次作答；准确率 98.0% → 95.0%
- 由对变错：distinct_05#paraphrase_1, fanout_05#paraphrase_1, snowflake_04#paraphrase_1
- 由错变对：无
- 基线里就失败的必过题（仍未修复，不算退化）：activity_01

## 分类别

| 类别 | 题数 | 通过 | 准确率 |
| --- | --- | --- | --- |
| activity | 10 | 9 | 90% |
| date_role | 10 | 10 | 100% |
| distinct | 10 | 9 | 90% |
| fanout | 10 | 9 | 90% |
| funnel | 10 | 9 | 90% |
| order_vs_pay | 10 | 10 | 100% |
| refund | 10 | 10 | 100% |
| region_role | 10 | 10 | 100% |
| relative_time | 10 | 10 | 100% |
| snowflake | 10 | 9 | 90% |

## 失败环节分布

| 环节 | 题数 |
| --- | --- |
| 结果不符 | 5 |

## 舍入复核

只靠“接受四舍五入”才判对的作答，去掉 SQL 输出列上的舍入函数重新执行再判（evals/rounding.py）。

| 结论 | 次数 |
| --- | --- |
| 只靠舍入规则判对：去掉舍入后仍与标准答案相等 | 9 |

## 按错误类型统计

| 错误类型 | 次数 |
| --- | --- |
| 未匹配（见结构差异） | 3 |
| 下单口径（不限已支付、按下单日期） | 1 |
| 日期角色：按下单日期筛选 | 1 |

## 失败明细

| 题目 | 问法 | 环节 | 错误类型 | 干预推断 | 说明 |
| --- | --- | --- | --- | --- | --- |
| fanout_05 | paraphrase_1 | 结果不符 | 下单口径（不限已支付、按下单日期） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 下单（order_date_id），标准 支付（pay_date_id） |
| snowflake_04 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 求和字段不同：模型 item_amount、quantity，标准 pay_amount、quantity |
| distinct_05 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 退款完成（finish_time），标准 退款申请（apply_date_id） |
| activity_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 多了表：dim_sku; 多了分组：sku_id、sku_name |
| funnel_04 | question | 结果不符 | 日期角色：按下单日期筛选 | - | 时间筛选的日期角色不同：模型 下单（order_time），标准 支付（pay_date_id） |

> 门禁复核：门禁（与 quickfix 基线比）判为退化，98% → 95%，由对变错 distinct_05、fanout_05、snowflake_04 的换问法。逐条核对：distinct_05 在提示词相同的两次采样里一对一错（quickfix 对、quickfix_rt_before 错，按退款完成时间筛选），与改动无关；fanout_05 改动前的“答对”是尺子误判（同样漏了已支付过滤、按下单日期筛选，ROUND 到两位小数后 2.16 恰好等于标准值 2.1588 的舍入）；真正由对变错的只有 snowflake_04（item_amount 代替 pay_amount，时间筛选正确）。与严格配对的 quickfix_rt_before（97%）比：有相对时间提示的 55 次作答 53 → 51（扣掉误判为 52 → 51），没有提示的 45 次 44 → 44 且 SQL 逐字相同。结论：对 glm-5.3-flash 看不出效果，基线暂不更新
> 基线更新：舍入复核重判后，fanout_05 换问法在 quickfix 和 quickfix_rt_before 里也判错（原来的“对”是舍入规则的误判），2026-12-06 基线更新为本结果（evals/baselines/glm-5.3-flash.json）
