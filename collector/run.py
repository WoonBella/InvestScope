#!/usr/bin/env python3
"""Low-frequency public daily market data collector for InvestScope."""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import akshare as ak
import pandas as pd
from supabase import Client, create_client

CONFIG_PATH = Path(__file__).with_name("instruments.json")
DEFAULT_START_DATE = os.getenv("HISTORY_START_DATE", "20160101")
LOOKBACK_OVERLAP_DAYS = int(os.getenv("LOOKBACK_OVERLAP_DAYS", "10"))
REQUEST_PAUSE_SECONDS = float(os.getenv("REQUEST_PAUSE_SECONDS", "1.5"))
MAX_STALE_DAYS = int(os.getenv("MAX_STALE_DAYS", "14"))

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger("investscope.collector")


def load_local_instruments() -> list[dict[str, Any]]:
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def get_supabase() -> Client | None:
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        return None
    return create_client(url, key)


def load_instruments(client: Client | None) -> list[dict[str, Any]]:
    if client is None:
        return [item for item in load_local_instruments() if item.get("enabled", True)]
    response = (
        client.table("instruments")
        .select("*")
        .eq("enabled", True)
        .order("symbol")
        .execute()
    )
    rows = response.data or []
    if rows:
        return rows
    log.warning("Supabase instruments table is empty; using collector/instruments.json")
    return [item for item in load_local_instruments() if item.get("enabled", True)]


def latest_saved_date(client: Client | None, symbol: str) -> date | None:
    if client is None:
        return None
    response = (
        client.table("market_prices")
        .select("trade_date")
        .eq("symbol", symbol)
        .order("trade_date", desc=True)
        .limit(1)
        .execute()
    )
    if not response.data:
        return None
    return date.fromisoformat(str(response.data[0]["trade_date"])[:10])


def start_date_for(client: Client | None, symbol: str, backfill: bool) -> str:
    if backfill:
        return DEFAULT_START_DATE
    latest = latest_saved_date(client, symbol)
    if latest is None:
        return DEFAULT_START_DATE
    return (latest - timedelta(days=LOOKBACK_OVERLAP_DAYS)).strftime("%Y%m%d")


def find_column(frame: pd.DataFrame, names: tuple[str, ...]) -> str | None:
    lookup = {str(column).strip().lower(): str(column) for column in frame.columns}
    for name in names:
        if name.strip().lower() in lookup:
            return lookup[name.strip().lower()]
    return None


def normalize_frame(
    frame: pd.DataFrame,
    instrument: dict[str, Any],
    fetched_at: datetime | None = None,
) -> list[dict[str, Any]]:
    if frame is None or frame.empty:
        raise ValueError(f"{instrument['symbol']}: upstream returned no rows")

    date_col = find_column(frame, ("date", "日期", "净值日期"))
    close_col = find_column(frame, ("close", "收盘", "收盘价", "单位净值", "最新价"))
    if not date_col or not close_col:
        raise ValueError(
            f"{instrument['symbol']}: cannot identify date/close columns; "
            f"received={list(frame.columns)}"
        )

    open_col = find_column(frame, ("open", "开盘", "开盘价"))
    high_col = find_column(frame, ("high", "最高", "最高价"))
    low_col = find_column(frame, ("low", "最低", "最低价"))
    volume_col = find_column(frame, ("volume", "成交量"))
    amount_col = find_column(frame, ("amount", "成交额"))
    pct_col = find_column(frame, ("change_pct", "涨跌幅", "日增长率"))

    work = pd.DataFrame()
    work["trade_date"] = pd.to_datetime(frame[date_col], errors="coerce").dt.date
    work["close"] = pd.to_numeric(frame[close_col], errors="coerce")
    work["open"] = pd.to_numeric(frame[open_col], errors="coerce") if open_col else None
    work["high"] = pd.to_numeric(frame[high_col], errors="coerce") if high_col else None
    work["low"] = pd.to_numeric(frame[low_col], errors="coerce") if low_col else None
    work["volume"] = pd.to_numeric(frame[volume_col], errors="coerce") if volume_col else None
    work["amount"] = pd.to_numeric(frame[amount_col], errors="coerce") if amount_col else None
    work["change_pct"] = (
        pd.to_numeric(frame[pct_col], errors="coerce")
        if pct_col
        else pd.to_numeric(work["close"], errors="coerce").pct_change() * 100
    )

    work = work.dropna(subset=["trade_date", "close"])
    work = work[work["close"] > 0]
    if work.empty:
        raise ValueError(f"{instrument['symbol']}: no valid positive close values")

    start = datetime.strptime(instrument.get("_start_date", DEFAULT_START_DATE), "%Y%m%d").date()
    work = work[work["trade_date"] >= start]
    work = work.sort_values("trade_date").drop_duplicates("trade_date", keep="last")
    if work.empty:
        raise ValueError(f"{instrument['symbol']}: no rows after start-date filtering")

    newest = work["trade_date"].max()
    age_days = (date.today() - newest).days
    if age_days > MAX_STALE_DAYS:
        raise ValueError(
            f"{instrument['symbol']}: newest row {newest} is stale ({age_days} days old)"
        )

    timestamp = (fetched_at or datetime.now(timezone.utc)).isoformat()

    def optional_number(value: Any) -> float | None:
        if value is None or pd.isna(value):
            return None
        return float(value)

    records = []
    for row in work.to_dict(orient="records"):
        records.append(
            {
                "symbol": instrument["symbol"],
                "trade_date": row["trade_date"].isoformat(),
                "price_kind": instrument.get("price_kind", "close"),
                "open": optional_number(row["open"]),
                "high": optional_number(row["high"]),
                "low": optional_number(row["low"]),
                "close": float(row["close"]),
                "volume": optional_number(row["volume"]),
                "amount": optional_number(row["amount"]),
                "change_pct": optional_number(row["change_pct"]),
                "currency": instrument.get("currency", "CNY"),
                "source": instrument.get("source", "AKShare"),
                "source_url": instrument.get("source_url"),
                "fetched_at": timestamp,
            }
        )
    return records


