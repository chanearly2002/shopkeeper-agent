# 评测报告 20261206-123235

- 答题方式：`agent`；评测集：`evals/datasets/traps.yaml`；题目数：100
- 配置：few-shot 示例 开；SQL 语义检查 开
- **准确率：36.0%**（36/100）
- 必过题失败：activity_01, fanout_01, funnel_01, refund_01, region_role_01, relative_time_01, snowflake_01
- 平均 LLM 调用 6.8 次、14945.8 tokens、耗时 26.16 秒；最终 SQL 仍有语义检查提示的题 6 道

## 分类别

| 类别 | 题数 | 通过 | 准确率 |
| --- | --- | --- | --- |
| activity | 10 | 1 | 10% |
| date_role | 10 | 6 | 60% |
| distinct | 10 | 8 | 80% |
| fanout | 10 | 2 | 20% |
| funnel | 10 | 0 | 0% |
| order_vs_pay | 10 | 6 | 60% |
| refund | 10 | 4 | 40% |
| region_role | 10 | 6 | 60% |
| relative_time | 10 | 2 | 20% |
| snowflake | 10 | 1 | 10% |

## 失败环节分布

| 环节 | 题数 |
| --- | --- |
| 过滤误删 | 29 |
| 结果不符 | 28 |
| SQL不可执行 | 7 |

## 按错误类型统计

| 错误类型 | 次数 |
| --- | --- |
| 未匹配（见结构差异） | 53 |
| SQL不可执行 | 7 |
| 下单口径（不限已支付、按下单日期） | 2 |
| 漏了已支付过滤 | 1 |
| 日期角色：按下单日期筛选 | 1 |

## 失败明细

