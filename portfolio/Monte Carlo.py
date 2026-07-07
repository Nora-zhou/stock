import numpy as np
from pandas_datareader import data as wb
import matplotlib.pyplot as plt
import baostock as bs
import pandas as pd
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'core'))
import Common_func
from scipy.stats import norm

plt.rcParams['font.sans-serif'] = ['SimHei']


def monte():
    lg = bs.login()
    tickers = ['sz.002703']  # "sh.600036",  'sh.603156'
    i = 0
    for t in tickers:
        data_list = []
        code_name = Common_func.get_codename(t)
        mydata = Common_func.get_data(t, '2021-01-01', '2023-08-29')

        while (mydata.error_code == '0') & mydata.next():
            # 获取一条记录，将记录合并在一起
            data_list.append(mydata.get_row_data())
        result = pd.DataFrame(data_list, columns=mydata.fields)
        result[code_name] = result['close']
        if i == 0:
            result_data = result
        i = i + 1
        result_data[code_name] = result['close']

    result_data = result_data.apply(pd.to_numeric, errors='ignore')  # 转变类型至number
    result_data.set_index('date', inplace=True)

    result_data.drop('close', axis=1, inplace=True)  # 删除close 列

    log_return = np.log(1 + result_data.pct_change())
    # print(log_return.tail())
    log_return.plot(figsize=(10, 6))

    u = log_return.mean()
    var = log_return.var()
    drift = u - (0.5 * var)
    stdev = log_return.std()
    # print(stdev)
    np.array(drift)
    drift_ar = drift.values
    stdev_ar = stdev.values
    z = norm.ppf(np.random.rand(10, 2))
    t_intervals = 1000
    iterations = 10

    daily_returns = np.exp(drift.values + stdev.values * norm.ppf(np.random.rand(t_intervals, iterations)))
    # plt.show()
    print(daily_returns)
    S0 = result_data.iloc[-1]
    price_list = np.zeros_like(daily_returns)
    price_list[0] = S0

    for t in range(1, t_intervals):
        price_list[t] = price_list[t - 1] * daily_returns[t]
    print(price_list)
    plt.figure(figsize=(10, 6))
    plt.plot(price_list)
    plt.show()


monte()
