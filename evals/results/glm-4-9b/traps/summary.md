# 评测报告 20261206-113159

- 答题方式：`agent`；评测集：`evals/datasets/traps.yaml`；题目数：100
- 配置：few-shot 示例 开；SQL 语义检查 开
- **准确率：23.0%**（23/100）
- 必过题失败：activity_01, distinct_01, fanout_01, funnel_01, order_vs_pay_01, refund_01, region_role_01, relative_time_01, snowflake_01
- 平均 LLM 调用 7.07 次、15406.2 tokens、耗时 18.86 秒；最终 SQL 仍有语义检查提示的题 10 道

## 分类别

| 类别 | 题数 | 通过 | 准确率 |
| --- | --- | --- | --- |
| activity | 10 | 1 | 10% |
| date_role | 10 | 5 | 50% |
| distinct | 10 | 5 | 50% |
| fanout | 10 | 1 | 10% |
| funnel | 10 | 0 | 0% |
| order_vs_pay | 10 | 4 | 40% |
| refund | 10 | 3 | 30% |
| region_role | 10 | 4 | 40% |
| relative_time | 10 | 0 | 0% |
| snowflake | 10 | 0 | 0% |

## 失败环节分布

| 环节 | 题数 |
| --- | --- |
| 结果不符 | 38 |
| 过滤误删 | 33 |
| SQL不可执行 | 6 |

## 按错误类型统计

| 错误类型 | 次数 |
| --- | --- |
| 未匹配（见结构差异） | 67 |
| SQL不可执行 | 6 |
| 漏了已支付过滤 | 2 |
| 下单口径（不限已支付、按下单日期） | 1 |
| 退款不限状态 | 1 |

## 干预实验推断的出错环节

原上下文不用缓存重新生成就答对记为“不稳定”；否则理想上下文答错记为“生成”，理想上下文答对时，跳过过滤也答对记为“过滤”，否则记为“召回”。

| 环节 | 次数 |
| --- | --- |
| 生成 | 68 |
| 召回 | 5 |
| 过滤 | 4 |

## 失败明细

