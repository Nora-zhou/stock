import numpy as np
from pandas_datareader import data as wb
import matplotlib.pyplot as plt
import baostock as bs
import pandas as pd
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'core'))
import Common_func

plt.rcParams['font.sans-serif'] = ['SimHei']
# 注意：bs.login() 由调用方（Main.py）统一管理，此模块不再自行登录/登出


def __ini__():
    pass


def rate_of_return(code, start_date, end_date):
    """
    计算单只股票的回报率，
    显示图表 - 回报率走势
    :param code:
    :param start_date:
    :param end_date:
    :return: 年化简单回报率，若数据为空则返回 0.0
    """
    rs = Common_func.get_data(code, start_date, end_date)
    data_list = []
    while (rs.error_code == '0') & rs.next():
        data_list.append(rs.get_row_data())

    # 空数据保护：停牌或上市不足时直接返回 0
    if not data_list:
        return 0.0

    result = pd.DataFrame(data_list, columns=rs.fields)
    result.set_index('date', inplace=True)
    result = result.apply(pd.to_numeric, errors='coerce')

    simple_return = (result / result.shift(1)) - 1
    result['simple_return'] = simple_return

    avg_returns_a = result['simple_return'].mean() * 250
    return round(avg_returns_a, 5)


def protfolio_rate_of_return(start_date, end_date):
    """
    计算多个股票回报率，并设置为同一起点
    绘制图表
    :param start_date:
    :param end_date:
    :return:
    """
    tickers = ["sh.601698", 'sh.600118', 'sh.600547', 'sh.600418', 'sh.601899', 'sz.002553', 'sz.002703']

    i = 0
    for t in tickers:
        data_list = []
        code_name = Common_func.get_codename(t)
        mydata = Common_func.get_data(t, start_date, end_date)

        while (mydata.error_code == '0') & mydata.next():
            # 获取一条记录，将记录合并在一起
            data_list.append(mydata.get_row_data())

        result = pd.DataFrame(data_list, columns=mydata.fields)

        result[code_name] = result['close']  # tickers_name[i]
        if i == 0:
            result2 = result
        i = i + 1
        result2[code_name] = result['close']

    result2 = result2.apply(pd.to_numeric, errors='ignore')  # 转变类型至number
    result2.set_index('date', inplace=True)
    result2.drop('close', axis=1, inplace=True)
    (result2 / result2.iloc[1] * 100).plot(figsize=(15, 6))

    plt.show()
    bs.logout()


def indices_rate_of_return(start_date, end_date):
    """
    大盘指数
    :param start_date:
    :param end_date:
    :return:
    """
    tickers = ["sh.000001", 'sh.601666']  # , 'sh.601857', 'sh.603156', 'sh.601899', 'sh.600036', 'sz.000651'
    i = 0
    for t in tickers:
        code_name = Common_func.get_codename(t)
        data_list = []
        print("-----------------" + t)
        mydata = Common_func.get_data(t, start_date, end_date)

        while (mydata.error_code == '0') & mydata.next():
            # 获取一条记录，将记录合并在一起
            data_list.append(mydata.get_row_data())
        result = pd.DataFrame(data_list, columns=mydata.fields)
        result[code_name] = result['close']
        if i == 0:
            result2 = result
        i = i + 1
        result2[code_name] = result['close']

    result2 = result2.apply(pd.to_numeric, errors='ignore')  # 转变类型至number
    result2.set_index('date', inplace=True)
    # (result2 / result2.iloc[1] * 100).plot(figsize=(15, 6))
    result2.drop('close', axis=1, inplace=True)
    (result2 / result2.iloc[0] * 100).plot(figsize=(15, 6))

    plt.show()


if __name__ == '__main__':
    rate_of_return("sh.000001", '2019-01-01', '2023-07-10')
    #protfolio_rate_of_return('2021-01-01', '2023-08-29')
    indices_rate_of_return('2019-01-01', '2023-07-24')
