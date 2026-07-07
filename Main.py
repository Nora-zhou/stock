# -*- coding: utf-8 -*-
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

import baostock as bs
import pandas as pd
import datetime
import numpy as np
from concurrent.futures import ProcessPoolExecutor, as_completed
from tqdm import tqdm

# ──────────────────────────────────────────────
# 子进程工作函数（必须定义在模块顶层，multiprocessing 才能序列化）
# 每个子进程独立 login/logout，避免 BaoStock socket 共用冲突
# ──────────────────────────────────────────────

def _worker_simple_return(args):
    """子进程：计算单只股票年化简单回报率"""
    code, start_date, end_date = args
    import baostock as bs
    import pandas as pd
    bs.login()
    try:
        rs = bs.query_history_k_data_plus(
            code, "date,close",
            start_date=start_date, end_date=end_date,
            frequency="d", adjustflag="3"
        )
        data_list = []
        while (rs.error_code == '0') & rs.next():
            data_list.append(rs.get_row_data())

        if not data_list:
            return code, 0.0

        result = pd.DataFrame(data_list, columns=rs.fields)
        result.set_index('date', inplace=True)
        result = result.apply(pd.to_numeric, errors='coerce')
        simple_return = (result / result.shift(1)) - 1
        avg_returns_a = simple_return['close'].mean() * 250
        return code, round(avg_returns_a, 5)
    except Exception:
        return code, 0.0
    finally:
        bs.logout()


def _worker_beta(args):
    """子进程：计算单只股票的 Beta 和 Sharpe，大盘数据以序列化列表传入"""
    code, start_date, end_date, market_records = args
    import baostock as bs
    import pandas as pd
    import numpy as np
    bs.login()
    try:
        # 股票数据
        rs = bs.query_history_k_data_plus(
            code, "date,close",
            start_date=start_date, end_date=end_date,
            frequency="d", adjustflag="3"
        )
        stock_list = []
        while (rs.error_code == '0') & rs.next():
            stock_list.append(rs.get_row_data())

        if not stock_list:
            return code, None, None

        stock_df = pd.DataFrame(stock_list, columns=['date', 'close'])
        stock_df.rename(columns={'close': 'stock'}, inplace=True)

        market_df = pd.DataFrame(market_records, columns=['date', 'market'])

        merged = market_df.merge(stock_df, on='date', how='inner')
        if merged.empty:
            return code, None, None

        merged.set_index('date', inplace=True)
        merged = merged.apply(pd.to_numeric, errors='coerce').dropna()

        sec_returns = np.log(merged / merged.shift(1)).dropna()
        cov = sec_returns.cov() * 250
        cov_with_market = cov.iloc[0, 1]
        market_var = sec_returns['market'].var() * 250

        if market_var == 0:
            return code, None, None

        pg_beta = cov_with_market / market_var
        pg_er = 0.027 + pg_beta * 0.05
        stock_std = sec_returns['stock'].std() * (250 ** 0.5)

        if stock_std == 0:
            return code, pg_beta, None

        sharpe = (pg_er - 0.027) / stock_std
        return code, pg_beta, sharpe
    except Exception:
        return code, None, None
    finally:
        bs.logout()


def _worker_turn(args):
    """子进程：计算单只股票的平均换手率"""
    code, start_date, end_date = args
    import baostock as bs
    import pandas as pd
    bs.login()
    try:
        rs = bs.query_history_k_data_plus(
            code, "date,code,turn",
            start_date=start_date, end_date=end_date,
            frequency="d", adjustflag="3"
        )
        data_list = []
        while (rs.error_code == '0') & rs.next():
            data_list.append(rs.get_row_data())

        if not data_list:
            return code, float('nan')

        result = pd.DataFrame(data_list, columns=rs.fields)
        for col in result.columns:
            if col != 'date':
                result[col] = pd.to_numeric(result[col], errors='coerce')
        return code, result['turn'].mean()
    except Exception:
        return code, float('nan')
    finally:
        bs.logout()


def _worker_roe(args):
    """子进程：查询股票业绩快报 ROE"""
    code, start_date, end_date = args
    import baostock as bs
    import pandas as pd
    bs.login()
    try:
        rs = bs.query_performance_express_report(code, start_date, end_date)
        result_list = []
        while (rs.error_code == '0') & rs.next():
            result_list.append(rs.get_row_data())

        if not result_list:
            return code, []

        result = pd.DataFrame(result_list, columns=rs.fields)
        result = result.apply(pd.to_numeric, errors='ignore')
        return code, result['performanceExpressROEWa'].tolist()
    except Exception:
        return code, []
    finally:
        bs.logout()


# ──────────────────────────────────────────────
# 主类
# ──────────────────────────────────────────────

MAX_WORKERS = 8  # 并行进程数，可根据网络状况调整（建议 4~10）


