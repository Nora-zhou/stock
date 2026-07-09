# -*- coding: utf-8 -*-
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

import baostock as bs
import pandas as pd
import datetime
import numpy as np
import logging
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from tqdm import tqdm

# ──────────────────────────────────────────────
# 日志配置：同时输出到控制台和文件
# ──────────────────────────────────────────────

LOG_FILE = os.path.join(os.path.dirname(__file__), 'run.log')

logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s [%(levelname)s] %(processName)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE, encoding='utf-8', mode='w'),
        logging.StreamHandler(sys.stdout),
    ]
)
logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────
# 进程池初始化：每个子进程启动时登录一次，退出时登出一次
# ──────────────────────────────────────────────

def _pool_initializer():
    """进程池 worker 启动时调用一次，登录 BaoStock"""
    import baostock as bs
    import logging
    log = logging.getLogger(__name__)
    result = bs.login()
    if result.error_code == '0':
        log.debug(f"子进程登录成功 (pid={os.getpid()})")
    else:
        log.error(f"子进程登录失败: {result.error_msg} (pid={os.getpid()})")


# ──────────────────────────────────────────────
# 工具函数：带超时保护的 next() 迭代
# ──────────────────────────────────────────────

def _safe_fetch(rs, label=""):
    """安全迭代 BaoStock ResultSet，返回所有行数据"""
    rows = []
    if rs.error_code != '0':
        logging.getLogger(__name__).warning(
            f"[{label}] 查询失败 error_code={rs.error_code} msg={rs.error_msg}"
        )
        return rows
    try:
        while rs.next():
            rows.append(rs.get_row_data())
    except OSError as e:
        # WinError 10054: 服务器强制关闭连接，重新登录
        log = logging.getLogger(__name__)
        log.error(f"[{label}] socket 连接被服务器关闭: {e}，尝试重新登录...")
        try:
            import baostock as bs
            bs.logout()
            time.sleep(2)
            result = bs.login()
            log.info(f"[{label}] 重新登录: error_code={result.error_code}")
        except Exception as re:
            log.error(f"[{label}] 重新登录失败: {re}")
    except Exception as e:
        logging.getLogger(__name__).error(f"[{label}] rs.next() 异常: {e}")
    return rows


# ──────────────────────────────────────────────
# 子进程工作函数
# ──────────────────────────────────────────────

def _worker_fetch_name(code):
    """子进程：查询单只股票名称"""
    import baostock as bs
    import pandas as pd
    log = logging.getLogger(__name__)
    try:
        t0 = time.time()
        rs = bs.query_stock_basic(code=code)
        rows = _safe_fetch(rs, label=f"fetch_name/{code}")
        elapsed = time.time() - t0
        log.debug(f"[fetch_name] {code} 耗时={elapsed:.2f}s 行数={len(rows)}")
        if rows:
            df = pd.DataFrame(rows, columns=rs.fields)
            return code, df['code_name'].values[0]
        return code, code
    except Exception as e:
        log.error(f"[fetch_name] {code} 异常: {e}")
        return code, code


def _worker_simple_return(args):
    """子进程：计算单只股票年化简单回报率"""
    code, start_date, end_date = args
    import baostock as bs
    import pandas as pd
    log = logging.getLogger(__name__)
    try:
        t0 = time.time()
        rs = bs.query_history_k_data_plus(
            code, "date,close",
            start_date=start_date, end_date=end_date,
            frequency="d", adjustflag="3"
        )
        data_list = _safe_fetch(rs, label=f"simple_return/{code}")
        elapsed = time.time() - t0
        log.debug(f"[simple_return] {code} 耗时={elapsed:.2f}s 行数={len(data_list)}")

        if not data_list:
            return code, None

        result = pd.DataFrame(data_list, columns=rs.fields)
        result.set_index('date', inplace=True)
        result = result.apply(pd.to_numeric, errors='coerce')
        simple_return = (result / result.shift(1)) - 1
        avg_returns_a = simple_return['close'].mean() * 250
        if pd.isna(avg_returns_a):
            log.warning(f"[simple_return] {code} avg_returns_a 为 NaN，跳过")
            return code, None
        return code, round(avg_returns_a, 5)
    except Exception as e:
        log.error(f"[simple_return] {code} 异常: {e}")
        return code, None


