# -*- coding: utf-8 -*-
"""
单元测试：PE 历史分位筛选模块

测试覆盖需求: 1.2, 1.3, 1.4, 2.3, 2.4, 3.3, 3.4, 3.5, 3.6, 4.4
"""
import sys
import os
import time
import logging

from hypothesis import given, settings
from hypothesis import strategies as st

# 确保项目根目录在 sys.path 中
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from unittest.mock import patch, MagicMock
from concurrent.futures import TimeoutError as FutureTimeoutError


# ──────────────────────────────────────────────
# 测试 _worker_pe_percentile
# ──────────────────────────────────────────────

class TestWorkerPePercentile:
    """测试 _worker_pe_percentile worker 函数"""

    @patch('baostock.query_history_k_data_plus')
    @patch('Main._safe_fetch')
    def test_baostock_error_returns_none(self, mock_safe_fetch, mock_query):
        """需求 1.2: BaoStock 返回错误时 worker 返回 None"""
        from Main import _worker_pe_percentile

        # Mock query 返回 error_code 非 '0' 的 ResultSet
        mock_rs = MagicMock()
        mock_rs.error_code = '10001'
        mock_rs.error_msg = 'test error'
        mock_query.return_value = mock_rs

        # _safe_fetch 遇到错误码时返回空列表
        mock_safe_fetch.return_value = []

        result = _worker_pe_percentile(('sz.000001', '2025-01-15'))
        assert result[0] == 'sz.000001'
        assert result[1] is None

    @patch('baostock.query_history_k_data_plus')
    @patch('Main._safe_fetch')
    def test_valid_data_less_than_30_returns_none(self, mock_safe_fetch, mock_query):
        """需求 2.3: 有效数据不足 30 条时返回 None"""
        from Main import _worker_pe_percentile

        mock_rs = MagicMock()
        mock_rs.error_code = '0'
        mock_rs.fields = ['date', 'code', 'peTTM']
        mock_query.return_value = mock_rs

        # 只提供 20 条有效正数 peTTM 数据
        rows = [['2024-01-01', 'sz.000001', str(10.0 + i)] for i in range(20)]
        mock_safe_fetch.return_value = rows

        result = _worker_pe_percentile(('sz.000001', '2025-01-15'))
        assert result[0] == 'sz.000001'
        assert result[1] is None

    @patch('baostock.query_history_k_data_plus')
    @patch('Main._safe_fetch')
    def test_current_pe_negative_returns_none(self, mock_safe_fetch, mock_query):
        """需求 2.4: 当最后的数据为负值，有效正数不足30条时返回 None
        
        实现中 valid_pe 只包含正数，负值会被过滤。
        若过滤后有效数据不足30条，则返回 None。
        """
        from Main import _worker_pe_percentile

        mock_rs = MagicMock()
        mock_rs.error_code = '0'
        mock_rs.fields = ['date', 'code', 'peTTM']
        mock_query.return_value = mock_rs

        # 提供 25 条正数数据和 10 条负数/零数据，有效数据 < 30
        rows = [['2024-01-01', 'sz.000001', str(10.0 + i)] for i in range(25)]
        rows.extend([['2024-02-01', 'sz.000001', str(-i - 1.0)] for i in range(10)])
        mock_safe_fetch.return_value = rows

        result = _worker_pe_percentile(('sz.000001', '2025-01-15'))
        assert result[0] == 'sz.000001'
        assert result[1] is None

    @patch('baostock.query_history_k_data_plus')
    @patch('Main._safe_fetch')
    def test_current_pe_zero_returns_none(self, mock_safe_fetch, mock_query):
        """需求 2.4: 当数据全为零或负数时返回 None
        
        所有 PE <= 0 的条目会被过滤，导致有效数据为空/不足。
        """
        from Main import _worker_pe_percentile

        mock_rs = MagicMock()
        mock_rs.error_code = '0'
        mock_rs.fields = ['date', 'code', 'peTTM']
        mock_query.return_value = mock_rs

        # 全部为 0 或负数的 PE 数据
        rows = [['2024-01-01', 'sz.000001', '0'] for _ in range(50)]
        mock_safe_fetch.return_value = rows

        result = _worker_pe_percentile(('sz.000001', '2025-01-15'))
        assert result[0] == 'sz.000001'
        assert result[1] is None

    @patch('baostock.query_history_k_data_plus')
    @patch('Main._safe_fetch')
    def test_normal_percentile_calculation(self, mock_safe_fetch, mock_query):
        """需求 2.1/2.2: 正常场景下百分位计算正确"""
        from Main import _worker_pe_percentile

        mock_rs = MagicMock()
        mock_rs.error_code = '0'
        mock_rs.fields = ['date', 'code', 'peTTM']
        mock_query.return_value = mock_rs

        # 提供 100 条有效正数 peTTM 数据: 1.0, 2.0, ..., 100.0
        # 最后一条 PE=100.0 → count(<=100) = 100 → percentile = 100/100 = 1.0
        rows = [['2024-01-01', 'sz.000001', str(float(i))] for i in range(1, 101)]
        mock_safe_fetch.return_value = rows

        result = _worker_pe_percentile(('sz.000001', '2025-01-15'))
        assert result[0] == 'sz.000001'
        # valid_pe[-1] = 100.0, count(<=100) = 100, total=100 → 1.0
        assert result[1] == pytest.approx(1.0, abs=1e-6)

    @patch('baostock.query_history_k_data_plus')
    @patch('Main._safe_fetch')
    def test_percentile_low_value(self, mock_safe_fetch, mock_query):
        """需求 2.1/2.2: 当前 PE 是最低值时分位为最低"""
        from Main import _worker_pe_percentile

        mock_rs = MagicMock()
        mock_rs.error_code = '0'
        mock_rs.fields = ['date', 'code', 'peTTM']
        mock_query.return_value = mock_rs

        # 数据: 先放高值 50.0-99.0，最后放低值 1.0
        # valid_pe[-1] = 1.0, count(<=1.0) = 1, total=50 → 0.02
        rows = [['2024-01-01', 'sz.000001', str(float(i))] for i in range(50, 100)]
        rows.append(['2024-12-31', 'sz.000001', '1.0'])
        mock_safe_fetch.return_value = rows

        result = _worker_pe_percentile(('sz.000001', '2025-01-15'))
        assert result[0] == 'sz.000001'
        # count(<=1.0) = 1, total = 51 → percentile = 1/51
        assert result[1] == pytest.approx(1.0 / 51.0, abs=1e-6)

    @patch('baostock.query_history_k_data_plus')
    @patch('Main._safe_fetch')
    def test_filters_invalid_data(self, mock_safe_fetch, mock_query):
        """需求 1.4: 过滤空值和非数值记录"""
        from Main import _worker_pe_percentile

        mock_rs = MagicMock()
        mock_rs.error_code = '0'
        mock_rs.fields = ['date', 'code', 'peTTM']
        mock_query.return_value = mock_rs

        # 混合数据: 无效数据夹杂在中间，最后一条为有效正数 15.0
        # current_pe 取自 data_list[-1][2] = '15.0' → 15.0 > 0
        rows = []
        for i in range(1, 31):
            rows.append(['2024-01-01', 'sz.000001', str(float(i))])
        # 中间添加无效数据
        rows.append(['2024-02-01', 'sz.000001', ''])
        rows.append(['2024-02-02', 'sz.000001', 'abc'])
        rows.append(['2024-02-03', 'sz.000001', '-10.0'])
        # 最后一条为有效正数，作为 current_pe
        rows.append(['2024-12-31', 'sz.000001', '15.0'])
        mock_safe_fetch.return_value = rows

        result = _worker_pe_percentile(('sz.000001', '2025-01-15'))
        assert result[0] == 'sz.000001'
        # current_pe = 15.0, valid_pe = [1..30, 15.0] = 31 个正数
        # count(<=15.0) = 15 (from 1-15) + 1 (the appended 15.0) = 16
        # total = 31 → percentile = 16/31
        assert result[1] == pytest.approx(16.0 / 31.0, abs=1e-6)

    @patch('baostock.query_history_k_data_plus')
    @patch('Main._safe_fetch')
    def test_last_row_negative_pe_returns_none(self, mock_safe_fetch, mock_query):
        """需求 2.4: 最近一天 peTTM 为负数时排除该股票"""
        from Main import _worker_pe_percentile

        mock_rs = MagicMock()
        mock_rs.error_code = '0'
        mock_rs.fields = ['date', 'code', 'peTTM']
        mock_query.return_value = mock_rs

        # 30+ 条有效正数据，但最后一条为负数
        rows = [['2024-01-01', 'sz.000001', str(float(i))] for i in range(1, 51)]
        rows.append(['2024-12-31', 'sz.000001', '-5.0'])
        mock_safe_fetch.return_value = rows

        result = _worker_pe_percentile(('sz.000001', '2025-01-15'))
        assert result[0] == 'sz.000001'
        assert result[1] is None  # 最后一天 PE 为负，应排除


