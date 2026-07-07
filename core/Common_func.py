import numpy as np
from pandas_datareader import data as wb
import matplotlib.pyplot as plt
import baostock as bs
import pandas as pd


# lg = bs.login()
# 显示登陆返回信息


def get_data(code, start_date, end_date):
    rs = bs.query_history_k_data_plus(code,
                                      "date,close",  # "date,code,open,high,low,close,adjustflag"
                                      start_date=start_date, end_date=end_date,
                                      frequency="d", adjustflag="3")
    # print('query_history_k_data_plus respond error_code:' + rs.error_code)
    # print('query_history_k_data_plus respond  error_msg:' + rs.error_msg)
    return rs


def get_codename(code):
    #### 登陆系统 ####
    # lg = bs.login()
    # 显示登陆返回信息
    # print('login respond error_code:' + lg.error_code)
    # print('login respond  error_msg:' + lg.error_msg)
    rs = bs.query_stock_basic(code=code)
    data_list = []
    while (rs.error_code == '0') & rs.next():
        # 获取一条记录，将记录合并在一起
        data_list.append(rs.get_row_data())
    result = pd.DataFrame(data_list, columns=rs.fields)
    code_name = result['code_name'].values[0]
    #print(code_name)
    return code_name