def _worker_beta(args):
    """子进程：计算单只股票的 Beta 和 Sharpe"""
    code, start_date, end_date, market_records = args
    import baostock as bs
    import pandas as pd
    import numpy as np
    log = logging.getLogger(__name__)
    try:
        t0 = time.time()
        rs = bs.query_history_k_data_plus(
            code, "date,close",
            start_date=start_date, end_date=end_date,
            frequency="d", adjustflag="3"
        )
        stock_list = _safe_fetch(rs, label=f"beta/{code}")
        elapsed = time.time() - t0
        log.debug(f"[beta] {code} 耗时={elapsed:.2f}s 行数={len(stock_list)}")

        if not stock_list:
            return code, None, None

        stock_df = pd.DataFrame(stock_list, columns=['date', 'close'])
        stock_df.rename(columns={'close': 'stock'}, inplace=True)
        market_df = pd.DataFrame(market_records, columns=['date', 'market'])

        merged = market_df.merge(stock_df, on='date', how='inner')
        if merged.empty:
            log.warning(f"[beta] {code} merge 后为空，跳过")
            return code, None, None

        merged.set_index('date', inplace=True)
        merged = merged.apply(pd.to_numeric, errors='coerce').dropna()
        sec_returns = np.log(merged / merged.shift(1)).dropna()
        cov = sec_returns.cov() * 250
        cov_with_market = cov.iloc[0, 1]
        market_var = sec_returns['market'].var() * 250

        if market_var == 0:
            log.warning(f"[beta] {code} market_var=0，跳过")
            return code, None, None

        pg_beta = cov_with_market / market_var
        pg_er = 0.027 + pg_beta * 0.05
        stock_std = sec_returns['stock'].std() * (250 ** 0.5)

        if stock_std == 0:
            log.warning(f"[beta] {code} stock_std=0，跳过 Sharpe")
            return code, pg_beta, None

        excess_return = pg_er - 0.027
        sharpe = excess_return / stock_std
        log.debug(f"[beta] {code} beta={pg_beta:.4f} sharpe={sharpe:.4f}")
        return code, pg_beta, sharpe
    except Exception as e:
        log.error(f"[beta] {code} 异常: {e}")
        return code, None, None


def _worker_turn(args):
    """子进程：计算单只股票的平均换手率"""
    code, start_date, end_date = args
    import baostock as bs
    import pandas as pd
    log = logging.getLogger(__name__)
    try:
        t0 = time.time()
        rs = bs.query_history_k_data_plus(
            code, "date,code,turn",
            start_date=start_date, end_date=end_date,
            frequency="d", adjustflag="3"
        )
        data_list = _safe_fetch(rs, label=f"turn/{code}")
        elapsed = time.time() - t0
        log.debug(f"[turn] {code} 耗时={elapsed:.2f}s 行数={len(data_list)}")

        if not data_list:
            return code, float('nan')

        result = pd.DataFrame(data_list, columns=rs.fields)
        for col in result.columns:
            if col != 'date':
                result[col] = pd.to_numeric(result[col], errors='coerce')
        return code, result['turn'].mean()
    except Exception as e:
        log.error(f"[turn] {code} 异常: {e}")
        return code, float('nan')


def _worker_roe(args):
    """子进程：查询股票业绩快报 ROE"""
    code, start_date, end_date = args
    import baostock as bs
    import pandas as pd
    log = logging.getLogger(__name__)
    try:
        t0 = time.time()
        rs = bs.query_performance_express_report(code, start_date, end_date)
        result_list = _safe_fetch(rs, label=f"roe/{code}")
        elapsed = time.time() - t0
        log.debug(f"[roe] {code} 耗时={elapsed:.2f}s 行数={len(result_list)}")

        if not result_list:
            return code, []

        result = pd.DataFrame(result_list, columns=rs.fields)
        result = result.apply(pd.to_numeric, errors='coerce')  # 'ignore' 在新版 pandas 已弃用
        roe_col = 'performanceExpressROEWa'
        if roe_col not in result.columns:
            log.warning(f"[roe] {code} 缺少列 {roe_col}，跳过")
            return code, []
        return code, result[roe_col].dropna().tolist()
    except Exception as e:
        log.error(f"[roe] {code} 异常: {e}")
        return code, []


