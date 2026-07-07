import numpy as np
from pandas_datareader import data as wb
import matplotlib.pyplot as plt
import baostock as bs
import pandas as pd
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'core'))
import Common_func

lg = bs.login()
def securities_std():
    """
    计算多个股票的对数回报率及方差
    :return:
    """
    tickers = ["sh.601698", 'sh.600118', 'sh.600547', 'sh.600418','sh.601899','sh.600036','sz.002553','sz.002703']
    i = 0
    for t in tickers:
        data_list = []
        code_name=Common_func.get_codename(t)
        mydata = Common_func.get_data(t, '2019-01-01', '2023-08-29')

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

    result2.drop('close', axis=1, inplace=True)  # 删除close 列

    # calculationg ---------------
    sec_returns = np.log(result2 / result2.shift(1))

    # mean_250 = sec_returns['sh.603516'].mean() * 250
    # std_250 = sec_returns['sh.603516'].std() * 250 ** 0.5
    # print(mean_250, std_250)
    for i in tickers:
        code_name=Common_func.get_codename(i)
        mean_250 = sec_returns[code_name].mean() * 250
        std_250 = sec_returns[code_name].std() * 250 ** 0.5

        print(mean_250, std_250)
    bs.logout()


if __name__ == '__main__':
    securities_std()