def fetch_frame(instrument: dict[str, Any], start_date: str, end_date: str) -> pd.DataFrame:
    fetcher = instrument["fetcher"]
    symbol = instrument["provider_symbol"]

    if fetcher == "us_index_sina":
        return ak.index_us_daily_sina(symbol=symbol)

    if fetcher == "us_stock_sina":
        # Sina returns the full daily series; normalize_frame filters by start date.
        return ak.stock_us_hist_sina(symbol=symbol, period="daily", adjust="")

    if fetcher == "cn_stock_sina":
        return ak.stock_zh_a_hist_sina(
            symbol=symbol,
            period="daily",
            start_date=start_date,
            end_date=end_date,
            adjust="",
        )

    if fetcher == "cn_etf_em":
        return ak.fund_etf_hist_em(
            symbol=symbol,
            period="daily",
            start_date=start_date,
            end_date=end_date,
            adjust="",
        )

    if fetcher == "cn_fund_nav_em":
        return ak.fund_open_fund_info_em(
            symbol=symbol,
            indicator="单位净值走势",
        )

    raise ValueError(f"Unsupported fetcher: {fetcher}")


def insert_run(client: Client | None) -> str | None:
    if client is None:
        return None
    response = (
        client.table("collector_runs")
        .insert({"status": "running", "started_at": datetime.now(timezone.utc).isoformat()})
        .select("id")
        .execute()
    )
    return response.data[0]["id"] if response.data else None


def finish_run(
    client: Client | None,
    run_id: str | None,
    status: str,
    records_count: int,
    details: dict[str, Any],
) -> None:
    if client is None or run_id is None:
        return
    (
        client.table("collector_runs")
        .update(
            {
                "status": status,
                "finished_at": datetime.now(timezone.utc).isoformat(),
                "records_count": records_count,
                "details": details,
            }
        )
        .eq("id", run_id)
        .execute()
    )


def upsert_records(client: Client, records: list[dict[str, Any]]) -> int:
    count = 0
    for offset in range(0, len(records), 500):
        batch = records[offset : offset + 500]
        client.table("market_prices").upsert(
            batch,
            on_conflict="symbol,trade_date,price_kind",
        ).execute()
        count += len(batch)
    return count


def main() -> int:
    parser = argparse.ArgumentParser(description="InvestScope daily market data collector")
    parser.add_argument("--dry-run", action="store_true", help="fetch and validate without database writes")
    parser.add_argument("--backfill", action="store_true", help="re-fetch history from HISTORY_START_DATE")
    args = parser.parse_args()

    client = None if args.dry_run else get_supabase()
    if client is None and not args.dry_run:
        log.error("Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY; use --dry-run to validate.")
        return 2

    run_id = insert_run(client)
    instruments = load_instruments(client)
    end_date = date.today().strftime("%Y%m%d")
    all_records: list[dict[str, Any]] = []
    failures: dict[str, str] = {}

    for index, instrument in enumerate(instruments):
        symbol = instrument["symbol"]
        try:
            start_date = start_date_for(client, symbol, args.backfill)
            instrument["_start_date"] = start_date
            log.info("Fetching %s (%s) from %s", symbol, instrument["fetcher"], start_date)
            frame = fetch_frame(instrument, start_date, end_date)
            records = normalize_frame(frame, instrument)
            all_records.extend(records)
            log.info(
                "Validated %s: %s rows; latest=%s; close=%s",
                symbol, len(records), records[-1]["trade_date"], records[-1]["close"]
            )
        except Exception as exc:
            failures[symbol] = f"{type(exc).__name__}: {exc}"
            log.exception("Failed to collect %s", symbol)
        if index < len(instruments) - 1:
            time.sleep(REQUEST_PAUSE_SECONDS)

    written = upsert_records(client, all_records) if client is not None and all_records else 0
    status = "success" if not failures else ("partial" if all_records else "failed")
    details = {
        "instruments": len(instruments),
        "failed_symbols": failures,
        "dry_run": args.dry_run,
        "backfill": args.backfill,
        "sources": sorted({record["source"] for record in all_records}),
    }
    finish_run(client, run_id, status, written if client else len(all_records), details)

    log.info(
        "Finished: status=%s instruments=%s records=%s written=%s failures=%s",
        status, len(instruments), len(all_records), written, len(failures)
    )
    if args.dry_run:
        print(json.dumps(
            {"records": len(all_records), "failures": failures, "sample": all_records[:3]},
            ensure_ascii=False,
            indent=2,
        ))
    return 0 if all_records and len(failures) < len(instruments) else 1


if __name__ == "__main__":
    sys.exit(main())
