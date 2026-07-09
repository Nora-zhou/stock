# Design Document: PE 历史分位筛选

## Overview

本设计实现选股管道的第 5 步——PE 历史分位筛选模块。该模块在 ROE 筛选（Step 4）之后执行，通过比较每只候选股票当前的 peTTM 与其过去 3 年的历史 PE 分布，筛选出当前 PE 低于历史中位数（50 分位）的相对低估股票。

设计遵循现有项目的架构模式：
- 模块级 worker 函数用于 `ProcessPoolExecutor` 并行执行
- `_safe_fetch` 工具函数处理 BaoStock 网络异常和重连
- tqdm 进度条展示执行状态
- 统一的日志记录策略

## Architecture

### 管道流程

```mermaid
flowchart LR
    A[Step 1: Simple Returns] --> B[Step 2: Beta/Sharpe]
    B --> C[Step 3: 换手率]
    C --> D[Step 4: ROE]
    D --> E[Step 5: PE 分位筛选]
    E --> F[最终结果输出]
```

### PE 分位筛选内部流程

```mermaid
flowchart TD
    Input[输入: code_list] --> Empty{列表为空?}
    Empty -->|是| ReturnEmpty[返回空列表]
    Empty -->|否| Pool[创建 ProcessPoolExecutor]
    Pool --> Submit[提交 _worker_pe_percentile 任务]
    Submit --> Fetch[获取 3 年日频 peTTM 数据]
    Fetch --> Valid{数据有效?}
    Valid -->|error_code 非 0| LogError[记录错误, 返回 None]
    Valid -->|数据正常| Clean[过滤空值/非数值]
    Clean --> Enough{有效数据 >= 30 条?}
    Enough -->|否| Exclude1[排除: 数据不足]
    Enough -->|是| CheckCurrent{最新 PE > 0?}
    CheckCurrent -->|否| Exclude2[排除: PE 为负/零]
    CheckCurrent -->|是| Calc[计算百分位排名]
    Calc --> Threshold{分位值 < 0.5?}
    Threshold -->|是| Pass[通过筛选]
    Threshold -->|否| Exclude3[排除: PE 偏高]
    Pass --> Collect[汇总结果]
    Exclude1 --> Collect
    Exclude2 --> Collect
    Exclude3 --> Collect
    LogError --> Collect
    Collect --> Log[记录通过/排除统计]
    Log --> Output[返回通过的 code_list]
```

### 部署视图

本模块直接嵌入 `Main.py`，不引入新的包依赖。代码组织方式：
1. 模块顶层新增常量 `PE_LOOKBACK_YEARS` 和 `PE_PERCENTILE_THRESHOLD`
2. 模块顶层新增 `_worker_pe_percentile` 函数
3. `stock_picking` 类新增 `pe_percentile_filter` 方法
4. `__main__` 入口在 ROE 之后调用该方法

## Components and Interfaces

### 常量定义

```python
PE_LOOKBACK_YEARS = 3          # PE 历史回溯年数
PE_PERCENTILE_THRESHOLD = 0.5  # 分位阈值，低于此值视为低估
```

### Worker 函数接口

```python
def _worker_pe_percentile(args: tuple) -> tuple[str, float | None]:
    """
    计算单只股票的 PE 历史分位值。
    
    参数:
        args: (code: str, end_date: str) - 股票代码和截止日期
        
    返回:
        (code, percentile_value) - 股票代码和分位值
        percentile_value 为 None 表示无法计算（数据不足、PE 为负等）
    """
```

### 类方法接口

```python
class stock_picking:
    def pe_percentile_filter(self, code_list: list[str]) -> list[str]:
        """
        PE 历史分位筛选。
        
        参数:
            code_list: ROE 步骤通过的股票代码列表
            
        返回:
            通过 PE 分位筛选的股票代码列表
        """
```

### 与现有组件的交互

| 组件 | 交互方式 |
|------|----------|
| `_pool_initializer` | 复用，子进程启动时登录 BaoStock |
| `_safe_fetch` | 复用，安全迭代 ResultSet |
| `MAX_WORKERS` | 复用，进程数为 4 |
| `self.code_name_map` | 读取，用于日志输出股票名称 |
| `self.end_date` | 读取，作为查询截止日期 |
| BaoStock `query_history_k_data_plus` | 调用，获取包含 peTTM 的日频数据 |

## Data Models

### BaoStock 查询参数

| 参数 | 值 |
|------|------|
| code | 股票代码（如 `sz.000012`） |
| fields | `"date,code,peTTM"` |
| start_date | `end_date - PE_LOOKBACK_YEARS 年` |
| end_date | `self.end_date`（当天日期） |
| frequency | `"d"`（日频） |
| adjustflag | `"3"`（不复权） |

### Worker 返回数据格式

```python
# 正常返回
("sz.000012", 0.35)     # 股票代码, 分位值

# 异常返回（数据不足/PE为负/查询失败）
("sz.000012", None)     # 股票代码, None 表示排除
```

### 百分位计算公式

```
percentile = count(historical_pe <= current_pe) / total_count
```

其中：
- `historical_pe`：回溯期内所有有效 peTTM 值（正数、非空、可转数值）
- `current_pe`：最近一个交易日的 peTTM
- `total_count`：有效历史数据总条数（必须 ≥ 30）
- 结果范围：0.0 ~ 1.0

## Correctness Properties

*正确性属性（Correctness Property）是指在系统所有合法执行中都应成立的特征或行为——本质上是对系统应做什么的形式化声明。属性充当人类可读规格说明与机器可验证正确性保证之间的桥梁。*

