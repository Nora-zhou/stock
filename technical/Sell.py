import numpy as np
from pandas_datareader import data as wb
import matplotlib.pyplot as plt
import baostock as bs
import pandas as pd
import Common_func
import datetime

# End_date=datetime.datetime.now()
# rs=Common_func.get_data('',End_date-5,End_date)
# data_list = []
# while (rs.error_code == '0') & rs.next():
#         # 获取一条记录，将记录合并在一起
#     data_list.append(rs.get_row_data())
# result = pd.DataFrame(data_list, columns=rs.fields)
#     # data_a = result.get('close').iloc[0]
# result.set_index('date', inplace=True)
#     # (result2 / result2.iloc[1] * 100).plot(figsize=(15, 6))
#     # result.drop('close', axis=1, inplace=True)
# result = result.apply(pd.to_numeric, errors='ignore')

import numpy as np
import matplotlib.pyplot as plt
import pandas as pd
# 重新生成模拟股票价格数据，增加数据点使图表更精细
np.random.seed(42)
dates_fine = pd.date_range('2023-01-01', periods=200)  # 增加日期范围
prices_fine = np.cumprod(1 + np.random.randn(200) * 0.01) * 100
df_fine = pd.DataFrame(data={'Price': prices_fine}, index=dates_fine)

# 寻找局部最低点和最高点作为支撑和压力点
minima_fine = df_fine['Price'].rolling(window=10, center=True).min()
maxima_fine = df_fine['Price'].rolling(window=10, center=True).max()
support_points_fine = df_fine[df_fine['Price'] == minima_fine]
resistance_points_fine = df_fine[df_fine['Price'] == maxima_fine]

# 绘制更精细的价格图、支撑线和压力线
plt.figure(figsize=(15, 8))
plt.plot(df_fine.index, df_fine['Price'], label='Stock Price', color='blue', linewidth=1)
plt.scatter(support_points_fine.index, support_points_fine['Price'], color='red', label='Support Points', s=10)
plt.scatter(resistance_points_fine.index, resistance_points_fine['Price'], color='green', label='Resistance Points', s=10)

# 为了更清晰地展示支撑线和压力线，我们连接局部最低点和最高点
plt.plot(support_points_fine.index, support_points_fine['Price'], color='red', linestyle='--', linewidth=0.5, label='Support Line')
plt.plot(resistance_points_fine.index, resistance_points_fine['Price'], color='green', linestyle='--', linewidth=0.5, label='Resistance Line')

plt.title('Detailed Demonstration of Support and Resistance Lines')
plt.xlabel('Date')
plt.ylabel('Price')
plt.legend()
plt.grid(True)

# 显示图表
plt.show()