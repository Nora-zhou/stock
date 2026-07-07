import baostock as bs
import pandas as pd

# class test:
# #
# #     def __init__(self):
# #         self.data_list=[]
# #         self.rs=None
# #
# #     def get(self,gpd):
# #         rs = bs.query_history_k_data_plus(gpd[0],"date,code,open,high,low,close,preclose,volume,amount,adjustflag,turn,tradestatus,pctChg,isST",start_date='2021-03-15', end_date='2021-03-16',frequency="d", adjustflag="3")
# #         while (rs.error_code == '0') & rs.next():
# #             self.data_list.append(rs.get_row_data())
# #             print(rs.get_row_data())
# #             self.rs=rs
# #
# # if __name__ == "__main__":
# #
# #     lg = bs.login()
# #     rs = bs.query_all_stock(day="2021-03-15")
# #     te=test()
# #     i=0
# #     while (rs.error_code == '0') & rs.next():
# #         i=i+1
# #         print(i)
# #         gpd=rs.get_row_data()
# #         te.get(gpd)
# #     result = pd.DataFrame(te.data_list, columns=te.rs.fields)
# #     result.to_csv(r"C:\Users\nozhou\Documents\\02 Nora's File\\all.csv", index=False)
# #     bs.logout()


lg = bs.login()
# 显示登陆返回信息
print('login respond error_code:'+lg.error_code)
print('login respond  error_msg:'+lg.error_msg)

# 获取行业分类数据
rs = bs.query_stock_industry()
# rs = bs.query_stock_basic(code_name="浦发银行")
print('query_stock_industry error_code:'+rs.error_code)
print('query_stock_industry respond  error_msg:'+rs.error_msg)

# 打印结果集
industry_list = []
while (rs.error_code == '0') & rs.next():
    # 获取一条记录，将记录合并在一起
    industry_list.append(rs.get_row_data())
result = pd.DataFrame(industry_list, columns=rs.fields)
# 结果集输出到csv文件
result.to_csv(r"C:\Users\\nozhou\Documents\\02 Nora's File\\stock_industry_1000.csv", encoding="gbk", index=False)
print(result)

# 登出系统
bs.logout()
