# 需求文档：PE 历史分位筛选

## 简介

在现有选股管道中增加第 5 步——PE（市盈率）历史分位筛选。该步骤将每只候选股票当前的滚动市盈率（peTTM）与其过去 3 年的历史 PE 分布进行比较，当前 PE 低于历史中位数（50 分位）的股票视为相对低估并通过筛选。此步骤在 ROE 筛选之后、最终结果输出之前执行。

## 术语表

- **Pipeline（管道）**：`stock_picking` 类中的顺序筛选流程（简单收益率 → Beta/Sharpe → 换手率 → ROE → PE 分位）
- **PE_Filter**：负责计算 PE 历史分位并执行过滤的模块
- **peTTM**：滚动十二个月市盈率，由 BaoStock 的 `query_history_k_data_plus` 接口提供
- **历史分位（Historical_Percentile）**：当前 PE 值在回溯期所有历史 PE 值中的排名位置，取值范围 0.0 ~ 1.0
- **回溯期（PE_LOOKBACK_YEARS）**：模块级常量，默认 3 年，表示获取多少年的历史 PE 数据
- **分位阈值（PE_PERCENTILE_THRESHOLD）**：模块级常量，默认 0.5（即 50 分位 / 中位数），低于此值视为低估
- **Worker 函数**：顶层函数，遵循 `_worker_*` 命名规范，用于在 `ProcessPoolExecutor` 子进程中执行

## 需求

### 需求 1：获取历史 PE 数据

**用户故事：** 作为选股用户，我希望系统能获取每只候选股票过去 3 年的日频 peTTM 数据，以便构建 PE 历史分布。

#### 验收标准

1. 给定一只股票代码后，PE_Filter 应调用 BaoStock `query_history_k_data_plus` 接口，请求字段包含 `peTTM`，频率为日频，时间范围为当前日期往前 `PE_LOOKBACK_YEARS`（默认 3）年
2. 当 BaoStock 返回错误（error_code 非 '0'）时，PE_Filter 应记录错误日志并返回该股票的空结果
3. 当发生网络错误（OSError）时，PE_Filter 应尝试重新登录 BaoStock 并记录重连日志
4. 当返回数据中包含空字符串或非数值的 peTTM 记录时，PE_Filter 应将这些记录排除在分布计算之外

### 需求 2：计算 PE 历史分位

**用户故事：** 作为选股用户，我希望系统计算当前 PE 在 3 年历史分布中的排名位置，以便识别相对低估的股票。

#### 验收标准

1. 当某只股票有足够的有效历史 peTTM 数据时（"有效"指正数且非空的数值），PE_Filter 应计算最近一天的 peTTM 在全部历史值中的百分位排名
2. 百分位计算方式为：历史中小于等于当前值的数据条数 / 历史总条数，结果范围 0.0 ~ 1.0
3. 若有效历史数据少于 30 条，PE_Filter 应视为数据不足，排除该股票
4. 若最近一天的 peTTM 为负数或零（表示亏损公司），PE_Filter 应排除该股票

### 需求 3：按分位阈值过滤

**用户故事：** 作为选股用户，我希望只保留当前 PE 低于历史中位数的股票，从而筛选出相对低估的标的。

#### 验收标准

1. 若某只股票的历史分位值 < `PE_PERCENTILE_THRESHOLD`（默认 0.5），则通过筛选，加入输出列表
2. 若历史分位值 ≥ `PE_PERCENTILE_THRESHOLD`，则不通过
3. 若某只股票无法计算分位值（数据不足、PE 为负等），PE_Filter 应排除该股票并记录日志说明原因
4. 若输入列表为空，PE_Filter 应直接返回空列表，不抛出异常
5. PE_Filter 应记录通过数量、排除数量、总耗时
6. PE_Filter 应输出详情日志，展示每只通过股票的具体分位值（如 `{'皖维高新': 0.32, '北方稀土': 0.45}`）

### 需求 4：并行执行

**用户故事：** 作为选股用户，我希望 PE 分位计算能并行执行，以便在合理时间内完成筛选。

#### 验收标准

1. PE_Filter 应使用模块顶层的 worker 函数 `_worker_pe_percentile`，接受单个可序列化参数，返回 `(code, percentile_value)` 元组，兼容 `ProcessPoolExecutor`
2. PE_Filter 应复用现有的 `_pool_initializer` 进行子进程 BaoStock 登录
3. PE_Filter 应使用与其他步骤相同的 `MAX_WORKERS`（4）常量
4. 当 worker future 超时（60 秒）或抛出异常时，PE_Filter 应记录错误（含股票代码）并排除该股票
5. PE_Filter 应使用 `_safe_fetch` 迭代 BaoStock 查询结果，复用现有的重连策略
6. PE_Filter 应在 `finally` 块中调用 `executor.shutdown(wait=False)`，确保进程池被释放

### 需求 5：管道集成

**用户故事：** 作为选股用户，我希望 PE 分位筛选作为第 5 步接入管道（在 ROE 之后），使整个选股流程包含估值维度的过滤。

#### 验收标准

1. 管道应在 `get_3_year_ROE` 完成后、最终结果输出前执行 PE 分位筛选
2. 管道应将 ROE 步骤返回的股票代码列表作为 PE 筛选的输入，保持与其他步骤相同的 list[str] 格式
3. 管道应将 PE 筛选的输出作为最终结果，以相同的名称→代码映射格式展示
4. PE 筛选执行时应显示 tqdm 进度条，total 为输入股票数量，并标注步骤名称
5. 若 PE 筛选收到空列表（ROE 步骤无股票通过），管道应跳过处理并输出空结果，不抛出异常
