# 评测报告 20261206-120140

- 答题方式：`agent`；评测集：`evals/datasets/traps.yaml`；题目数：100
- 配置：few-shot 示例 开；SQL 语义检查 开
- **准确率：60.0%**（60/100）
- 必过题失败：fanout_01, funnel_01, snowflake_01
- 平均 LLM 调用 6.39 次、13707.3 tokens、耗时 19.4 秒；最终 SQL 仍有语义检查提示的题 4 道

## 分类别

| 类别 | 题数 | 通过 | 准确率 |
| --- | --- | --- | --- |
| activity | 10 | 4 | 40% |
| date_role | 10 | 9 | 90% |
| distinct | 10 | 9 | 90% |
| fanout | 10 | 5 | 50% |
| funnel | 10 | 0 | 0% |
| order_vs_pay | 10 | 9 | 90% |
| refund | 10 | 6 | 60% |
| region_role | 10 | 9 | 90% |
| relative_time | 10 | 7 | 70% |
| snowflake | 10 | 2 | 20% |

## 失败环节分布

| 环节 | 题数 |
| --- | --- |
| 结果不符 | 22 |
| 过滤误删 | 16 |
| SQL不可执行 | 2 |

## 按错误类型统计

| 错误类型 | 次数 |
| --- | --- |
| 未匹配（见结构差异） | 35 |
| SQL不可执行 | 2 |
| 本题陷阱（fanout） | 1 |
| 下单口径（不限已支付、按下单日期） | 1 |
| 本题陷阱（snowflake） | 1 |

## 失败明细

| 题目 | 问法 | 环节 | 错误类型 | 干预推断 | 说明 |
| --- | --- | --- | --- | --- | --- |
| order_vs_pay_02 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 支付（pay_date_id），标准 date_id、year、支付（pay_date_id）; 少了表：dim_date; 多了分组：pay_date_id; 少了分组：month |
| fanout_01 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order.category_id' in 'on clause'") |
| fanout_02 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 求和字段不同：模型 pay_amount，标准 order_amount |
| fanout_03 | question | 过滤误删 | 未匹配（见结构差异） | - | 少了表：fact_order_item |
| fanout_03 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 下单（order_date_id），标准 支付（pay_date_id）; 求和字段不同：模型 item_amount，标准 order_amount |
| fanout_05 | question | 结果不符 | 本题陷阱（fanout） | - | 时间筛选的日期角色不同：模型 下单（order_date_id），标准 支付（pay_date_id）; 多了表：fact_order_item; 求和字段不同：模型 quantity，标准 item_quantity |
| refund_03 | question | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fop.category_id' in 'on clause'") |
| refund_03 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 求和字段不同：模型 pay_amount，标准 pay_amount、refund_amount; 少了分组：order_item_id; 少了取值条件：退款成功 |
| refund_05 | question | 结果不符 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 求和字段不同：模型 order_amount，标准 order_amount、refund_amount; 少了分组：order_id; 少了取值条件：退款成功 |
| refund_05 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 下单（order_date_id），标准 支付（pay_date_id）; 求和字段不同：模型 order_amount，标准 order_amount、refund_amount; 少了分组：order_id; 少了取值条件： |
| date_role_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 多了已支付过滤（pay_time IS NOT NULL） |
| region_role_05 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 下单（order_time），标准 支付（pay_date_id）; 少了表：dim_user; 多了表：dim_region |
| snowflake_01 | question | 结果不符 | 未匹配（见结构差异） | - |  |
| snowflake_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - |  |
| snowflake_02 | question | 结果不符 | 未匹配（见结构差异） | - |  |
| snowflake_03 | question | 结果不符 | 下单口径（不限已支付、按下单日期） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 下单（order_date_id），标准 支付（pay_date_id） |
| snowflake_04 | question | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order_item.order_time' in 'where clause'") |
| snowflake_04 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order_item.order_date_id' in 'where clause'") |
| snowflake_05 | question | 过滤误删 | 本题陷阱（snowflake） | - | 少了表：dim_category; 少了取值条件：耳机 |
| snowflake_05 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order_item.pay_date_id' in 'where clause'") |
| distinct_03 | question | 过滤误删 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 下单（order_date_id），标准 支付（pay_date_id）; 少了表：dim_category、dim_sku、fact_order_item; 多了表：dim_shop |
| activity_02 | question | 结果不符 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 date_id、支付（pay_date_id），标准 支付（pay_date_id）; 多了表：dim_date、fact_order_item; 求和字段不同：模型 pay_amount，标准 order_amount |
| activity_02 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 date_id、支付（pay_date_id），标准 支付（pay_date_id）; 多了表：dim_date |
| activity_03 | question | 过滤误删 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 无，标准 支付（pay_date_id）; 少了表：fact_order |
| activity_03 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 无，标准 支付（pay_date_id）; 多了取值条件：优惠券、大促、满减、直降、秒杀 |
| activity_04 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 下单（order_date_id），标准 支付（pay_date_id）; 少了表：dim_activity、fact_order_item; 标准答案对 order_id 去重计数，模型没有去重; 少了取值条件：日常满199减20 |
| activity_05 | question | 结果不符 | 未匹配（见结构差异） | - | 多了表：dim_activity |
| relative_time_03 | question | 结果不符 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 date_id、year、支付（pay_date_id），标准 无; 多了表：dim_date; 多了分组：year |
| relative_time_03 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 date_id、year、支付（pay_date_id），标准 无; 多了表：dim_date; 多了分组：year |
| relative_time_05 | question | 结果不符 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 支付（pay_date_id），标准 date_id、quarter、year、支付（pay_date_id）; 少了表：dim_date |
| funnel_01 | question | 结果不符 | 未匹配（见结构差异） | - | 标准答案对 user_id 去重计数，模型没有去重; 少了取值条件：浏览 |
| funnel_01 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 支付（pay_date_id），标准 date_id、支付（pay_date_id） |
| funnel_02 | question | 结果不符 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 date_id，标准 date_id、支付（pay_date_id）; 多了表：dim_date |
| funnel_02 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - |  |
| funnel_03 | question | 过滤误删 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 少了表：dim_category; 标准答案对 user_id 去重计数，模型没有去重; 少了取值条件：浏览、美妆个护; 多了取值条件：C01% |
| funnel_03 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'ds.main_category_l1' in 'field list'") |
| funnel_04 | question | SQL不可执行 | SQL不可执行 | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1111, 'Invalid use of group function') |
| funnel_04 | paraphrase_1 | SQL不可执行 | SQL不可执行 | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1111, 'Invalid use of group function') |
| funnel_05 | question | 结果不符 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 date_id，标准 date_id、支付（pay_date_id）; 标准答案对 user_id 去重计数，模型没有去重; 少了取值条件：浏览 |
| funnel_05 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 date_id、下单（order_date_id），标准 date_id、支付（pay_date_id）; 标准答案对 user_id 去重计数，模型没有去重; 多了取值条件：APP、H5、PC、小程序 |