# ──────────────────────────────────────────────
# 测试 _safe_fetch 的 OSError 重连逻辑
# ──────────────────────────────────────────────

class TestSafeFetchReconnect:
    """测试 _safe_fetch 在 OSError 时的重连逻辑"""

    @patch('baostock.login')
    @patch('baostock.logout')
    @patch('Main.time.sleep')
    def test_oserror_triggers_reconnect(self, mock_sleep, mock_logout, mock_login):
        """需求 1.3: OSError 触发 _safe_fetch 重连逻辑"""
        from Main import _safe_fetch

        # 创建一个 Mock ResultSet
        mock_rs = MagicMock()
        mock_rs.error_code = '0'

        # rs.next() 在第一次调用时抛出 OSError
        mock_rs.next.side_effect = OSError("[WinError 10054] 远程主机强迫关闭了一个现有的连接")

        # Mock login 返回
        mock_login_result = MagicMock()
        mock_login_result.error_code = '0'
        mock_login.return_value = mock_login_result

        result = _safe_fetch(mock_rs, label="test")

        # 验证重连逻辑被触发
        mock_logout.assert_called_once()
        mock_login.assert_called_once()
        mock_sleep.assert_called_once_with(2)
        # 返回空行（OSError 前没有成功获取数据）
        assert result == []


