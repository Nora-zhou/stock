# beta =0 /no relationship beta <1 defensive beta>1 aggressive
import numpy as np
from pandas_datareader import data as wb
import matplotlib.pyplot as plt
import baostock as bs
import pandas as pd
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'core'))
import Common_func

# 注意：bs.login() 由调用方（Main.py）统一管理，此模块不再自行登录/登出


def beta(tickers, start_date, end_date, market_df=None):
    """
    计算股票相对于大盘的 Beta 值与 Sharpe 比率。

    :param tickers: [市场指数代码, 股票代码]，如 ['sh.000001', 'sh.600418']
    :param start_date: 开始日期
    :param end_date: 结束日期
    :param market_df: 可选，预先下载好的大盘 DataFrame（含 'date','close' 列），
                      传入后跳过大盘数据的网络请求，节省时间。
    :return: (PG_beta, Sharpe)
    """
    result_data = None

    for idx, t in enumerate(tickers):
        # 大盘数据：优先使用传入的缓存，否则从网络获取
        if idx == 0 and market_df is not None:
            data_list = market_df[['date', 'close']].values.tolist()
            col_fields = ['date', 'close']
            result = pd.DataFrame(data_list, columns=col_fields)
        else:
            data_list = []
            mydata = Common_func.get_data(t, start_date, end_date)
            while (mydata.error_code == '0') & mydata.next():
                data_list.append(mydata.get_row_data())
            if not data_list:
                return None, None  # 空数据保护
            result = pd.DataFrame(data_list, columns=mydata.fields)

        # 用 index 位置命名列（避免依赖中文硬编码）
        col_label = f'stock_{idx}'
        result[col_label] = result['close']

        if result_data is None:
            result_data = result[['date', col_label]].copy()
        else:
            result_data = result_data.merge(
                result[['date', col_label]], on='date', how='inner'
            )

    if result_data is None or result_data.empty:
        return None, None

    result_data.set_index('date', inplace=True)

    # 转换为数值
    result_data = result_data.apply(pd.to_numeric, errors='coerce')

    sec_returns = np.log(result_data / result_data.shift(1))
    cov = sec_returns.cov() * 250

    cov_with_market = cov.iloc[0, 1]
    market_var = sec_returns.iloc[:, 0].var() * 250   # 用 index 0，不依赖中文列名

    if market_var == 0:
        return None, None

    PG_beta = cov_with_market / market_var
    Pg_er = 0.027 + PG_beta * 0.05
    stock_std = sec_returns.iloc[:, 1].std() * (250 ** 0.5)  # 用 index 1，不依赖中文列名

    if stock_std == 0:
        return PG_beta, None

    Sharpe = (Pg_er - 0.027) / stock_std

    return PG_beta, Sharpe
