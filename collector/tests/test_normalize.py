import pandas as pd

from collector.run import normalize_frame


def test_normalize_english_ohlc():
    frame = pd.DataFrame({
        "date": ["2026-12-03", "2026-12-04"],
        "open": [100, 101],
        "high": [103, 104],
        "low": [99, 100],
        "close": [102, 103],
        "volume": [1000, 1200],
    })
    instrument = {
        "symbol": "TEST",
        "currency": "USD",
        "source": "Test source",
        "_start_date": "20260101",
    }
    rows = normalize_frame(frame, instrument)
    assert len(rows) == 2
    assert rows[-1]["close"] == 103.0
    assert round(rows[-1]["change_pct"], 4) == round((103 / 102 - 1) * 100, 4)


def test_normalize_chinese_fund_nav():
    frame = pd.DataFrame({
        "净值日期": ["2026-12-03", "2026-12-04"],
        "单位净值": [1.25, 1.27],
        "日增长率": [0.5, 1.6],
    })
    instrument = {
        "symbol": "FUNDTEST",
        "currency": "CNY",
        "source": "Test NAV source",
        "price_kind": "unit_nav",
        "_start_date": "20260101",
    }
    rows = normalize_frame(frame, instrument)
    assert len(rows) == 2
    assert rows[-1]["close"] == 1.27
    assert rows[-1]["open"] is None
    assert rows[-1]["price_kind"] == "unit_nav"