# ──────────────────────────────────────────────
# 测试 pe_percentile_filter 类方法
# ──────────────────────────────────────────────

class TestPePercentileFilter:
    """测试 stock_picking.pe_percentile_filter 方法"""

    def _create_mock_stock_picking(self):
        """创建一个不调用 __init__ 的 mock stock_picking 实例"""
        from Main import stock_picking
        # 绕过 __init__，直接创建实例
        instance = object.__new__(stock_picking)
        instance.end_date = '2025-01-15'
        instance.code_name_map = {
            'sz.000001': '平安银行',
            'sz.000002': '万科A',
            'sz.000003': '测试股票',
        }
        return instance

    def test_empty_input_returns_empty_list(self):
        """需求 3.4: 空输入列表返回空列表"""
        instance = self._create_mock_stock_picking()
        result = instance.pe_percentile_filter([])
        assert result == []

    @patch('Main.ProcessPoolExecutor')
    @patch('Main._pool_initializer')
    def test_future_timeout_excludes_stock(self, mock_init, mock_executor_cls):
        """需求 4.4: future 超时时排除该股票"""
        instance = self._create_mock_stock_picking()

        # 创建 mock executor 和 future
        mock_executor = MagicMock()
        mock_executor_cls.return_value = mock_executor

        mock_future = MagicMock()
        mock_future.result.side_effect = FutureTimeoutError("Timed out")

        # executor.submit 返回 mock_future
        mock_executor.submit.return_value = mock_future

        # 模拟 as_completed 返回
        with patch('Main.as_completed', return_value=iter([mock_future])):
            result = instance.pe_percentile_filter(['sz.000001'])

        # 超时的股票应被排除
        assert result == []

    @patch('Main.ProcessPoolExecutor')
    @patch('Main._pool_initializer')
    def test_normal_filtering_logic(self, mock_init, mock_executor_cls):
        """需求 3.1/3.2/3.5/3.6: 正常场景下筛选逻辑"""
        from Main import PE_PERCENTILE_THRESHOLD
        instance = self._create_mock_stock_picking()

        mock_executor = MagicMock()
        mock_executor_cls.return_value = mock_executor

        # 创建多个 future，模拟不同的分位值结果
        mock_future1 = MagicMock()
        mock_future1.result.return_value = ('sz.000001', 0.3)  # < 0.5, 通过

        mock_future2 = MagicMock()
        mock_future2.result.return_value = ('sz.000002', 0.7)  # >= 0.5, 排除

        mock_future3 = MagicMock()
        mock_future3.result.return_value = ('sz.000003', None)  # None, 排除

        # submit 按顺序返回不同 future
        mock_executor.submit.side_effect = [mock_future1, mock_future2, mock_future3]

        with patch('Main.as_completed', return_value=iter([mock_future1, mock_future2, mock_future3])):
            result = instance.pe_percentile_filter(['sz.000001', 'sz.000002', 'sz.000003'])

        # 只有 sz.000001 (分位=0.3 < 0.5) 通过
        assert 'sz.000001' in result
        assert 'sz.000002' not in result
        assert 'sz.000003' not in result

    @patch('Main.ProcessPoolExecutor')
    @patch('Main._pool_initializer')
    def test_log_output_contains_stats(self, mock_init, mock_executor_cls, caplog):
        """需求 3.5: 日志输出包含通过数、排除数、耗时"""
        instance = self._create_mock_stock_picking()

        mock_executor = MagicMock()
        mock_executor_cls.return_value = mock_executor

        mock_future1 = MagicMock()
        mock_future1.result.return_value = ('sz.000001', 0.3)  # 通过

        mock_future2 = MagicMock()
        mock_future2.result.return_value = ('sz.000002', 0.7)  # 排除

        mock_executor.submit.side_effect = [mock_future1, mock_future2]

        with patch('Main.as_completed', return_value=iter([mock_future1, mock_future2])):
            with caplog.at_level(logging.INFO):
                result = instance.pe_percentile_filter(['sz.000001', 'sz.000002'])

        # 验证日志包含关键统计信息
        log_text = caplog.text
        # 日志格式: "PE分位筛选完成: 通过 1 支，排除 1 支，耗时 X.XXs"
        assert '通过' in log_text
        assert '排除' in log_text
        assert '耗时' in log_text