def _worker_pe_percentile(args):
    """子进程：计算单只股票的 PE 历史分位值"""
    code, end_date = args
    import baostock as bs
    import pandas as pd
    import datetime
    log = logging.getLogger(__name__)
    try:
        t0 = time.time()
        # 计算回溯起始日期（安全处理闰年 2月29日）
        end_dt = datetime.datetime.strptime(end_date, '%Y-%m-%d')
        target_year = end_dt.year - PE_LOOKBACK_YEARS
        try:
            start_dt = end_dt.replace(year=target_year)
        except ValueError:
            # 闰年2月29日往前推到非闰年时，回退到2月28日
            start_dt = end_dt.replace(year=target_year, day=28)
        start_date = start_dt.strftime('%Y-%m-%d')

        rs = bs.query_history_k_data_plus(
            code, "date,code,peTTM",
            start_date=start_date, end_date=end_date,
            frequency="d", adjustflag="3"
        )
        data_list = _safe_fetch(rs, label=f"pe_percentile/{code}")
        elapsed = time.time() - t0
        log.debug(f"[pe_percentile] {code} 耗时={elapsed:.2f}s 行数={len(data_list)}")

        if not data_list:
            return code, None

        # 先检查最近一天的原始 peTTM（排除亏损公司）
        last_pe_str = data_list[-1][2]
        try:
            current_pe = float(last_pe_str) if last_pe_str else 0.0
        except (ValueError, TypeError):
            current_pe = 0.0
        if current_pe <= 0:
            log.info(f"[pe_percentile] {code} 当前PE<=0({current_pe})，排除")
            return code, None

        # 过滤空值和非数值，仅保留正数 peTTM 用于构建历史分布
        valid_pe = []
        for row in data_list:
            pe_str = row[2]  # peTTM 是第三个字段
            if pe_str is None or pe_str == '':
                continue
            try:
                pe_val = float(pe_str)
            except (ValueError, TypeError):
                continue
            if pe_val > 0:
                valid_pe.append(pe_val)

        # 有效数据不足 30 条
        if len(valid_pe) < 30:
            log.info(f"[pe_percentile] {code} 有效数据不足({len(valid_pe)}条)，排除")
            return code, None

        # 计算百分位：count(history <= current) / len(history)
        count_le = sum(1 for pe in valid_pe if pe <= current_pe)
        percentile = count_le / len(valid_pe)

        log.debug(f"[pe_percentile] {code} 当前PE={current_pe:.2f} 分位={percentile:.4f}")
        return code, percentile
    except Exception as e:
        log.error(f"[pe_percentile] {code} 异常: {e}")
        return code, None


def _worker_stop_loss(args):
    """子进程：计算单只股票的止盈止损"""
    code, end_date = args
    import sys, os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'technical'))
    log = logging.getLogger(__name__)
    try:
        t0 = time.time()
        from stop_loss_strategy import calculate_stop_loss
        result = calculate_stop_loss(code, cost_price=None)
        elapsed = time.time() - t0
        log.debug(f"[stop_loss] {code} 耗时={elapsed:.2f}s")
        return code, result
    except Exception as e:
        log.error(f"[stop_loss] {code} 异常: {e}")
        return code, None


# ──────────────────────────────────────────────
# 主类
# ──────────────────────────────────────────────

MAX_WORKERS = 4  # 并行进程数，过高会触发 BaoStock 服务器连接限制(WinError 10054)
PE_LOOKBACK_YEARS = 3          # PE 历史回溯年数
PE_PERCENTILE_THRESHOLD = 0.5  # 分位阈值，低于此值视为低估


