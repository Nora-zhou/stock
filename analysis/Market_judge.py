import baostock as bs
import pandas as pd
import datetime
import time

# 注意：bs.login() 由调用方（Main.py）统一管理，此模块不再自行登录/登出


def day_5_return(start_date):
    end_date = datetime.datetime.strptime(start_date, '%Y-%m-%d') + datetime.timedelta(days=5)
    end_date = end_date.strftime('%Y-%m-%d')
    rs = bs.query_history_k_data_plus("sh.601857",
                                      "date,code,turn",
                                      start_date=start_date, end_date=end_date,
                                      frequency="d", adjustflag="3")
    data_list = []
    while (rs.error_code == '0') & rs.next():
        # 获取一条记录，将记录合并在一起
        data_list.append(rs.get_row_data())
    result = pd.DataFrame(data_list, columns=rs.fields)
    result = result.apply(pd.to_numeric, errors='ignore')
    avg_result = result['turn'].mean()
    # print(result)
    print(avg_result)
    return avg_result


def avg_return(code, start_date, end_date):
    """
    换手率 >2 & <8 属于优秀
    :param code:
    :param start_date:
    :param end_date:
    :return: avg_turn
    """
    rs = bs.query_history_k_data_plus(code,
                                      "date,code,turn",
                                      start_date=start_date, end_date=end_date,
                                      frequency="d", adjustflag="3")

    data_list = []
    while (rs.error_code == '0') & rs.next():
        # 获取一条记录，将记录合并在一起
        data_list.append(rs.get_row_data())

    result = pd.DataFrame(data_list, columns=rs.fields)
    # 只对非'date'列做数值转换，避免日期列报错
    for col in result.columns:
        if col != 'date':
            result[col] = pd.to_numeric(result[col], errors='coerce')
    avg_result = result['turn'].mean()

    return avg_result



def ROE_3_year(code, start_date, end_date):
    """
    过去三年ROE大于15%，（说明公司经营状况良好）
    :param code:
    :param start_date:
    :param end_date:
    :return:
    """
    rs = bs.query_performance_express_report(code,
                                             start_date, end_date)
    result_list = []
    while (rs.error_code == '0') & rs.next():
        result_list.append(rs.get_row_data())
        # 获取一条记录，将记录合并在一起
    result = pd.DataFrame(result_list, columns=rs.fields)
    result = result.apply(pd.to_numeric, errors='ignore')
    #print(result)
    ROE_year = result['performanceExpressROEWa'].tolist()

    #print(ROE_year)
    return ROE_year


#ROE_3_year('sh.600036', start_date="2020-01-01", end_date="2022-12-31")