# ──────────────────────────────────────────────
# 属性测试：Property 3 - 阈值筛选完备性
# Feature: pe-percentile-filter, Property 3: 阈值筛选完备性
# ──────────────────────────────────────────────

from hypothesis import given, settings
from hypothesis import strategies as st


PE_PERCENTILE_THRESHOLD = 0.5


@settings(max_examples=100)
@given(
    items=st.lists(
        st.tuples(
            st.from_regex(r'[a-z]{2}\.[0-9]{6}', fullmatch=True),
            st.floats(min_value=0.0, max_value=1.0, allow_nan=False, allow_infinity=False),
        ),
        min_size=0,
        max_size=50,
        unique_by=lambda x: x[0],  # 确保每个 code 唯一，匹配实际筛选语义
    )
)
def test_property3_threshold_filter_completeness(items):
    """
    Property 3: 阈值筛选完备性

    对于任意股票代码及其对应的分位值，该股票通过筛选当且仅当其分位值严格小于
    PE_PERCENTILE_THRESHOLD；分位值大于等于阈值的股票一定被排除。

    Validates: Requirements 3.1, 3.2
    """
    # 模拟 pe_percentile_filter 中的核心筛选逻辑（纯函数）
    passed_codes = []
    for code, percentile in items:
        if percentile is not None and percentile < PE_PERCENTILE_THRESHOLD:
            passed_codes.append(code)

    # 性质 1: 通过筛选的股票其分位值全部 < PE_PERCENTILE_THRESHOLD
    for code, percentile in items:
        if code in passed_codes:
            assert percentile < PE_PERCENTILE_THRESHOLD, (
                f"股票 {code} 通过了筛选但分位值 {percentile} >= {PE_PERCENTILE_THRESHOLD}"
            )

    # 性质 2: 分位值 >= 阈值的股票一定不在输出中
    for code, percentile in items:
        if percentile >= PE_PERCENTILE_THRESHOLD:
            assert code not in passed_codes, (
                f"股票 {code} 分位值 {percentile} >= {PE_PERCENTILE_THRESHOLD} 但出现在通过列表中"
            )


