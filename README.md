# Simple Return — 股票量化分析工具

一个基于 Python 的 A 股量化分析框架，整合了股票筛选、收益率计算、风险分析、投资组合优化及蒙特卡洛模拟等功能，数据来源使用 [BaoStock](http://baostock.com/) 接口。

---

## 目录

- [功能概览](#功能概览)
- [项目结构](#项目结构)
- [依赖套件](#依赖套件)
- [快速开始](#快速开始)
- [模块说明](#模块说明)
- [数据来源](#数据来源)

---

## 功能概览

| 功能 | 说明 |
|------|------|
| 股票筛选流水线 | 以简单收益率 → Beta → 换手率 → ROE 多层筛选优质标的 |
| 简单收益率计算 | 计算单支或多支股票的年化平均收益率 |
| Beta 系数 & 夏普率 | 衡量股票相对大盘的系统性风险及风险调整后回报 |
| 协方差 & 相关性 | 分析多支股票间的联动关系 |
| 投资组合优化 | 随机模拟 1000 种权重分配，绘制风险-收益散点图（有效前沿） |
| 蒙特卡洛模拟 | 预测未来 1000 个交易日的股价路径 |
| 基本面筛选 | 查询 EPS 增长、资产负债率、现金比率等财务指标 |
| 技术分析辅助 | 绘制高低点、支撑/压力线、移动平均线（MA50/MA200） |
| 回归分析 | 线性回归示例（房价与面积） |
| 财务数据获取 | 盈利能力、营运能力、偿债能力、成长能力、现金流、杜邦分析 |

---

## 项目结构

```
Simple Return/
│
├── Main.py                          # 主程序：股票筛选流水线（入口）
├── README.md
│
├── core/                            # 公共工具函数
│   └── Common_func.py               # 获取历史行情数据、查询股票名称
│
├── analysis/                        # 量化分析（收益率 / 风险 / 统计）
│   ├── Simple_Returns.py            # 简单收益率计算与图表绘制
│   ├── Calculating_Securities.py    # 对数收益率及年化标准差
│   ├── Beta.py                      # Beta 系数与夏普率计算
│   ├── Covariance and Correlation.py # 协方差矩阵与相关系数分析
│   └── Market_judge.py              # 换手率、ROE 指标筛选
│
├── portfolio/                       # 投资组合相关
│   ├── Portfolio_Optimization.py    # 随机权重模拟，绘制有效前沿
│   └── Monte Carlo.py               # 蒙特卡洛股价路径模拟
│
├── fundamental/                     # 基本面分析
│   ├── Basic.py                     # EPS 增长、资产负债率、现金比率
│   └── other.py                     # 盈利/营运/偿债/成长/现金流/杜邦查询
│
├── technical/                       # 技术分析
│   ├── highAndlow.py                # 高低点支撑压力线绘制
│   └── Sell.py                      # 支撑线与压力线可视化
│
├── regression/                      # 回归分析
│   └── Regression Analysis.py       # 线性回归示例（房价数据）
│
├── tests/                           # 测试脚本
│   └── test.py                      # 临时调试脚本
│
├── Inite_Data/
│   └── GetData.py                   # 初始化：下载全市场行业分类数据至 CSV
│
├── Project Solutions/
│   └── Project Solutions.py         # 示例：均线绘制与散点矩阵分析
│
└── Data/
    └── Housing.xlsx                 # 回归分析用示例数据（房价）
```

---

## 依赖套件

```bash
pip install baostock pandas numpy matplotlib scipy statsmodels pandas-datareader openpyxl
```

| 套件 | 用途 |
|------|------|
| `baostock` | A股历史行情与财务数据接口 |
| `pandas` | 数据处理 |
| `numpy` | 数值计算 |
| `matplotlib` | 图表绘制 |
| `scipy` | 统计分析、蒙特卡洛正态分布 |
| `statsmodels` | 线性回归（OLS） |
| `pandas-datareader` | 数据读取（部分模块保留） |
| `openpyxl` | 读取 Excel 文件 |

---

## 快速开始

### 1. 初始化行业数据

首次使用需先下载全市场股票行业分类数据：

```bash
python Inite_Data/GetData.py
```

此步骤会将数据输出至本地 CSV 文件，供 `Main.py` 载入使用。

> ⚠️ 请在 `GetData.py` 中修改输出路径为你本机的实际路径。

### 2. 执行股票筛选流水线

```bash
python Main.py
```

筛选流程如下：

```
全市场股票
  → 简单年化收益率 > 30%
  → Beta 夏普率 > 0.12
  → 换手率 2% ~ 8%
  → 近三年 ROE > 10%
```

### 3. 单独运行各分析模块

```bash
# 收益率计算与图表
python Simple_Returns.py

# 投资组合优化
python Portfolio_Optimization.py

# 蒙特卡洛模拟
python "Monte Carlo.py"

# 协方差与相关性
python "Covariance and Correlation.py"

# 回归分析
python "Regression Analysis.py"
```

---

## 模块说明

### `Main.py` — 股票筛选主流程

`stock_picking` 类封装了完整的多因子筛选流水线：

- `Simple_Returns()` — 计算全市场年化收益率，保留 > 30% 的标的
- `Beta_results(code_list)` — 计算 Beta 及夏普率，保留夏普率 > 0.12 的标的
- `get_turn(code_list)` — 筛选换手率介于 2%~8% 的标的（流动性优良）
- `get_3_year_ROE(code_list)` — 筛选近三年 ROE > 10% 的标的（经营质量良好）

### `Beta.py` — Beta 系数计算

以上证综合指数（`sh.000001`）为基准，计算个股的：
- **Beta 系数**：`< 0` 无关；`0~1` 防御型；`> 1` 进攻型
- **夏普率**：风险调整后的超额回报（无风险利率假设为 2.7%）

### `Portfolio_Optimization.py` — 投资组合优化

随机生成 1000 种资产权重组合，计算对应的预期回报率与波动率，并绘制风险-收益散点图，直观展示有效前沿。

### `Monte Carlo.py` — 蒙特卡洛股价模拟

基于对数正态分布，模拟未来 1000 个交易日、10 条价格路径，用于估算未来股价区间。

### `Market_judge.py` — 市场质量指标

- `avg_return(code, start, end)` — 计算平均换手率
- `ROE_3_year(code, start, end)` — 查询近期 ROE 数据

### `Basic.py` — 基本面指标

- `EPS_growth()` — 计算季度 EPS 增长（TTM）
- `query_balance()` — 查询现金比率与资产负债率

---

## 数据来源

本项目使用 [BaoStock](http://baostock.com/) 提供的免费 A 股数据接口，涵盖：

- 日 K 历史行情（复权）
- 换手率
- 季度财务报表（盈利、资产负债、现金流、成长、杜邦）
- 业绩快报（ROE）
- 股票基础信息（股票名称、行业分类）

使用前需通过 `bs.login()` 登录，程序结束时以 `bs.logout()` 登出。

---

## 注意事项

- 部分文件（`Main.py`、`GetData.py`）包含**硬编码的本地路径**，使用前请替换为实际路径。
- 所有股票代码格式为 BaoStock 规范：上交所前缀 `sh.`，深交所前缀 `sz.`。
- 本项目为个人学习与研究用途，不构成任何投资建议。
