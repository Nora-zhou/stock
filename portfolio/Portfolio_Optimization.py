# 投资组合优化
import numpy as np
from pandas_datareader import data as wb
import matplotlib.pyplot as plt
import baostock as bs
import pandas as pd
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'core'))
import Common_func

plt.rcParams['font.sans-serif'] = ['SimHei']


def portfolio():
    lg = bs.login()
    assets = ['sh.600176', 'sh.601666']
    i = 0
    for t in assets:
        data_list = []
        code_name = Common_func.get_codename(t)
        mydata = Common_func.get_data(t, '2019-01-01', '2023-07-10')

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

    print(result_data.tail())
    (result_data / result_data.iloc[0] * 100).plot(figsize=(10, 5))
    plt.show()

    bs.logout()
    log_returns = np.log(result_data / result_data.shift(1))
    log_mean = log_returns.mean() * 250  # 回报率
    log_cov = log_returns.cov()  # 协方差矩阵,，对角线元素代表股票的方差
    log_corr = log_returns.corr()  # 相关性

    num_assets = len(assets)
    """
            # weights = np.random.random(num_assets)
    # weights /= np.sum(weights)  # 保证加起来等于1
    # # a = weights[0] + weights[1]
    # expects_sum = np.sum(weights * log_returns.mean()) * 250  # 预期组合回报
    # expects_dot = np.dot(weights.T, np.dot(log_returns.cov() * 250, weights))
    # expects_sqrt = np.sqrt(np.dot(weights.T, np.dot(log_returns.cov() * 250, weights)))
        
    # print(expects_sum)
    # print(expects_dot)
    # print(expects_sqrt)
    """

    pfolio_returns = []
    pfolio_volatilities = []
    for x in range(1000):
        weights = np.random.random(num_assets)
        weights /= np.sum(weights)
        pfolio_returns.append(np.sum(weights * log_returns.mean()) * 250)
        pfolio_volatilities.append(np.sqrt(np.dot(weights.T, np.dot(log_returns.cov() * 250, weights))))
    pfolio_returns = np.array(pfolio_returns)
    pfolio_volatilities = np.array(pfolio_volatilities)
    #print(pfolio_volatilities)
    pfolios = pd.DataFrame({'Return': pfolio_returns, 'Volatility': pfolio_volatilities})
    pfolios.plot(x='Volatility', y='Return', kind='scatter', figsize=(10, 6))
    plt.xlabel("Expected Volatility")
    plt.ylabel("Expected Return")



portfolio()