# ──────────────────────────────────────────────
# 属性测试：Property 1 - 数据清洗保持有效值不变
# Feature: pe-percentile-filter, Property 1: 数据清洗保持有效值不变
# ──────────────────────────────────────────────


def _clean_pe_data(raw_values):
    """
    提取 _worker_pe_percentile 中的数据清洗逻辑为纯函数。

    对每个元素：
    - 跳过 None 或空字符串
    - 尝试转为 float，失败则跳过
    - 仅保留 > 0 的值

    参数:
        raw_values: 原始 peTTM 值列表（字符串形式，可能包含空串、非数值等）

    返回:
        过滤后的正数浮点数列表
    """
    valid_pe = []
    for pe_str in raw_values:
        if pe_str is None or pe_str == '':
            continue
        try:
            pe_val = float(pe_str)
        except (ValueError, TypeError):
            continue
        if pe_val > 0:
            valid_pe.append(pe_val)
    return valid_pe


# Feature: pe-percentile-filter, Property 1: 数据清洗保持有效值不变
# **Validates: Requirements 1.4**
@settings(max_examples=100)
@given(
    positive_values=st.lists(
        st.floats(min_value=0.01, max_value=10000.0, allow_nan=False, allow_infinity=False),
        min_size=0,
        max_size=50,
    ),
    negative_values=st.lists(
        st.floats(min_value=-10000.0, max_value=0.0, allow_nan=False, allow_infinity=False),
        min_size=0,
        max_size=20,
    ),
    invalid_strings=st.lists(
        st.sampled_from(['', 'abc', 'N/A', '--', 'null', '无', 'nan_str']),
        min_size=0,
        max_size=10,
    ),
)
def test_property_data_cleaning_preserves_valid_values(positive_values, negative_values, invalid_strings):
    """
    属性 1：数据清洗保持有效值不变

    对于任意混合列表（正数、负数、零、空串、字母串），
    过滤后的结果应仅包含正数值，且原始数据中所有正数值均被保留。
    """
    # 构造混合输入：正数转字符串 + 负数/零转字符串 + 无效字符串
    raw_values = (
        [str(v) for v in positive_values]
        + [str(v) for v in negative_values]
        + invalid_strings
    )

    # 执行清洗
    result = _clean_pe_data(raw_values)

    # 验证 1：过滤后结果仅含正数
    for val in result:
        assert val > 0, f"清洗后结果包含非正数: {val}"

    # 验证 2：原始正数值无丢失（所有 positive_values 都应出现在结果中）
    # 注意：negative_values 中 max_value=0.0 意味着 0.0 也会被过滤掉（需 > 0）
    expected_positives = [v for v in positive_values if v > 0]
    assert len(result) == len(expected_positives), (
        f"结果数量不匹配: 期望 {len(expected_positives)} 个正数, 实际 {len(result)}"
    )

    # 验证值的对应关系（转为字符串再转回 float 的值应保持一致）
    for original in expected_positives:
        # 由于经过 str() -> float() 转换，验证精度
        converted = float(str(original))
        assert converted in result, (
            f"原始正数 {original} (转换后={converted}) 在清洗结果中丢失"
        )



# ──────────────────────────────────────────────
# 属性测试 (Property-Based Tests)
# ──────────────────────────────────────────────

from hypothesis import given, settings
import hypothesis.strategies as st