| 题目 | 问法 | 环节 | 错误类型 | 干预推断 | 说明 |
| --- | --- | --- | --- | --- | --- |
| order_vs_pay_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL） |
| order_vs_pay_02 | question | 过滤误删 | 未匹配（见结构差异） | 过滤 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'dim_date.date' in 'field list'") |
| order_vs_pay_02 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 下单（order_date_id），标准 date_id、year、支付（pay_date_id）; 少了表：dim_date; 多了分组：order_month; 少了分组：month; 多了取值条件：已支付 |
| order_vs_pay_03 | paraphrase_1 | SQL不可执行 | SQL不可执行 | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order.activity_id' in 'on clause'") |
| order_vs_pay_04 | question | 结果不符 | 未匹配（见结构差异） | 召回 | 时间筛选的日期角色不同：模型 date_id、year、支付（pay_date_id），标准 支付（pay_date_id）; 多了表：dim_date; 多了分组：shop_id、shop_name; 少了分组：shop_type |
| order_vs_pay_04 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | 生成 | 多了取值条件：专卖店、专营店、旗舰店、自营 |
| fanout_01 | question | 过滤误删 | 未匹配（见结构差异） | 召回 | 缺少已支付过滤（pay_time IS NOT NULL）; 求和字段不同：模型 item_amount，标准 pay_amount |
| fanout_01 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'f.category_id' in 'on clause'") |
| fanout_02 | question | 结果不符 | 未匹配（见结构差异） | 生成 | 时间筛选的日期角色不同：模型 下单（order_time），标准 支付（pay_date_id）; 多了表：dim_activity; 求和字段不同：模型 item_amount，标准 order_amount |
| fanout_02 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 时间筛选的日期角色不同：模型 下单（order_time），标准 支付（pay_date_id）; 求和字段不同：模型 item_amount，标准 order_amount |
| fanout_03 | question | 过滤误删 | 未匹配（见结构差异） | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order.sku_id' in 'on clause'") |
| fanout_03 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 下单（order_time），标准 支付（pay_date_id）; 求和字段不同：模型 quantity，标准 order_amount; 少了取值条件：美妆个护; 多了取值条件：冰箱、已完成、平板电脑、手机、手机壳膜、智能手 |
| fanout_04 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL） |
| fanout_05 | question | 结果不符 | 未匹配（见结构差异） | 召回 | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 下单（order_date_id），标准 支付（pay_date_id）; 多了表：fact_order_item; 多了取值条件：2025、已支付 |
| fanout_05 | paraphrase_1 | 结果不符 | 下单口径（不限已支付、按下单日期） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 下单（order_date_id），标准 支付（pay_date_id） |
| refund_01 | question | 过滤误删 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 多了表：fact_order_item; 求和字段不同：模型 pay_amount、refund_amount，标准 order_amount、refund_amount |
| refund_02 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 |  |
| refund_03 | question | 过滤误删 | 未匹配（见结构差异） | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'o.category_id' in 'on clause'") |
| refund_03 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order.category_id' in 'on clause'") |
| refund_04 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 |  |
| refund_05 | question | 过滤误删 | 未匹配（见结构差异） | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1111, 'Invalid use of group function') |
| refund_05 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 下单（order_date_id），标准 支付（pay_date_id）; 少了分组：order_id |
| date_role_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 召回 | 多了已支付过滤（pay_time IS NOT NULL） |
| date_role_02 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 使用了当前时间函数：CURRENT_DATE |
| date_role_03 | paraphrase_1 | 结果不符 | 退款不限状态 | 生成 | 少了取值条件：退款成功 |
| date_role_04 | question | 结果不符 | 未匹配（见结构差异） | 过滤 | 时间筛选的日期角色不同：模型 date_id、注册（register_date），标准 注册（register_date）; 多了表：dim_date; 多了分组：quarter; 少了分组：QUARTER(register_date); 使用了当前时间函数：CURRENT_DATE |
| date_role_04 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 时间筛选的日期角色不同：模型 date_id、注册（register_date），标准 注册（register_date）; 多了表：dim_date; 多了分组：quarter; 少了分组：QUARTER(register_date); 使用了当前时间函数：CURRENT_DATE |
| region_role_01 | question | 结果不符 | 未匹配（见结构差异） | 生成 | 时间筛选的日期角色不同：模型 date_id、full_date、下单（order_time），标准 支付（pay_date_id）; 多了表：dim_date |
| region_role_02 | question | 结果不符 | 未匹配（见结构差异） | 生成 | 时间筛选的日期角色不同：模型 无，标准 支付（pay_date_id） |
| region_role_02 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 下单（order_date_id），标准 支付（pay_date_id）; 求和字段不同：模型 total_amount，标准 order_amount |
| region_role_03 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 下单（order_time），标准 支付（pay_date_id） |
| region_role_04 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 |  |
| region_role_05 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 下单（order_time），标准 支付（pay_date_id）; 多了表：dim_region |
| snowflake_01 | question | 过滤误删 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 无，标准 支付（pay_date_id）; 少了表：fact_order |
| snowflake_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 下单（order_date_id），标准 支付（pay_date_id） |
| snowflake_02 | question | 过滤误删 | 未匹配（见结构差异） | 过滤 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'dim_sku.full_date' in 'where clause'") |
| snowflake_02 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | 生成 | 少了取值条件：手机数码; 多了取值条件：手机、数码 |
| snowflake_03 | question | 过滤误删 | 未匹配（见结构差异） | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order_item.pay_time' in 'where clause'") |
| snowflake_03 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order_item.pay_date_id' in 'where clause'") |
| snowflake_04 | question | 过滤误删 | 未匹配（见结构差异） | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'f.pay_time' in 'where clause'") |
| snowflake_04 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'd.category_l1' in 'field list'") |
| snowflake_05 | question | 过滤误删 | 未匹配（见结构差异） | 召回 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order_item.pay_date_id' in 'on clause'") |
| snowflake_05 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 求和字段不同：模型 item_amount，标准 pay_amount |
| distinct_01 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 过滤 |  |
| distinct_03 | question | 过滤误删 | 未匹配（见结构差异） | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order.sku_id' in 'on clause'") |
| distinct_03 | paraphrase_1 | SQL不可执行 | SQL不可执行 | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order.sku_id' in 'on clause'") |
| distinct_04 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 多了表：dim_date; 少了取值条件：浏览 |
| distinct_05 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 时间筛选的日期角色不同：模型 下单（order_time），标准 退款申请（apply_date_id）; 多了表：fact_order |
| activity_01 | question | 结果不符 | 漏了已支付过滤 | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 少了表：fact_order; 多了表：dim_sku |
| activity_01 | paraphrase_1 | 结果不符 | 漏了已支付过滤 | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 少了表：fact_order; 多了表：dim_sku |
| activity_02 | paraphrase_1 | SQL不可执行 | SQL不可执行 | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order.activity_id' in 'on clause'") |
| activity_03 | question | 过滤误删 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 求和字段不同：模型 item_amount，标准 pay_amount |
| activity_03 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 无，标准 支付（pay_date_id）; 少了表：fact_order; 多了取值条件：优惠券、大促、满减、直降、秒杀 |
| activity_04 | question | SQL不可执行 | SQL不可执行 | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order.activity_id' in 'on clause'") |
| activity_04 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 无，标准 支付（pay_date_id）; 少了表：dim_activity、fact_order_item; 标准答案对 order_id 去重计数，模型没有去重; 少了取值条件：日常满199减20 |
| activity_05 | question | 结果不符 | 未匹配（见结构差异） | 生成 | 时间筛选的日期角色不同：模型 date_id、支付（pay_date_id、pay_time），标准 支付（pay_date_id）; 多了表：dim_date; 求和字段不同：模型 item_amount，标准 pay_amount |
| activity_05 | paraphrase_1 | SQL不可执行 | SQL不可执行 | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order_item.pay_date_id' in 'on clause'") |
| relative_time_01 | question | 结果不符 | 未匹配（见结构差异） | 生成 | 多了表：fact_order_item; 求和字段不同：模型 pay_amount，标准 order_amount |
| relative_time_01 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 多了表：fact_order_item; 求和字段不同：模型 item_amount，标准 order_amount |
| relative_time_02 | question | 结果不符 | 未匹配（见结构差异） | 生成 | 时间筛选的日期角色不同：模型 下单（order_date_id），标准 支付（pay_date_id） |
| relative_time_02 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 时间筛选的日期角色不同：模型 下单（order_date_id），标准 支付（pay_date_id）; 使用了当前时间函数：CURRENT_DATE |
| relative_time_03 | question | 结果不符 | 未匹配（见结构差异） | 生成 | 时间筛选的日期角色不同：模型 支付（pay_date_id），标准 无 |
| relative_time_03 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 date_id、year、支付（pay_date_id），标准 无; 多了表：dim_date; 求和字段不同：模型 order_amount，标准 无; 多了分组：year; 窗口函数不同：模型 LAG，标准 无 |
| relative_time_04 | question | 过滤误删 | 未匹配（见结构差异） | 生成 | 多了表：fact_order_item; 求和字段不同：模型 item_amount，标准 order_amount; 多了分组：DATE(pay_date_id); 少了分组：pay_date_id |
| relative_time_04 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'fact_order_item.order_date_id' in 'on clause'") |
| relative_time_05 | question | 结果不符 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 date_id、month、支付（pay_date_id），标准 date_id、quarter、year、支付（pay_date_id）; 求和字段不同：模型 order_amount，标准 无; 多了分组：pay_date_ |
| relative_time_05 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 时间筛选的日期角色不同：模型 date_id、quarter、支付（pay_date_id），标准 date_id、quarter、year、支付（pay_date_id）; 多了表：dual |
| funnel_01 | question | 过滤误删 | 未匹配（见结构差异） | 生成 | 时间筛选的日期角色不同：模型 date_id，标准 date_id、支付（pay_date_id） |
| funnel_01 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | 生成 | 时间筛选的日期角色不同：模型 下单（order_date_id），标准 date_id、支付（pay_date_id） |
| funnel_02 | question | 过滤误删 | 未匹配（见结构差异） | 生成 | 缺少已支付过滤（pay_time IS NOT NULL）; 时间筛选的日期角色不同：模型 date_id、month、year、下单（order_date_id），标准 date_id、支付（pay_date_id）; 少了表：fact_user_behavior; 多了表：dim_date、fact_order_i |
| funnel_02 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 时间筛选的日期角色不同：模型 支付（pay_time），标准 date_id、支付（pay_date_id） |
| funnel_03 | question | 过滤误删 | 未匹配（见结构差异） | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1054, "Unknown column 'dc.category_name' in 'where clause'") |
| funnel_03 | paraphrase_1 | 过滤误删 | 未匹配（见结构差异） | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1066, "Not unique table/alias: 'fo'") |
| funnel_04 | question | SQL不可执行 | SQL不可执行 | 生成 | SQLValidationError: SQL 经过 2 次修正仍未通过校验：(1111, 'Invalid use of group function') |
| funnel_04 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 时间筛选的日期角色不同：模型 下单（order_date_id），标准 支付（pay_date_id） |
| funnel_05 | question | 结果不符 | 未匹配（见结构差异） | 生成 | 时间筛选的日期角色不同：模型 date_id、month、下单（order_date_id），标准 date_id、支付（pay_date_id）; 多了表：dim_date; 多了分组：day、month; 少了分组：platform |
| funnel_05 | paraphrase_1 | 结果不符 | 未匹配（见结构差异） | 生成 | 时间筛选的日期角色不同：模型 date_id、下单（order_date_id），标准 date_id、支付（pay_date_id）; 多了取值条件：APP、H5、PC、小程序; 使用了当前时间函数：CURRENT_DATE |
