import numpy as np
from pandas_datareader import data as wb
import matplotlib.pyplot as plt
import baostock as bs
import pandas as pd
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'core'))
import Common_func

lg = bs.login()


def securities_std(code, start_date, end_date):
    """
    计算多个股票的对数回报率及方差
    :return:
    """
    rs = bs.query_history_k_data_plus(code,
                                      "date,high,low,open,close",  # "date,code,open,high,low,close,adjustflag"
                                      start_date=start_date, end_date=end_date,
                                      frequency="d", adjustflag="3")
    #### 打印结果集 ####
    data_list = []
    while (rs.error_code == '0') & rs.next():
        # 获取一条记录，将记录合并在一起
        data_list.append(rs.get_row_data())
    result = pd.DataFrame(data_list, columns=rs.fields)
    result.set_index('date', inplace=True)
    print(result)
    highs=result['high']
    lows=result['low']

    plt.figure(figsize=(16, 9))
    highs.plot()
    lows.plot()
    plt.hlines(highs.head(20).max(),
               highs.index.values[0],
               highs.index.values[-1],
               color='g')
    plt.hlines(lows.head(20).min(),
               highs.index.values[0],
               highs.index.values[-1],
               color='r')
    plt.title('R&S 600172')
    plt.grid()
    plt.show()

securities_std("sh.601666", '2023-08-10', '2023-10-10')
