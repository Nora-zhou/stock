# -*- coding: utf-8 -*-
"""
止盈/止损策略工具

基于 ATR（平均真实波幅）计算止盈止损价位，使用支撑/压力位做边界修正。
支持两种模式：
  1. 买入前规划：仅输入股票代码，以最新收盘价为参考
  2. 已持仓监控：输入股票代码 + 成本价，以成本价为参考

独立运行：
  python technical/stop_loss_strategy.py sh.600549
  python technical/stop_loss_strategy.py sh.600549 --cost 23.5
"""

import sys
import os
import argparse
import logging
import datetime
import time

import baostock as bs
import pandas as pd
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'core'))

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────
# 可配置常量
# ──────────────────────────────────────────────

ATR_PERIOD = 14            # ATR 计算周期
ATR_STOP_MULTIPLIER = 2    # 止损 = 参考价 - N×ATR
ATR_PROFIT_MULTIPLIER = 3  # 止盈 = 参考价 + N×ATR
LOOKBACK_DAYS = 60         # 需要多少个交易日的数据
ROLLING_WINDOW = 10        # 找支撑/压力位的滚动窗口
CALENDAR_DAYS_BUFFER = 90  # 往前推多少自然日以确保获取足够交易日数据


# ──────────────────────────────────────────────
# 内部函数
# ──────────────────────────────────────────────

def _compute_atr(df: pd.DataFrame, period: int = ATR_PERIOD) -> float:
    """
    计算 ATR（平均真实波幅）。

    :param df: 包含 high, low, close 列的 DataFrame，按日期升序排列
    :param period: ATR 周期，默认 14
    :return: 最新的 ATR 值
    """
    high = df['high']
    low = df['low']
    prev_close = df['close'].shift(1)

    tr1 = high - low
    tr2 = (high - prev_close).abs()
    tr3 = (low - prev_close).abs()

    true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = true_range.rolling(window=period).mean()

    return atr.iloc[-1]


def _find_supports(df: pd.DataFrame, ref_price: float, window: int = ROLLING_WINDOW) -> list:
    """
    识别支撑位：使用 rolling window 找局部最低点。

    :param df: 包含 low 列的 DataFrame
    :param ref_price: 参考价
    :param window: 滚动窗口大小
    :return: 支撑位列表（最多3个），按距参考价从近到远排序
    """
    rolling_min = df['low'].rolling(window=window, center=True).min()
    # 某天的 low 等于 rolling min，则为局部支撑点
    support_mask = df['low'] == rolling_min
    support_values = df.loc[support_mask, 'low'].values

    # 去重（round 到 2 位小数）
    support_values = list(set(round(float(v), 2) for v in support_values))

    # 只保留低于参考价的
    support_values = [v for v in support_values if v < ref_price]

    # 按距参考价从近到远排序
    support_values.sort(key=lambda x: ref_price - x)

    return support_values[:3]


def _find_resistances(df: pd.DataFrame, ref_price: float, window: int = ROLLING_WINDOW) -> list:
    """
    识别压力位：使用 rolling window 找局部最高点。

    :param df: 包含 high 列的 DataFrame
    :param ref_price: 参考价
    :param window: 滚动窗口大小
    :return: 压力位列表（最多3个），按距参考价从近到远排序
    """
    rolling_max = df['high'].rolling(window=window, center=True).max()
    # 某天的 high 等于 rolling max，则为局部压力点
    resistance_mask = df['high'] == rolling_max
    resistance_values = df.loc[resistance_mask, 'high'].values

    # 去重（round 到 2 位小数）
    resistance_values = list(set(round(float(v), 2) for v in resistance_values))

    # 只保留高于参考价的
    resistance_values = [v for v in resistance_values if v > ref_price]

    # 按距参考价从近到远排序
    resistance_values.sort(key=lambda x: x - ref_price)

    return resistance_values[:3]


# ──────────────────────────────────────────────
# 核心函数
# ──────────────────────────────────────────────

