# Implementation Plan: PE 历史分位筛选

## Overview

在现有 `Main.py` 中实现 PE 历史分位筛选作为选股管道的第 5 步。实现包括：添加模块级常量、创建 worker 函数、在 `stock_picking` 类中添加筛选方法、修改入口代码调用新步骤，以及编写对应的属性测试和单元测试。

## Tasks

- [x] 1. 添加常量定义和 worker 函数
  - [x] 1.1 在 Main.py 中添加 PE 筛选常量和 `_worker_pe_percentile` 函数
    - 在 `MAX_WORKERS` 常量附近添加 `PE_LOOKBACK_YEARS = 3` 和 `PE_PERCENTILE_THRESHOLD = 0.5`
    - 在 `_worker_roe` 函数之后创建 `_worker_pe_percentile(args)` 函数
    - Worker 接受 `(code, end_date)` 元组参数
    - 内部计算 start_date 为 end_date 往前 PE_LOOKBACK_YEARS 年
    - 调用 `bs.query_history_k_data_plus` 获取日频 peTTM 数据，字段为 `"date,code,peTTM"`
    - 使用 `_safe_fetch` 迭代结果集
    - 过滤空值和非数值，仅保留正数 peTTM
    - 若有效数据 < 30 条，返回 `(code, None)`
    - 取最后一条记录的 peTTM 作为当前值，若 <= 0 返回 `(code, None)`
    - 计算百分位：`count(history <= current) / len(history)`
    - 返回 `(code, percentile_value)`
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 2.1, 2.2, 2.3, 2.4, 4.1, 4.5_

- [x] 2. 实现 `pe_percentile_filter` 类方法
  - [x] 2.1 在 `stock_picking` 类中添加 `pe_percentile_filter` 方法
    - 在 `get_3_year_ROE` 方法之后添加新方法
    - 方法签名：`def pe_percentile_filter(self, code_list: list) -> list`
    - 若 code_list 为空，直接返回空列表
    - 创建 `ProcessPoolExecutor(max_workers=MAX_WORKERS, initializer=_pool_initializer)`
    - 构建参数列表 `[(code, self.end_date) for code in code_list]`
    - 提交所有 `_worker_pe_percentile` 任务
    - 使用 `tqdm` 显示进度条（total=len(code_list), desc="PE分位"）
    - 每个 future 使用 60 秒超时
    - 收集结果：percentile < PE_PERCENTILE_THRESHOLD 的股票通过
    - Worker 返回 None 或 future 异常/超时的股票被排除并记录日志
    - 在 `finally` 块中调用 `executor.shutdown(wait=False)`
    - 记录通过数量、排除数量、总耗时
    - 输出通过股票的详情日志（名称→分位值字典）
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 4.2, 4.3, 4.4, 4.6, 5.4_

- [x] 3. 集成到管道入口
  - [x] 3.1 修改 `__main__` 入口代码，在 ROE 之后调用 PE 筛选
    - 在 `final_codes = sp.get_3_year_ROE(turn_results_code)` 之后添加 PE 筛选调用
    - `pe_codes = sp.pe_percentile_filter(final_codes)`
    - 将最终展示结果改为使用 `pe_codes` 而非 `final_codes`
    - 更新 `final_display` 使用 PE 筛选后的结果
    - _Requirements: 5.1, 5.2, 5.3, 5.5_

- [x] 4. Checkpoint - 确保核心功能实现正确
  - Ensure all tests pass, ask the user if questions arise.

- [x] 5. 编写单元测试
  - [x] 5.1 创建 `tests/test_pe_percentile.py` 测试文件并编写单元测试
    - 使用 pytest 框架和 unittest.mock
    - 测试 BaoStock 返回错误时 worker 返回 None
    - 测试 OSError 触发 `_safe_fetch` 重连逻辑
    - 测试有效数据不足 30 条时返回 None
    - 测试当前 PE 为负或零时返回 None
    - 测试空输入列表返回空列表
    - 测试 future 超时时排除该股票
    - 测试正常场景下百分位计算和筛选逻辑
    - 测试日志输出包含通过数、排除数、耗时
    - _Requirements: 1.2, 1.3, 1.4, 2.3, 2.4, 3.3, 3.4, 3.5, 3.6, 4.4_

  - [x]* 5.2 Write property test: 数据清洗保持有效值不变
    - **Property 1: 数据清洗保持有效值不变**
    - 使用 Hypothesis 生成混合列表（正数、负数、零、空串、字母串）
    - 验证过滤后结果仅含正数且原始正数值无丢失
    - 使用 `@settings(max_examples=100)`
    - **Validates: Requirements 1.4**

  - [x]* 5.3 Write property test: 百分位计算正确性
    - **Property 2: 百分位计算正确性**
    - 使用 Hypothesis 生成 30-500 个正浮点数列表和一个正浮点数当前值
    - 验证计算结果等于 `count(history <= current) / len(history)`
    - 验证结果范围在 [0.0, 1.0] 之间
    - 使用 `@settings(max_examples=100)`
    - **Validates: Requirements 2.1, 2.2**

  - [x]* 5.4 Write property test: 阈值筛选完备性
    - **Property 3: 阈值筛选完备性**
    - 使用 Hypothesis 生成 (code, percentile) 元组列表
    - 验证通过筛选的股票其分位值全部 < PE_PERCENTILE_THRESHOLD
    - 验证分位值 >= 阈值的股票一定不在输出中
    - 使用 `@settings(max_examples=100)`
    - **Validates: Requirements 3.1, 3.2**

  - [x]* 5.5 Write property test: 空输入幂等性
    - **Property 4: 空输入幂等性**
    - 始终传入空列表，验证返回空列表且不抛出异常
    - 使用 `@settings(max_examples=100)`
    - **Validates: Requirements 3.4, 5.5**

- [x] 6. Final checkpoint - 确保所有测试通过
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation
- Property tests validate universal correctness properties from the design document
- Unit tests validate specific examples and edge cases
- Python is the implementation language (consistent with existing codebase)
- All new code is added to existing `Main.py` to match project architecture
- Tests use pytest + Hypothesis (property-based testing)

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["2.1"] },
    { "id": 2, "tasks": ["3.1"] },
    { "id": 3, "tasks": ["5.1", "5.2", "5.3", "5.4", "5.5"] }
  ]
}
```