### Property 1: 数据清洗保持有效值不变

*对于任意*包含有效数值、空字符串和非数值混合的 peTTM 数据列表，过滤后的结果应仅包含正数值，且原始数据中所有正数值 peTTM 均被保留。

**Validates: Requirements 1.4**

### Property 2: 百分位计算正确性

*对于任意*包含至少 30 个正数的有效 peTTM 历史列表和任意正数的当前 peTTM 值，计算得到的百分位值应等于 `count(history <= current) / len(history)`，且结果范围在 [0.0, 1.0] 之间。

**Validates: Requirements 2.1, 2.2**

### Property 3: 阈值筛选完备性

*对于任意*股票代码及其对应的分位值，该股票通过筛选当且仅当其分位值严格小于 `PE_PERCENTILE_THRESHOLD`；分位值大于等于阈值的股票一定被排除。

**Validates: Requirements 3.1, 3.2**

### Property 4: 空输入幂等性

*对于任意*空的输入列表，PE_Filter 应返回空列表且不抛出异常，函数行为等价于恒等映射 `[] → []`。

**Validates: Requirements 3.4, 5.5**

## Error Handling

### 错误分类与处理策略

| 错误场景 | 处理策略 | 影响范围 |
|----------|----------|----------|
| BaoStock 返回 error_code 非 '0' | 记录 warning 日志，该股票返回 None | 单只股票 |
| OSError（网络断开/WinError 10054）| 通过 `_safe_fetch` 重连 BaoStock，记录日志 | 单只股票（重连后可恢复） |
| peTTM 数据含空值/非数值 | 静默过滤，仅保留有效正数值 | 单只股票的数据集 |
| 有效数据 < 30 条 | 排除该股票，记录 info 日志（数据不足） | 单只股票 |
| 最新 PE ≤ 0 | 排除该股票，记录 info 日志（亏损/零盈利） | 单只股票 |
| Worker future 超时（60s） | 记录 error 日志（含股票代码），排除该股票 | 单只股票 |
| Worker 抛出未预期异常 | 记录 error 日志（含 traceback），排除该股票 | 单只股票 |
| 输入列表为空 | 直接返回空列表，不创建进程池 | 整步跳过 |

### 设计决策

1. **单只股票失败不影响全局**：任何单只股票的数据获取或计算失败只排除该股票，不中断整个筛选步骤。
2. **重连复用现有策略**：通过 `_safe_fetch` 复用 `_worker_*` 系列函数已有的重连逻辑，不引入新的重连机制。
3. **静默过滤无效数据**：空值和非数值在数据清洗阶段被过滤，不需要逐条记录日志（避免日志洪泛）。
4. **阈值可排除处理**：无法计算分位值的股票统一排除并记录原因，保证输出列表中所有股票都有明确的分位值。

## Testing Strategy

### 单元测试（Example-Based）

| 测试场景 | 描述 |
|----------|------|
| BaoStock 返回错误 | Mock error_code 非 '0'，验证返回 None |
| OSError 触发重连 | Mock OSError，验证 bs.login() 被调用 |
| 数据不足（< 30 条） | 提供 29 条有效数据，验证返回 None |
| 当前 PE 为负 | 提供有效历史但最新值为 -5.0，验证返回 None |
| 当前 PE 为零 | 提供有效历史但最新值为 0，验证返回 None |
| 空输入列表 | 调用 `pe_percentile_filter([])`，验证返回 `[]` |
| Future 超时 | Mock future.result 抛出 TimeoutError，验证排除 |
| 日志格式验证 | 运行已知输入，验证日志包含通过数、排除数、耗时 |
| 详情日志格式 | 验证通过股票的分位值以 dict 格式输出 |

### 属性测试（Property-Based）

使用 **Hypothesis** 库进行属性测试。

| 属性 | 测试策略 | 迭代次数 |
|------|----------|----------|
| 属性 1：数据清洗 | 生成混合列表（正数、负数、零、空串、字母串），验证过滤后仅含正数且正数无丢失 | ≥ 100 |
| 属性 2：百分位计算 | 生成 30-500 个正浮点数列表 + 一个正浮点数当前值，验证公式和范围 | ≥ 100 |
| 属性 3：阈值筛选 | 生成 (code, percentile) 元组列表，验证输出仅含 percentile < threshold 的项 | ≥ 100 |
| 属性 4：空输入 | 始终传入空列表，验证返回空列表 | ≥ 100 |

**属性测试标注格式**：
```python
# Feature: pe-percentile-filter, Property 2: 百分位计算正确性
@given(
    history=st.lists(st.floats(min_value=0.01, max_value=10000.0), min_size=30, max_size=500),
    current=st.floats(min_value=0.01, max_value=10000.0)
)
def test_percentile_calculation_correctness(history, current):
    ...
```

### 集成测试

| 测试场景 | 描述 |
|----------|------|
| 管道顺序执行 | Mock 所有步骤，验证 PE 筛选在 ROE 之后被调用 |
| 数据流正确传递 | 验证 ROE 输出 → PE 输入 → 最终结果的 list[str] 格式一致 |
| 进度条展示 | 验证 tqdm 被正确初始化（total、desc 参数） |

### 测试工具选择

- **测试框架**：pytest
- **属性测试库**：Hypothesis
- **Mock 工具**：unittest.mock（标准库）
- **配置**：每个属性测试至少运行 100 次迭代（`@settings(max_examples=100)`）