def calculate_stop_loss(code: str, cost_price: float = None) -> dict:
    """
    计算单只股票的止盈止损价位。

    :param code: 股票代码，如 'sh.600549'
    :param cost_price: 持仓成本价（可选）。不传则使用最新收盘价作为参考价。
    :return: 结果字典，数据不足时返回 None
    """
    log = logging.getLogger(__name__)

    # 计算日期范围
    end_date = str(datetime.date.today())
    start_dt = datetime.date.today() - datetime.timedelta(days=CALENDAR_DAYS_BUFFER)
    start_date = str(start_dt)

    # 获取日K数据
    t0 = time.time()
    rs = bs.query_history_k_data_plus(
        code, "date,high,low,close",
        start_date=start_date, end_date=end_date,
        frequency="d", adjustflag="3"
    )

    data_list = []
    if rs.error_code != '0':
        log.warning(f"[stop_loss] {code} 查询失败: error_code={rs.error_code} msg={rs.error_msg}")
        return None

    while rs.next():
        data_list.append(rs.get_row_data())

    elapsed = time.time() - t0
    log.debug(f"[stop_loss] {code} 数据获取耗时={elapsed:.2f}s 行数={len(data_list)}")

    if not data_list:
        log.warning(f"[stop_loss] {code} 无数据返回")
        return None

    # 构建 DataFrame
    df = pd.DataFrame(data_list, columns=rs.fields)
    df['high'] = pd.to_numeric(df['high'], errors='coerce')
    df['low'] = pd.to_numeric(df['low'], errors='coerce')
    df['close'] = pd.to_numeric(df['close'], errors='coerce')
    df.dropna(subset=['high', 'low', 'close'], inplace=True)
    df.reset_index(drop=True, inplace=True)

    # 数据量检查
    if len(df) < 20:
        log.warning(f"[stop_loss] {code} 数据不足({len(df)}天)，需至少20天")
        return None

    if len(df) < ATR_PERIOD:
        log.warning(f"[stop_loss] {code} 数据不足({len(df)}天)，无法计算{ATR_PERIOD}日ATR")
        return None

    # 确定参考价
    current_close = df['close'].iloc[-1]
    if cost_price is not None:
        ref_price = cost_price
        # 异常成本价警告
        if cost_price < 0 or cost_price > current_close * 10:
            log.warning(f"[stop_loss] {code} 成本价异常({cost_price})，当前价={current_close}，仍继续计算")
    else:
        ref_price = current_close

    # 计算 ATR
    atr = _compute_atr(df, ATR_PERIOD)
    if pd.isna(atr) or atr <= 0:
        log.warning(f"[stop_loss] {code} ATR计算异常({atr})")
        return None

    # 初始止损止盈
    stop_loss = ref_price - ATR_STOP_MULTIPLIER * atr
    take_profit = ref_price + ATR_PROFIT_MULTIPLIER * atr

    # 找支撑/压力位
    supports = _find_supports(df, ref_price, ROLLING_WINDOW)
    resistances = _find_resistances(df, ref_price, ROLLING_WINDOW)

    # 支撑位修正：如果 ATR 止损低于最近支撑位，上调至支撑位
    if supports and supports[0] > stop_loss and supports[0] < ref_price:
        stop_loss = supports[0]

    # 压力位修正：如果 ATR 止盈高于最近压力位，下调至压力位
    if resistances and resistances[0] < take_profit:
        take_profit = resistances[0]

    # 风险收益比
    risk = ref_price - stop_loss
    reward = take_profit - ref_price
    if risk <= 0:
        risk_reward = 0.0
        log.warning(f"[stop_loss] {code} 止损过近(止损={stop_loss:.2f} >= 参考价={ref_price:.2f})，建议人工判断")
    else:
        risk_reward = round(reward / risk, 2)

    # 获取股票名称
    try:
        rs_name = bs.query_stock_basic(code=code)
        name_rows = []
        while rs_name.next():
            name_rows.append(rs_name.get_row_data())
        if name_rows:
            name_df = pd.DataFrame(name_rows, columns=rs_name.fields)
            stock_name = name_df['code_name'].values[0]
        else:
            stock_name = code
    except Exception:
        stock_name = code

    return {
        'code': code,
        'name': stock_name,
        'ref_price': round(ref_price, 2),
        'atr': round(atr, 2),
        'stop_loss': round(stop_loss, 2),
        'take_profit': round(take_profit, 2),
        'risk_reward': risk_reward,
        'supports': supports,
        'resistances': resistances,
    }


# ──────────────────────────────────────────────
# 命令行独立运行
# ──────────────────────────────────────────────

def _print_result(result: dict):
    """格式化打印止盈止损结果"""
    if result is None:
        print("数据不足，无法计算止盈止损。")
        return

    print(f"\n股票: {result['name']} ({result['code']})")
    if result.get('_is_cost'):
        print(f"参考价: {result['ref_price']:.2f} 元（持仓成本）")
    else:
        print(f"参考价: {result['ref_price']:.2f} 元（当前收盘价）")
    print("─────────────────────────")
    print(f"ATR({ATR_PERIOD}): {result['atr']:.2f} 元")
    print(f"止损价: {result['stop_loss']:.2f} 元")
    print(f"止盈价: {result['take_profit']:.2f} 元")

    if result['risk_reward'] == 0:
        print("风险收益比: 止损过近，建议人工判断")
    else:
        print(f"风险收益比: 1 : {result['risk_reward']:.2f}")

    print("─────────────────────────")
    if result['supports']:
        print(f"支撑位参考: {', '.join(f'{v:.2f}' for v in result['supports'])}")
    else:
        print("支撑位参考: 无有效支撑位")

    if result['resistances']:
        print(f"压力位参考: {', '.join(f'{v:.2f}' for v in result['resistances'])}")
    else:
        print("压力位参考: 无有效压力位")
    print()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='计算股票止盈止损价位')
    parser.add_argument('code', type=str, help='股票代码，如 sh.600549')
    parser.add_argument('--cost', type=float, default=None, help='持仓成本价（可选）')
    args = parser.parse_args()

    # 配置日志
    logging.basicConfig(
        level=logging.DEBUG,
        format='%(asctime)s [%(levelname)s] %(message)s',
        handlers=[logging.StreamHandler(sys.stdout)]
    )

    # 登录 BaoStock
    lg = bs.login()
    if lg.error_code != '0':
        print(f"BaoStock 登录失败: {lg.error_msg}")
        sys.exit(1)

    try:
        result = calculate_stop_loss(args.code, args.cost)
        if result and args.cost is not None:
            result['_is_cost'] = True
        _print_result(result)
    finally:
        bs.logout()
