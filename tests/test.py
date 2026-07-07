import numpy as np
from pandas_datareader import data as wb
import matplotlib.pyplot as plt
import baostock as bs
import pandas as pd

lg = bs.login()
# 显示登陆返回信息
print('login respond error_code:' + lg.error_code)
print('login respond  error_msg:' + lg.error_msg)

def protfolio_rate_of_return(start_date, end_date):
    tickers = ["sh.601857", 'sh.603516']
    data_list = []
    #
    # print("-----------------" + tickers[0])
    # mydata = bs.query_history_k_data_plus(tickers[0],
    #                                       "date,close",
    #                                       start_date=start_date, end_date=end_date,
    #                                       )
    #
    # while (mydata.error_code == '0') & mydata.next():
    #     # 获取一条记录，将记录合并在一起
    #     data_list.append(mydata.get_row_data())
    # result = pd.DataFrame(data_list, columns=mydata.fields)
    #
    # result["sh.601857"] = result['close']
    #
    # print("-----------------" + tickers[1])
    mydata = bs.query_history_k_data_plus(tickers[1],
                                          "date,code,close,adjustflag",
                                          start_date=start_date, end_date=end_date,
                                          )

    while (mydata.error_code == '0') & mydata.next():
        # 获取一条记录，将记录合并在一起
        data_list.append(mydata.get_row_data())

    result = pd.DataFrame(data_list, columns=mydata.fields)
    result[tickers[1]] = result['close']

    print(result.info())
    print(result.tail())
    #
    # (result/result.iloc[1]*100).plot(figsize=(15,6))
    # plt.show()

if __name__ == '__main__':
    protfolio_rate_of_return('2023-01-01', '2023-07-5')
