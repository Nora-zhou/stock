import baostock as bs
import pandas as pd
import matplotlib.pyplot as plt

lg = bs.login()


# 显示登陆返回信息
def get_data(code, start_date, end_date):
    rs = bs.query_history_k_data_plus(code,
                                      "date,open,volume",  # "date,code,open,high,low,close,adjustflag"
                                      start_date=start_date, end_date=end_date,
                                      frequency="d", adjustflag="3")
    # rs = get_data(code, start_date, end_date)
    #### 打印结果集 ####
    data_list = []
    while (rs.error_code == '0') & rs.next():
        # 获取一条记录，将记录合并在一起
        data_list.append(rs.get_row_data())
    result = pd.DataFrame(data_list, columns=rs.fields)

    result.set_index('date', inplace=True)

    # result[code] = result['close']
    result = result.apply(pd.to_numeric, errors='ignore')  # 转变类型至number

    # result.drop('close', axis=1, inplace=True)  # 删除close 列

    return result


gsyh = get_data('sh.601398', '2020-01-01', '2023-07-24')
zsyh = get_data('sh.600036', '2020-01-01', '2023-07-24')

# gsyh['close'].plot(label='gs', figsize=(16, 8), title='closing prices')
# zsyh['close'].plot(label='zs')

# -------------绘制50、200天均线
zsyh['MA50'] = zsyh['open'].rolling(50).mean()
zsyh['MA200'] = zsyh['open'].rolling(200).mean()

# zsyh[['open', 'MA50', 'MA200']].plot(label='gs', figsize=(16, 8))
# gsyh['volume'].plot(label='gs', figsize=(16, 8), title='volume Traded')
# zsyh['volume'].plot(label='zs')

#
# a = zsyh['volume'].argmax()
# gsyh['total traded'] = gsyh['close'] * gsyh['volume']
# zsyh['total traded'] = zsyh['close'] * zsyh['volume']
# gsyh['total traded'].plot(label='gs', figsize=(16, 8), title='total traded')
# zsyh['total traded'].plot(label='zs')

# plt.legend()
# plt.show()

from pandas.plotting import scatter_matrix

# ------------散点图
bank = pd.concat([zsyh['open'], gsyh['open']], axis=1)
bank.columns = ['zsyh open', 'gsyh open']
# scatter_matrix()
scatter_matrix(bank, figsize=(8, 8), alpha=0.2)
plt.show()
# print(bank.tail())