class stock_picking():
    def __init__(self):
        data = pd.read_csv(
            r"C:\\Users\nozhou\\OneDrive - Deloitte (CN)\Documents\\02 Nora's File\\stock_industry_1000.csv",
            sep=',',
            encoding="ANSI"
        )
        self.end_date = str(datetime.date.today())
        self.code = data['code'].tolist()
        self.start_date = '2021-01-01'

        # 统一登录
        self.lg = bs.login()
        if self.lg.error_code != '0':
            raise ConnectionError(f"BaoStock 登录失败: {self.lg.error_msg}")

        # ── 批量预加载股票名称（一次性查完，避免后续重复 API 请求）──
        print("----------预加载股票名称----------")
        self.code_name_map = {}
        for code in tqdm(self.code, desc="加载股票名称"):
            try:
                rs = bs.query_stock_basic(code=code)
                rows = []
                while (rs.error_code == '0') & rs.next():
                    rows.append(rs.get_row_data())
                if rows:
                    df = pd.DataFrame(rows, columns=rs.fields)
                    self.code_name_map[code] = df['code_name'].values[0]
            except Exception:
                self.code_name_map[code] = code  # fallback 用 code 本身

        # ── 预加载大盘（上证指数）数据，供 Beta 计算复用 ──
        print("----------预加载大盘数据----------")
        self.market_records = self._fetch_market_data('sh.000001')

    def _fetch_market_data(self, market_code):
        """下载大盘收盘价，返回可序列化的 list[['date','close']]"""
        rs = bs.query_history_k_data_plus(
            market_code, "date,close",
            start_date=self.start_date, end_date=self.end_date,
            frequency="d", adjustflag="3"
        )
        data_list = []
        while (rs.error_code == '0') & rs.next():
            row = rs.get_row_data()
            data_list.append({'date': row[0], 'market': row[1]})
        return data_list  # list of dict，可被 multiprocessing 序列化

    def _get_name(self, code):
        return self.code_name_map.get(code, code)

    # ── Step 1：Simple Returns 筛选 ──────────────────

    def Simple_Returns(self):
        print("----------execute Simple_Returns----------")
        args = [(code, self.start_date, self.end_date) for code in self.code]
        results = {}
        simple_code_list = []

        with ProcessPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = {executor.submit(_worker_simple_return, a): a[0] for a in args}
            for future in tqdm(as_completed(futures), total=len(futures), desc="Simple Returns"):
                code, sr = future.result()
                if sr is not None and sr > 0.3:
                    simple_code_list.append(code)
                    results[self._get_name(code)] = sr

        print(f"Simple Returns 通过: {len(simple_code_list)} 支")
        return simple_code_list

    # ── Step 2：Beta / Sharpe 筛选 ───────────────────

    def Beta_results(self, code_list):
        print("----------execute beta results----------")
        print(f"待计算: {len(code_list)} 支")

        # 将 market_records 转为子进程可用的格式（list of [date, close]）
        market_records = [[r['date'], r['market']] for r in self.market_records]

        args = [(code, self.start_date, self.end_date, market_records) for code in code_list]
        beta_results = {}
        beta_result_code = []

        with ProcessPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = {executor.submit(_worker_beta, a): a[0] for a in args}
            for future in tqdm(as_completed(futures), total=len(futures), desc="Beta"):
                code, pg_beta, sharpe = future.result()
                if sharpe is not None and sharpe > 0.12:
                    beta_result_code.append(code)
                    beta_results[self._get_name(code)] = sharpe

        print(f"Beta 通过: {len(beta_result_code)} 支")
        return beta_result_code

    # ── Step 3：换手率筛选 ───────────────────────────

    def get_turn(self, code_list):
        print("----------execute turn results----------")
        args = [(code, self.start_date, self.end_date) for code in code_list]
        turn_results = {}
        turn_results_code = []

        with ProcessPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = {executor.submit(_worker_turn, a): a[0] for a in args}
            for future in tqdm(as_completed(futures), total=len(futures), desc="换手率"):
                code, avg = future.result()
                if pd.notna(avg) and 2 < avg < 8:
                    turn_results_code.append(code)
                    turn_results[self._get_name(code)] = avg

        print("换手率>2 & <8: " + str(turn_results))
        return turn_results_code

    # ── Step 4：ROE 筛选 ─────────────────────────────

    def get_3_year_ROE(self, code_list):
        print("----------execute ROE results----------")
        roe_start = '2021-01-01'
        args = [(code, roe_start, self.end_date) for code in code_list]
        ROE_results = {}

        with ProcessPoolExecutor(max_workers=MAX_WORKERS) as executor:
            futures = {executor.submit(_worker_roe, a): a[0] for a in args}
            for future in tqdm(as_completed(futures), total=len(futures), desc="ROE"):
                code, roe_list = future.result()
                has_good_roe = any(x >= 10 for x in roe_list)
                if has_good_roe:
                    ROE_results[self._get_name(code)] = True

        print("ROE 3 year > 10%: " + str(ROE_results))
        return list(ROE_results.keys())


# ──────────────────────────────────────────────
# 入口
# ──────────────────────────────────────────────

if __name__ == '__main__':
    sp = stock_picking()
    simple_return_code = sp.Simple_Returns()
    beta_return_code = sp.Beta_results(simple_return_code)
    turn_results_code = sp.get_turn(beta_return_code)
    final_stocks = sp.get_3_year_ROE(turn_results_code)
    print("最终筛选结果: " + str(final_stocks))

    bs.logout()