class stock_picking():
    def __init__(self):
        logger.info("========== 初始化开始 ==========")

        logger.info("读取股票列表 CSV...")
        data = pd.read_csv(
            r"C:\\Users\nozhou\\OneDrive - Deloitte (CN)\Documents\\02 Nora's File\\stock_industry_1000.csv",
            sep=',',
            encoding="ANSI"
        )
        self.end_date = str(datetime.date.today())
        self.code = data['code'].tolist()
        self.start_date = '2025-01-01'
        logger.info(f"共加载 {len(self.code)} 支股票，日期范围: {self.start_date} ~ {self.end_date}")

        logger.info("主进程登录 BaoStock...")
        self.lg = bs.login()
        logger.info(f"登录结果: error_code={self.lg.error_code} msg={self.lg.error_msg}")
        if self.lg.error_code != '0':
            raise ConnectionError(f"BaoStock 登录失败: {self.lg.error_msg}")

        logger.info("---------- 预加载大盘数据 ----------")
        t0 = time.time()
        self.market_records = self._fetch_market_data('sh.000001')
        logger.info(f"大盘数据加载完成，共 {len(self.market_records)} 条，耗时 {time.time()-t0:.2f}s")

        logger.info("---------- 预加载股票名称（并行）----------")
        self.code_name_map = {}
        t0 = time.time()
        executor = ProcessPoolExecutor(max_workers=MAX_WORKERS, initializer=_pool_initializer)
        try:
            futures = {executor.submit(_worker_fetch_name, code): code for code in self.code}
            for future in tqdm(as_completed(futures), total=len(self.code), desc="加载股票名称"):
                code = futures[future]
                try:
                    code, name = future.result(timeout=30)
                    self.code_name_map[code] = name
                except Exception as e:
                    logger.error(f"[fetch_name] {code} future 超时或异常: {e}")
                    self.code_name_map[code] = code
        finally:
            executor.shutdown(wait=False)
        logger.info(f"股票名称加载完成，共 {len(self.code_name_map)} 支，耗时 {time.time()-t0:.2f}s")
        logger.info("========== 初始化完成 ==========")

    def _fetch_market_data(self, market_code, retries=3):
        """下载大盘收盘价。
        
        BaoStock 的 SocketUtil 是单例无锁，只能在主线程使用。
        通过 socket.settimeout() 防止永久阻塞，超时或网络错误后重新 login 重建连接。
        """
        import baostock.common.context as bsctx

        def _set_timeout(t):
            if hasattr(bsctx, 'default_socket') and bsctx.default_socket is not None:
                try:
                    bsctx.default_socket.settimeout(t)
                except Exception:
                    pass

        def _reconnect():
            logger.info("重新建立 BaoStock 连接...")
            try:
                bs.logout()
            except Exception:
                pass
            time.sleep(2)
            result = bs.login()
            logger.info(f"重新登录: error_code={result.error_code} msg={result.error_msg}")
            return result.error_code == '0'

        for attempt in range(1, retries + 1):
            logger.info(f"大盘数据查询 第{attempt}/{retries}次尝试...")
            try:
                _set_timeout(30)
                rs = bs.query_history_k_data_plus(
                    market_code, "date,close",
                    start_date=self.start_date, end_date=self.end_date,
                    frequency="d", adjustflag="3"
                )
                _set_timeout(None)  # 恢复阻塞模式

                logger.debug(f"大盘查询返回: error_code={rs.error_code} msg={rs.error_msg}")

                # 网络错误或查询失败 → 重建连接后重试
                if rs.error_code != '0':
                    logger.error(f"大盘查询失败 error_code={rs.error_code}，重建连接后重试...")
                    _reconnect()
                    continue

                rows = _safe_fetch(rs, label=f"market/{market_code}")
                logger.debug(f"大盘数据行数: {len(rows)}")

                if rows:
                    result = [{'date': r[0], 'market': r[1]} for r in rows]
                    logger.info(f"大盘数据查询成功，共 {len(result)} 条")
                    return result
                else:
                    logger.warning("大盘数据返回空，重建连接后重试...")
                    _reconnect()

            except OSError as e:
                _set_timeout(None)
                logger.error(f"大盘数据 socket 异常: {e}，重建连接后重试...")
                _reconnect()
            except Exception as e:
                _set_timeout(None)
                logger.error(f"大盘数据查询异常: {e}，重试...")
                time.sleep(2)

        raise RuntimeError(f"大盘数据查询失败，已重试 {retries} 次")

    def _get_name(self, code):
        return self.code_name_map.get(code, code)

    # ── Step 1：Simple Returns ──────────────────

    def Simple_Returns(self):
        logger.info("========== Step 1: Simple Returns ==========")
        args = [(code, self.start_date, self.end_date) for code in self.code]
        results = {}
        simple_code_list = []
        t0 = time.time()

        executor = ProcessPoolExecutor(max_workers=MAX_WORKERS, initializer=_pool_initializer)
        try:
            futures = {executor.submit(_worker_simple_return, a): a[0] for a in args}
            for future in tqdm(as_completed(futures), total=len(futures), desc="Simple Returns"):
                code = futures[future]
                try:
                    code, sr = future.result(timeout=60)
                    if sr is not None and sr > 0.3:
                        simple_code_list.append(code)
                        results[self._get_name(code)] = sr
                except Exception as e:
                    logger.error(f"[simple_return] {code} future 超时或异常: {e}")
        finally:
            executor.shutdown(wait=False)

        logger.info(f"Simple Returns 通过: {len(simple_code_list)} 支，耗时 {time.time()-t0:.2f}s")
        return simple_code_list

    # ── Step 2：Beta / Sharpe ───────────────────

    def Beta_results(self, code_list):
        logger.info(f"========== Step 2: Beta (待计算 {len(code_list)} 支) ==========")
        market_records = [[r['date'], r['market']] for r in self.market_records]
        args = [(code, self.start_date, self.end_date, market_records) for code in code_list]
        beta_results = {}
        beta_result_code = []
        t0 = time.time()

        executor = ProcessPoolExecutor(max_workers=MAX_WORKERS, initializer=_pool_initializer)
        try:
            futures = {executor.submit(_worker_beta, a): a[0] for a in args}
            for future in tqdm(as_completed(futures), total=len(futures), desc="Beta"):
                code = futures[future]
                try:
                    code, pg_beta, sharpe = future.result(timeout=60)
                    if sharpe is not None and sharpe > 0.12:
                        beta_result_code.append(code)
                        beta_results[self._get_name(code)] = sharpe
                except Exception as e:
                    logger.error(f"[beta] {code} future 超时或异常: {e}")
        finally:
            executor.shutdown(wait=False)

        logger.info(f"Beta 通过: {len(beta_result_code)} 支，耗时 {time.time()-t0:.2f}s")
        return beta_result_code

    # ── Step 3：换手率 ───────────────────────────

    def get_turn(self, code_list):
        logger.info(f"========== Step 3: 换手率 (待计算 {len(code_list)} 支) ==========")
        args = [(code, self.start_date, self.end_date) for code in code_list]
        turn_results = {}
        turn_results_code = []
        t0 = time.time()

        executor = ProcessPoolExecutor(max_workers=MAX_WORKERS, initializer=_pool_initializer)
        try:
            futures = {executor.submit(_worker_turn, a): a[0] for a in args}
            for future in tqdm(as_completed(futures), total=len(futures), desc="换手率"):
                code = futures[future]
                try:
                    code, avg = future.result(timeout=60)
                    if pd.notna(avg) and 2 < avg < 8:
                        turn_results_code.append(code)
                        turn_results[self._get_name(code)] = avg
                except Exception as e:
                    logger.error(f"[turn] {code} future 超时或异常: {e}")
        finally:
            executor.shutdown(wait=False)

        logger.info(f"换手率通过: {len(turn_results_code)} 支，耗时 {time.time()-t0:.2f}s")
        logger.info(f"换手率详情: {turn_results}")
        return turn_results_code

    # ── Step 4：ROE ─────────────────────────────

    def get_3_year_ROE(self, code_list):
        logger.info(f"========== Step 4: ROE (待计算 {len(code_list)} 支) ==========")
        roe_start = '2021-01-01'
        args = [(code, roe_start, self.end_date) for code in code_list]
        ROE_results = {}
        passed_codes = []
        t0 = time.time()

        executor = ProcessPoolExecutor(max_workers=MAX_WORKERS, initializer=_pool_initializer)
        try:
            futures = {executor.submit(_worker_roe, a): a[0] for a in args}
            for future in tqdm(as_completed(futures), total=len(futures), desc="ROE"):
                code = futures[future]
                try:
                    code, roe_list = future.result(timeout=60)
                    has_good_roe = any(x >= 10 for x in roe_list)
                    if has_good_roe:
                        passed_codes.append(code)
                        ROE_results[self._get_name(code)] = True
                except Exception as e:
                    logger.error(f"[roe] {code} future 超时或异常: {e}")
        finally:
            executor.shutdown(wait=False)

        logger.info(f"ROE 通过: {len(passed_codes)} 支，耗时 {time.time()-t0:.2f}s")
        logger.info(f"ROE 详情: {ROE_results}")
        return passed_codes

    # ── Step 5：PE 历史分位筛选 ─────────────────

    def pe_percentile_filter(self, code_list: list) -> list:
        logger.info(f"========== Step 5: PE分位筛选 (待计算 {len(code_list)} 支) ==========")
        if not code_list:
            logger.info("输入列表为空，跳过PE分位筛选")
            return []

        args = [(code, self.end_date) for code in code_list]
        passed_codes = []
        passed_details = {}
        excluded_count = 0
        t0 = time.time()

        executor = ProcessPoolExecutor(max_workers=MAX_WORKERS, initializer=_pool_initializer)
        try:
            futures = {executor.submit(_worker_pe_percentile, a): a[0] for a in args}
            for future in tqdm(as_completed(futures), total=len(code_list), desc="PE分位"):
                code = futures[future]
                try:
                    code, percentile = future.result(timeout=60)
                    if percentile is not None and percentile < PE_PERCENTILE_THRESHOLD:
                        passed_codes.append(code)
                        passed_details[self._get_name(code)] = round(percentile, 4)
                    else:
                        excluded_count += 1
                        if percentile is None:
                            logger.info(f"[pe_percentile] {code}({self._get_name(code)}) 无法计算分位值，排除")
                        else:
                            logger.info(f"[pe_percentile] {code}({self._get_name(code)}) 分位={percentile:.4f} >= {PE_PERCENTILE_THRESHOLD}，排除")
                except Exception as e:
                    excluded_count += 1
                    logger.error(f"[pe_percentile] {code} future 超时或异常: {e}")
        finally:
            executor.shutdown(wait=False)

        elapsed = time.time() - t0
        logger.info(f"PE分位筛选完成: 通过 {len(passed_codes)} 支，排除 {excluded_count} 支，耗时 {elapsed:.2f}s")
        logger.info(f"PE分位详情: {passed_details}")
        return passed_codes

    # ── Step 6：止盈止损 ────────────────────────

    def stop_loss_analysis(self, code_list: list) -> list:
        logger.info(f"========== Step 6: 止盈止损 (待计算 {len(code_list)} 支) ==========")
        if not code_list:
            logger.info("输入列表为空，跳过止盈止损计算")
            return []

        args = [(code, self.end_date) for code in code_list]
        results = []
        t0 = time.time()

        executor = ProcessPoolExecutor(max_workers=MAX_WORKERS, initializer=_pool_initializer)
        try:
            futures = {executor.submit(_worker_stop_loss, a): a[0] for a in args}
            for future in tqdm(as_completed(futures), total=len(code_list), desc="止盈止损"):
                code = futures[future]
                try:
                    code, result = future.result(timeout=60)
                    if result is not None:
                        # 用主进程的 code_name_map 覆盖名称
                        result['name'] = self._get_name(code)
                        results.append(result)
                    else:
                        logger.info(f"[stop_loss] {code}({self._get_name(code)}) 数据不足，跳过")
                except Exception as e:
                    logger.error(f"[stop_loss] {code} future 超时或异常: {e}")
        finally:
            executor.shutdown(wait=False)

        elapsed = time.time() - t0
        logger.info(f"止盈止损计算完成: {len(results)} 支，耗时 {elapsed:.2f}s")

        # 打印表格
        if results:
            print("\n========== 止盈止损建议 ==========")
            print(f"{'股票':<10} {'参考价':>8} {'止损':>8} {'止盈':>8} {'风险收益比':>10}")
            print("─" * 50)
            for r in sorted(results, key=lambda x: x['risk_reward'], reverse=True):
                if r['risk_reward'] == 0:
                    rr_str = "需人工判断"
                else:
                    rr_str = f"1:{r['risk_reward']:.2f}"
                print(f"{r['name']:<10} {r['ref_price']:>8.2f} {r['stop_loss']:>8.2f} {r['take_profit']:>8.2f} {rr_str:>10}")
            print("─" * 50)
            print()

        return results


# ──────────────────────────────────────────────
# 入口
# ──────────────────────────────────────────────

if __name__ == '__main__':
    logger.info("==================== 程序启动 ====================")
    sp = stock_picking()
    try:
        simple_return_code = sp.Simple_Returns()
        beta_return_code = sp.Beta_results(simple_return_code)
        turn_results_code = sp.get_turn(beta_return_code)
        final_codes = sp.get_3_year_ROE(turn_results_code)
        pe_codes = sp.pe_percentile_filter(final_codes)

        final_display = {sp._get_name(code): code for code in pe_codes}
        logger.info(f"最终筛选结果 ({len(pe_codes)} 支): {final_display}")
        print("最终筛选结果: " + str(final_display))

        # Step 6: 对筛选通过的股票计算止盈止损
        sp.stop_loss_analysis(pe_codes)
    except Exception as e:
        logger.exception(f"运行出错: {e}")
        raise
    finally:
        bs.logout()
        logger.info("==================== 程序结束 ====================")