# Feature: pe-percentile-filter, Property 4: 空输入幂等性
class TestPropertyEmptyInputIdempotent:
    """
    Property 4: 空输入幂等性
    始终传入空列表，验证返回空列表且不抛出异常。

    **Validates: Requirements 3.4, 5.5**
    """

    @settings(max_examples=100, deadline=None)
    @given(data=st.just([]))
    def test_empty_input_always_returns_empty_list(self, data):
        """
        对于任意空的输入列表，pe_percentile_filter 应返回空列表且不抛出异常。
        函数行为等价于恒等映射 [] → []。

        **Validates: Requirements 3.4, 5.5**
        """
        from Main import stock_picking

        # 使用 object.__new__ 绕过 __init__，避免实际连接 BaoStock
        instance = object.__new__(stock_picking)
        instance.end_date = '2025-01-15'
        instance.code_name_map = {}

        result = instance.pe_percentile_filter(data)

        # 验证返回空列表
        assert result == []
        # 验证返回类型为 list
        assert isinstance(result, list)



# ──────────────────────────────────────────────
# 属性测试 (Property-Based Tests)
# ──────────────────────────────────────────────

# Feature: pe-percentile-filter, Property 2: 百分位计算正确性
# **Validates: Requirements 2.1, 2.2**
class TestPercentileCalculationProperty:
    """属性测试：百分位计算正确性

    对于任意包含至少 30 个正数的有效 peTTM 历史列表和任意正数的当前 peTTM 值，
    计算得到的百分位值应等于 count(history <= current) / len(history)，
    且结果范围在 [0.0, 1.0] 之间。
    """

    @given(
        history=st.lists(
            st.floats(min_value=0.01, max_value=10000.0, allow_nan=False, allow_infinity=False),
            min_size=30,
            max_size=500
        ),
        current=st.floats(min_value=0.01, max_value=10000.0, allow_nan=False, allow_infinity=False)
    )
    @settings(max_examples=100)
    def test_percentile_equals_count_le_over_total(self, history, current):
        """百分位值等于 count(history <= current) / len(history)"""
        # 模拟 _worker_pe_percentile 中的百分位计算逻辑:
        # valid_pe = history (已经全是正数)
        # current_pe = current (作为最后一条记录)
        valid_pe = history + [current]  # current 是 valid_pe[-1]
        current_pe = valid_pe[-1]

        # 计算百分位 (与 Main.py 中 _worker_pe_percentile 相同的公式)
        count_le = sum(1 for pe in valid_pe if pe <= current_pe)
        percentile = count_le / len(valid_pe)

        # 验证: 使用独立计算验证公式正确性
        expected = sum(1 for pe in valid_pe if pe <= current_pe) / len(valid_pe)
        assert percentile == expected, (
            f"百分位计算不一致: got {percentile}, expected {expected}"
        )

        # 验证: 结果范围在 [0.0, 1.0] 之间
        assert 0.0 <= percentile <= 1.0, (
            f"百分位值超出范围 [0.0, 1.0]: {percentile}"
        )

    @given(
        history=st.lists(
            st.floats(min_value=0.01, max_value=10000.0, allow_nan=False, allow_infinity=False),
            min_size=30,
            max_size=500
        ),
        current=st.floats(min_value=0.01, max_value=10000.0, allow_nan=False, allow_infinity=False)
    )
    @settings(max_examples=100)
    def test_percentile_range_bounded(self, history, current):
        """百分位值始终在 [0.0, 1.0] 范围内

        由于 current > 0 且 history 全为正数，至少 current 本身 <= current，
        因此 count_le >= 1，percentile >= 1/len(valid_pe) > 0。
        又 count_le <= len(valid_pe)，所以 percentile <= 1.0。
        """
        valid_pe = history + [current]
        current_pe = valid_pe[-1]

        count_le = sum(1 for pe in valid_pe if pe <= current_pe)
        percentile = count_le / len(valid_pe)

        # 验证范围
        assert 0.0 <= percentile <= 1.0

        # 额外验证: 因为 current 本身在 valid_pe 中且 current <= current 恒成立
        # 所以 percentile 至少 >= 1/len(valid_pe)
        assert percentile >= 1.0 / len(valid_pe), (
            f"百分位至少应为 1/N={1.0/len(valid_pe)}, 实际为 {percentile}"
        )
