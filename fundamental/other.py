import baostock as bs
import pandas as pd
file_url="C:\\Users\\nozhou\Documents\\02 Nora's File\\stock_data"
date_list = [2019, 4]
lg = bs.login()
code_list = ['sh.601666']
# 1查询季频估值指标盈利能力
profit_list = []
for i in code_list:
    rs_profit = bs.query_profit_data(code=i, year=date_list[0], quarter=date_list[1])
    while (rs_profit.error_code == '0') & rs_profit.next():
        profit_list.append(rs_profit.get_row_data())
result_profit = pd.DataFrame(profit_list, columns=rs_profit.fields)

# 2营运能力
operation_list = []
for i in code_list:
    rs_operation = bs.query_operation_data(code=i, year=date_list[0], quarter=date_list[1])
    while (rs_operation.error_code == '0') & rs_operation.next():
        operation_list.append(rs_operation.get_row_data())
result_operation = pd.DataFrame(operation_list, columns=rs_operation.fields)
print(result_operation)
# 3偿债能力
balance_list = []
for i in code_list:
    rs_balance = bs.query_balance_data(code=i, year=date_list[0], quarter=date_list[1])
    while (rs_balance.error_code == '0') & rs_balance.next():
        balance_list.append(rs_balance.get_row_data())
result_balance = pd.DataFrame(balance_list, columns=rs_balance.fields)

# 4成长能力
growth_list = []
for i in code_list:
    rs_growth = bs.query_growth_data(code=i, year=date_list[0], quarter=date_list[1])
    while (rs_growth.error_code == '0') & rs_growth.next():
        growth_list.append(rs_growth.get_row_data())
result_growth = pd.DataFrame(growth_list, columns=rs_growth.fields)

# 5季频现金流量
cash_flow_list = []
for i in code_list:
    rs_cash_flow = bs.query_cash_flow_data(code=i, year=date_list[0], quarter=date_list[1])
    while (rs_cash_flow.error_code == '0') & rs_cash_flow.next():
        cash_flow_list.append(rs_cash_flow.get_row_data())
result_cash_flow = pd.DataFrame(cash_flow_list, columns=rs_cash_flow.fields)

# 6查询杜邦指数
dupont_list = []
for i in code_list:
    rs_dupont = bs.query_dupont_data(code=i, year=date_list[0], quarter=date_list[1])
    while (rs_dupont.error_code == '0') & rs_dupont.next():
        dupont_list.append(rs_dupont.get_row_data())
result_dupont = pd.DataFrame(dupont_list, columns=rs_dupont.fields)

# 结果集输出到csv文件
# result_profit.to_csv(file_url+"\\\profit_data.csv", encoding="gbk", index=False)
# result_operation.to_csv(file_url+"\\operation_data.csv", encoding="gbk", index=False)
# result_balance.to_csv(file_url+"\\balance_data.csv", encoding="gbk", index=False)
# result_growth.to_csv(file_url+"\\growth_data.csv", encoding="gbk", index=False)
# result_cash_flow.to_csv(file_url+"\\cash_flow_data.csv", encoding="gbk", index=False)
# result_dupont.to_csv(r"E:\行业分析\行业财务数据获取\dupont_data.csv", encoding="gbk", index=False)



# #结果集输出到excel文件
# result_profit.to_excel(r"E:\行业分析\行业财务数据获取\profit_data.xlsx", encoding="gbk", index=False)
# result_operation.to_excel(r"E:\行业分析\行业财务数据获取\operation_data.xlsx", encoding="gbk", index=False)
# result_balance.to_excel(r"E:\行业分析\行业财务数据获取\balance_data.xlsx", encoding="gbk", index=False)
# result_growth.to_excel(r"E:\行业分析\行业财务数据获取\growth_data.xlsx", encoding="gbk", index=False)
# result_cash_flow.to_excel(r"E:\行业分析\行业财务数据获取\cash_flow_data.xlsx", encoding="gbk", index=False)
# result_dupont.to_excel(r"E:\行业分析\行业财务数据获取\dupont_data.xlsx", encoding="gbk", index=False)
bs.logout()