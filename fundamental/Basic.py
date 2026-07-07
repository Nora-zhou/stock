import matplotlib.pyplot as plt
import baostock as bs
import pandas as pd
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'core'))
import Common_func

plt.rcParams['font.sans-serif'] = ['SimHei']
lg = bs.login()


def __ini__():
    pass


def EPS_growth(code, year, quarter):
    """

    :param code:
    :param year:
    :param quarter:
    :return:
    """
    profit_list = []
    profit_list2 = []
    rs_profit = bs.query_profit_data(code=code, year=year, quarter=quarter - 1)
    rs_profit2 = bs.query_profit_data(code=code, year=year, quarter=quarter)
    while (rs_profit.error_code == '0') & rs_profit.next():
        profit_list.append(rs_profit.get_row_data())
    result_profit = pd.DataFrame(profit_list, columns=rs_profit.fields)
    result_profit = result_profit.apply(pd.to_numeric, errors='ignore')

    while (rs_profit2.error_code == '0') & rs_profit2.next():
        profit_list2.append(rs_profit2.get_row_data())
    result_profit2 = pd.DataFrame(profit_list2, columns=rs_profit2.fields)
    result_profit2 = result_profit2.apply(pd.to_numeric, errors='ignore')

    before = result_profit['epsTTM'].iloc[-1]
    after = result_profit2['epsTTM'].iloc[-1]
    #
    # print(before)
    # print(after)
    selected_stocks = after - before
    # print(selected_stocks)
    return selected_stocks


def query_balance(code, year, quarter):
    """
    获取财务基础指标，负债比例小于0.5，现金比率>0
    :param code:
    :param year:
    :param quarter:
    :return: 返回现金比率、资产负债率
    """
    balance_list = []
    rs_balance = bs.query_balance_data(code=code, year=year, quarter=quarter)
    while (rs_balance.error_code == '0') & rs_balance.next():
        balance_list.append(rs_balance.get_row_data())
    result_balance = pd.DataFrame(balance_list, columns=rs_balance.fields)
    liability = result_balance['liabilityToAsset'].iloc[-1]  # 资产负载率
    return result_balance['cashRatio'].iloc[-1], liability


tickers = ["sh.601698", 'sh.600547', 'sh.601899', 'sh.603156', 'sz.002703', 'sz.002284', 'sz.002334','sz.002192']
for code in tickers:
    Total = []

    codename = Common_func.get_codename(code)
    EPS_Rate = EPS_growth(code, '2023', 3)
    cash_rate, liability_rate = query_balance(code, '2023', 3)

    Total.extend([codename, EPS_Rate, cash_rate, liability_rate])
    print(Total)
