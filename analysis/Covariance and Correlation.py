import numpy as np
from pandas_datareader import data as wb
import matplotlib.pyplot as plt
import baostock as bs
import pandas as pd
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'core'))
import Common_func


def correlation():
    tickers = ['sz.000001', 'sh.601857']  # "sh.600036",  'sh.603156'
    i = 0
    for t in tickers:
        data_list = []
        code_name=Common_func.get_codename(t)
        mydata = Common_func.get_data(t, '2021-01-01', '2023-07-10')

        while (mydata.error_code == '0') & mydata.next():
            # 获取一条记录，将记录合并在一起
            data_list.append(mydata.get_row_data())
        result = pd.DataFrame(data_list, columns=mydata.fields)
        result[t] = result['close']
        if i == 0:
            result2 = result
        i = i + 1
        result2[t] = result['close']

    result2 = result2.apply(pd.to_numeric, errors='ignore')  # 转变类型至number
    result2.set_index('date', inplace=True)

    result2.drop('close', axis=1, inplace=True)  # 删除close 列

    # calculationg ---------------
    sec_return = np.log(result2 / result2.shift(1))
    cov=sec_return.cov()
    cov_matrix = sec_return.cov() * 250   # 协方差越大，变量之间关系越紧密
    corr = sec_return.corr()  # 相关性
    print(cov_matrix)
    print(corr)
    weights = np.array([0.5, 0.5])

    var_01 = sec_return['sz.000001'].var() * 250
    var_57 = sec_return['sh.601857'].var() * 250
    vars_01 = float(var_01)
    vars_057 = float(var_57)
    pfolio_var = np.dot(weights.T, np.dot(sec_return.cov() * 250, weights))
    pfolio_vol = (np.dot(weights.T, np.dot(sec_return.cov() * 250, weights))) ** 0.5  # sec_returns.cov
    dr = pfolio_var - (weights[0] ** 2 * vars_01) - (weights[1] ** 2 * vars_057)
    print(str(round(dr * 100, 3)) + '%')
    bs.logout()



if __name__ == '__main__':
    correlation()