| 题目 | 问法 | 环节 | 错误类型 | 干预推断 | 说明 |
| --- | --- | --- | --- | --- | --- |
| order_vs_pay_02 | question | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'dim_date.date' in 'field list'") |
| order_vs_pay_02 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1064, "You have an error in your SQL syntax; check the manual that corresponds to your MySQL server version for the righ |
| order_vs_pay_03 | paraphrase_1 | SQL不可执行 | SQL不可执行 | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order.activity_id' in 'on clause'") |
| order_vs_pay_04 | question | 结果不符 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 date_id、year、支付（pay_date_id），标准 支付（pay_date_id）; 多了表：dim_date; 多了分组：shop_id、shop_name; 少了分组：shop_type |
| fanout_01 | question | 过滤误删 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 求和字段不同：模型 item_amount，标准 pay_amount |
| fanout_01 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'f.pay_date' in 'where clause'") |
| fanout_02 | question | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order_item.is_activity' in 'where clause'") |
| fanout_02 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 下单（order_time），标准 支付（pay_date_id）; 求和字段不同：模型 item_amount，标准 order_amount |
| fanout_03 | question | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order.sku_id' in 'on clause'") |
| fanout_03 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'd.category_l3' in 'field list'") |
| fanout_05 | question | 结果不符 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 下单（order_date_id），标准 支付（pay_date_id）; 多了表：fact_order_item; 多了取值条件：2025、已支付 |
| fanout_05 | paraphrase_1 | 结果不符 | 下单口径（不限已支付、按下单日期） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 下单（order_date_id），标准 支付（pay_date_id） |
| refund_01 | question | 过滤误删 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 多了表：fact_order_item; 求和字段不同：模型 pay_amount、refund_amount，标准 order_amount、refund_amount |
| refund_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 下单（order_date_id），标准 支付（pay_date_id） |
| refund_03 | question | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'o.category_id' in 'on clause'") |
| refund_03 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order.sku_id' in 'on clause'") |
| refund_05 | question | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1111, 'Invalid use of group function') |
| refund_05 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 下单（order_date_id），标准 支付（pay_date_id）; 少了分组：order_id |
| date_role_03 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - |  |
| date_role_04 | question | 结果不符 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 date_id、注册（register_date），标准 注册（register_date）; 多了表：dim_date; 多了分组：quarter; 少了分组：QUARTER(register_date); 使用了当前时间函数：CURRENT_DATE |
| date_role_04 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 date_id、注册（register_date），标准 注册（register_date）; 多了表：dim_date; 多了分组：quarter; 少了分组：QUARTER(register_date) |
| date_role_05 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - |  |
| region_role_01 | question | 结果不符 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 date_id、full_date、下单（order_time），标准 支付（pay_date_id）; 多了表：dim_date |
| region_role_02 | question | 结果不符 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 无，标准 支付（pay_date_id） |
| region_role_02 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 下单（order_date_id），标准 支付（pay_date_id）; 求和字段不同：模型 total_amount，标准 order_amount |
| region_role_05 | paraphrase_1 | 结果不符 | 下单口径（不限已支付、按下单日期） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 下单（order_time），标准 支付（pay_date_id）; 多了表：dim_region |
| snowflake_01 | question | SQL不可执行 | SQL不可执行 | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order_item.order_date_id' in 'IN/ALL/ANY subquery'") |
| snowflake_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 下单（order_date_id），标准 支付（pay_date_id） |
| snowflake_02 | question | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'dim_sku.full_date' in 'where clause'") |
| snowflake_03 | question | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order_item.pay_time' in 'where clause'") |
| snowflake_03 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order_item.pay_time' in 'where clause'") |
| snowflake_04 | question | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'f.pay_time' in 'where clause'") |
| snowflake_04 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'd.category_l1' in 'field list'") |
| snowflake_05 | question | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order_item.pay_date_id' in 'on clause'") |
| snowflake_05 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 少了表：dim_category; 求和字段不同：模型 item_amount，标准 pay_amount; 少了取值条件：耳机; 多了取值条件：C0101% |
| distinct_03 | question | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order.sku_id' in 'on clause'") |
| distinct_03 | paraphrase_1 | SQL不可执行 | SQL不可执行 | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order.sku_id' in 'on clause'") |
| activity_01 | question | 结果不符 | 漏了已支付过滤 | - | 缺少已支付过滤（pay_time IS NOT NULL）; 少了表：fact_order; 多了表：dim_sku |
| activity_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 支付（pay_date_id），标准 无; 多了表：dim_sku; 求和字段不同：模型 无，标准 quantity |
| activity_02 | paraphrase_1 | SQL不可执行 | SQL不可执行 | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order.activity_id' in 'on clause'") |
| activity_03 | question | 过滤误删 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 求和字段不同：模型 item_amount，标准 pay_amount |
| activity_03 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order_item.pay_date_id' in 'where clause'") |
| activity_04 | question | SQL不可执行 | SQL不可执行 | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order.activity_id' in 'on clause'") |
| activity_04 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 无，标准 支付（pay_date_id）; 少了表：dim_activity、fact_order_item; 标准答案对 order_id 去重计数，模型没有去重; 少了取值条件：日常满199减20 |
| activity_05 | question | 结果不符 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 date_id、支付（pay_date_id、pay_time），标准 支付（pay_date_id）; 多了表：dim_date; 求和字段不同：模型 item_amount，标准 pay_amount |
| activity_05 | paraphrase_1 | SQL不可执行 | SQL不可执行 | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order_item.pay_date_id' in 'on clause'") |
| relative_time_01 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | - | 多了表：fact_order_item; 求和字段不同：模型 item_amount，标准 order_amount |
| relative_time_02 | question | 结果不符 | 日期角色：按下单日期筛选 | - | 时间筛选的日期角色不同：模型 下单（order_date_id），标准 支付（pay_date_id） |
| relative_time_03 | question | 结果不符 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 支付（pay_date_id），标准 无 |
| relative_time_03 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 date_id、year、支付（pay_date_id），标准 无; 多了表：dim_date |
| relative_time_04 | question | 过滤误删 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 多了表：fact_order_item; 求和字段不同：模型 item_amount，标准 order_amount; 多了分组：pay_date; 少了分组：pay_date_id |
| relative_time_04 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order_item.pay_date_id' in 'on clause'") |
| relative_time_05 | question | 结果不符 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 date_id、month、支付（pay_date_id），标准 date_id、quarter、year、支付（pay_date_id）; 多了表：fact_order_item; 求和字段不同：模型 item_amount、 |
| relative_time_05 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 date_id、quarter、支付（pay_date_id），标准 date_id、quarter、year、支付（pay_date_id） |
| funnel_01 | question | 过滤误删 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 date_id，标准 date_id、支付（pay_date_id） |
| funnel_01 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 下单（order_date_id），标准 date_id、支付（pay_date_id） |
| funnel_02 | question | 过滤误删 | 未匹配（见结构差异） | - | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 date_id、month、year、下单（order_date_id），标准 date_id、支付（pay_date_id）; 少了表：fact_user_behavior; 多了表：dim_date、fact_order_i |
| funnel_02 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 支付（pay_time），标准 date_id、支付（pay_date_id） |
| funnel_03 | question | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'dc.category_name' in 'where clause'") |
| funnel_03 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'o.user_id' in 'field list'") |
| funnel_04 | question | SQL不可执行 | SQL不可执行 | - | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1111, 'Invalid use of group function') |
| funnel_04 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 下单（order_date_id），标准 支付（pay_date_id） |
| funnel_05 | question | 结果不符 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 date_id、month、下单（order_date_id），标准 date_id、支付（pay_date_id）; 多了表：dim_date; 多了分组：day、month; 少了分组：platform |
| funnel_05 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | - | 时间筛选的日期角色不同：模型 date_id、下单（order_date_id），标准 date_id、支付（pay_date_id）; 多了取值条件：APP、H5、PC、小程序 |
