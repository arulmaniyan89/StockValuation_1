import time
import threading
import yfinance as yf
import pandas as pd


# ── Simple in-memory TTL cache (replaces st.cache_resource) ──────────────────
_cache: dict[str, "StockData"] = {}
_cache_ts: dict[str, float] = {}
_cache_lock = threading.Lock()
_CACHE_TTL = 3600   # 1 hour


class StockData:
    """Thin wrapper around yf.Ticker that caches per-session and fails gracefully."""

    def __init__(self, ticker: str):
        self.ticker = ticker.upper()
        self._yf = yf.Ticker(self.ticker)
        self._info: dict | None = None
        self._financials: dict | None = None
        self._history: pd.DataFrame | None = None
        self._analyst: dict | None = None

    # ------------------------------------------------------------------
    # Public accessors
    # ------------------------------------------------------------------

    def get_info(self) -> dict:
        if self._info is None:
            self._info = self._fetch_info()
        return self._info

    def get_financials(self) -> dict:
        if self._financials is None:
            self._financials = self._fetch_financials()
        return self._financials

    def get_history(self, period: str = "5y") -> pd.DataFrame:
        if self._history is None:
            self._history = self._fetch_history(period)
        return self._history

    def get_analyst_targets(self) -> dict:
        if self._analyst is None:
            self._analyst = self._fetch_analyst()
        return self._analyst

    # ------------------------------------------------------------------
    # Internal fetchers — all wrapped in try/except
    # ------------------------------------------------------------------

    def _fetch_info(self) -> dict:
        try:
            info = self._yf.info or {}
            return info
        except Exception:
            return {}

    def _fetch_financials(self) -> dict:
        result = {
            "income_stmt": None,
            "balance_sheet": None,
            "cashflow": None,
        }
        try:
            result["income_stmt"] = self._yf.financials  # annual
        except Exception:
            pass
        try:
            result["balance_sheet"] = self._yf.balance_sheet
        except Exception:
            pass
        try:
            result["cashflow"] = self._yf.cashflow
        except Exception:
            pass
        return result

    def _fetch_history(self, period: str) -> pd.DataFrame:
        try:
            df = self._yf.history(period=period)
            return df if df is not None and not df.empty else pd.DataFrame()
        except Exception:
            return pd.DataFrame()

    def _fetch_analyst(self) -> dict:
        result = {}
        info = self.get_info()
        result["recommendationMean"] = info.get("recommendationMean")
        result["targetMeanPrice"] = info.get("targetMeanPrice")
        result["targetHighPrice"] = info.get("targetHighPrice")
        result["targetLowPrice"] = info.get("targetLowPrice")
        result["numberOfAnalystOpinions"] = info.get("numberOfAnalystOpinions")
        return result


def fetch_stock(ticker: str) -> "StockData":
    """Cached fetch — one yfinance call per ticker per hour."""
    now = time.time()
    with _cache_lock:
        if ticker in _cache and (now - _cache_ts.get(ticker, 0)) < _CACHE_TTL:
            return _cache[ticker]
    sd = StockData(ticker)
    sd.get_info()
    sd.get_financials()
    sd.get_history("5y")
    sd.get_analyst_targets()
    with _cache_lock:
        _cache[ticker] = sd
        _cache_ts[ticker] = time.time()
    return sd


def fetch_all_stocks(tickers: list[str], progress_callback=None) -> dict[str, StockData]:
    """
    Fetch all tickers with a 0.5s delay between calls.
    progress_callback(i, total, ticker) called after each fetch.
    """
    results = {}
    total = len(tickers)
    for i, ticker in enumerate(tickers):
        try:
            results[ticker] = fetch_stock(ticker)
        except Exception:
            results[ticker] = StockData(ticker)
        if progress_callback:
            progress_callback(i + 1, total, ticker)
        if i < total - 1:
            time.sleep(0.5)
    return results
