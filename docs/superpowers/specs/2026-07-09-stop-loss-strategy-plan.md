# 止盈/止损策略 — 实现计划

**设计文档：** `docs/superpowers/specs/2026-07-09-stop-loss-strategy-design.md`

---

## 任务清单

### Task 1：创建 `technical/stop_loss_strategy.py` 基础框架

**文件：** `technical/stop_loss_strategy.py`

**内容：**
- 模块头部：导入 baostock, pandas, numpy, argparse, logging, datetime, time, os, sys
- 添加 sys.path.insert 指向项目根目录（复用 core/Common_func）
- 定义可配置常量：`ATR_PERIOD`, `ATR_STOP_MULTIPLIER`, `ATR_PROFIT_MULTIPLIER`, `LOOKBACK_DAYS`, `ROLLING_WINDOW`
- 空的 `calculate_stop_loss` 函数骨架（返回 None）

**验收：** 文件可被 import 无报错。

---

### Task 2：实现 ATR 计算逻辑

**文件：** `technical/stop_loss_strategy.py`

**内容：**
- 内部函数 `_compute_atr(df: pd.DataFrame, period: int) -> float`
- 输入：包含 high, low, close 列的 DataFrame（按日期升序）
- 计算 True Range：`max(high-low, abs(high-prev_close), abs(low-prev_close))`
- ATR = 最近 `period` 天 True Range 的简单移动平均取最后一个值
- 返回 ATR 浮点数

**验收：** 对已知数据手工验算 ATR 值一致。

---

### Task 3：实现支撑/压力位识别逻辑

**文件：** `technical/stop_loss_strategy.py`

**内容：**
- 内部函数 `_find_supports(df: pd.DataFrame, ref_price: float, window: int) -> list[float]`
  - 使用 `df['low'].rolling(window, center=True).min()` 找局部最低点
  - 筛选：某天 low == rolling min 的那些天
  - 只保留 < ref_price 的支撑点
  - 按距 ref_price 从近到远排序，取前 3 个
- 内部函数 `_find_resistances(df: pd.DataFrame, ref_price: float, window: int) -> list[float]`
  - 使用 `df['high'].rolling(window, center=True).max()` 找局部最高点
  - 筛选：某天 high == rolling max 的那些天
  - 只保留 > ref_price 的压力点
  - 按距 ref_price 从近到远排序，取前 3 个
- 去重：同一价位出现多次只保留一个（round 到 2 位小数后去重）

**验收：** 对单调上升数据返回空支撑列表，对有明显波动的数据返回合理的支撑/压力位。

---

### Task 4：实现 `calculate_stop_loss` 主函数

**文件：** `technical/stop_loss_strategy.py`

**内容：**
1. 调用 BaoStock 获取近 90 自然日的日K数据（date, high, low, close）
2. 数据清洗：转 numeric，排除空值行
3. 判断数据量是否 >= 20 天，不足则返回 None
4. 确定参考价：cost_price 有值则用 cost_price，否则用最后一天 close
5. 调用 `_compute_atr` 获取 ATR
6. 计算初始止损 = ref_price - ATR_STOP_MULTIPLIER × ATR
7. 计算初始止盈 = ref_price + ATR_PROFIT_MULTIPLIER × ATR
8. 调用 `_find_supports` 和 `_find_resistances`
9. 修正逻辑：
   - 如果 supports 非空且 supports[0] > stop_loss 且 supports[0] < ref_price → stop_loss = supports[0]
   - 如果 resistances 非空且 resistances[0] < take_profit → take_profit = resistances[0]
10. 计算风险收益比，处理止损 >= 参考价的极端情况
11. 获取股票名称（优先从 code_name_map，否则调用 query_stock_basic）
12. 返回结果字典

**验收：** 输入 `sh.600549` 能返回完整结果字典，各字段类型正确。

---

### Task 5：实现命令行独立运行模式

**文件：** `technical/stop_loss_strategy.py`

**内容：**
- `if __name__ == '__main__'` 块
- argparse 定义：
  - 位置参数 `code`（必选）
  - `--cost` 可选，float 类型
- 独立运行时自行 `bs.login()` / `bs.logout()`
- 调用 `calculate_stop_loss(code, cost_price)`
- 格式化打印输出（按设计文档中的独立运行输出格式）
- 处理返回 None 的情况（打印"数据不足，无法计算"）

**验收：** 命令行 `python technical/stop_loss_strategy.py sh.600549` 和 `python technical/stop_loss_strategy.py sh.600549 --cost 23.5` 均能正确输出。

---

### Task 6：Main.py 集成 — 添加 worker 函数和类方法

**文件：** `Main.py`

**内容：**
- 新增顶层 worker 函数 `_worker_stop_loss(args)`：
  - 参数：`(code, end_date)`
  - 在子进程中导入并调用 `calculate_stop_loss`（需要在 worker 内部 import）
  - 返回 `(code, result_dict_or_None)`
- 新增 `stock_picking` 类方法 `stop_loss_analysis(self, code_list: list) -> list[dict]`：
  - 创建 ProcessPoolExecutor，使用 _pool_initializer
  - 并行计算所有股票的止盈止损
  - tqdm 进度条，desc="止盈止损"
  - 收集非 None 结果
  - 格式化打印表格输出
  - 返回结果列表

**验收：** 传入 code_list 能并行计算并输出表格。

---

### Task 7：Main.py 入口调用

**文件：** `Main.py`

**内容：**
- 在 `if __name__ == '__main__'` 块中，PE 分位筛选之后增加：
  ```python
  sp.stop_loss_analysis(pe_codes)
  ```
- 日志记录 Step 6 开始/结束

**验收：** 完整运行 Main.py，Step 6 止盈止损在 PE 筛选后正确执行并输出表格。

---

## 依赖关系

```
Task 1 → Task 2 → Task 4
Task 1 → Task 3 → Task 4
Task 4 → Task 5（独立运行）
Task 4 → Task 6 → Task 7（主管道集成）
```

Task 2 和 Task 3 可并行开发。
Task 5 和 Task 6/7 可并行开发（两条独立路径）。

---

## 预估工作量

| Task | 预估 |
|------|------|
| Task 1 | 5 分钟 |
| Task 2 | 15 分钟 |
| Task 3 | 15 分钟 |
| Task 4 | 20 分钟 |
| Task 5 | 10 分钟 |
| Task 6 | 15 分钟 |
| Task 7 | 5 分钟 |
| **合计** | **~85 分钟** |
