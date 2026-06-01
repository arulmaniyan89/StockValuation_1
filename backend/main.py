"""
FastAPI backend — Stock Evaluation Dashboard
"""
import io
import json
import logging
import sys
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeout
from pathlib import Path
from typing import Optional

import uvicorn
from fastapi import FastAPI, File, UploadFile, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles

# ── Add project root so evaluation modules are importable ─────────────────────
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from utils.excel_parser import parse_tickers, apply_exchange_suffix, EXCHANGE_SUFFIX
from data.fetcher import fetch_stock
from evaluation.scorer import evaluate
from evaluation.models import StockVerdict

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s — %(message)s")
logger = logging.getLogger(__name__)

app = FastAPI(title="Stock Evaluation Dashboard", version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_eval_pool = ThreadPoolExecutor(max_workers=3, thread_name_prefix="eval")


# ── Helpers ────────────────────────────────────────────────────────────────────

def _verdict_to_dict(verdict: StockVerdict) -> dict:
    """Serialise StockVerdict to a JSON-safe dict."""
    def _check(c):
        return {
            "name":      c.name,
            "value":     str(c.value) if c.value is not None else None,
            "benchmark": c.benchmark,
            "status":    c.status,
            "note":      c.note,
            "score":     c.score,
        }

    dcf = verdict.dcf
    return {
        "ticker":            verdict.ticker,
        "company_name":      verdict.company_name,
        "current_price":     verdict.current_price,
        "currency":          verdict.currency,
        "sector":            verdict.sector,
        "industry":          verdict.industry,
        "overall_score":     verdict.overall_score,
        "verdict":           verdict.verdict,
        "verdict_color":     verdict.verdict_color,
        "category_scores":   verdict.category_scores,
        "price_target_low":  verdict.price_target_low,
        "price_target_mid":  verdict.price_target_mid,
        "price_target_high": verdict.price_target_high,
        "upside_pct":        verdict.upside_pct,
        "dcf": {
            "intrinsic":        dcf.intrinsic,
            "bull":             dcf.bull,
            "bear":             dcf.bear,
            "margin_of_safety": dcf.margin_of_safety,
            "growth_rate_used": dcf.growth_rate_used,
            "method":           dcf.method,
        } if dcf else None,
        "checks": {
            cat: [_check(c) for c in chks]
            for cat, chks in (verdict.checks or {}).items()
        },
        "error": verdict.error,
    }


def _run_evaluate(sym: str, discount_rate: float, terminal_growth: float) -> dict:
    """Execute evaluation in thread pool (may take 10–30 s per ticker)."""
    data = fetch_stock(sym)
    verdict = evaluate(sym, data, discount_rate=discount_rate, terminal_growth=terminal_growth)
    return _verdict_to_dict(verdict)


# ── Endpoints ──────────────────────────────────────────────────────────────────

@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/parse-file")
async def parse_file(file: UploadFile = File(...)):
    """Parse uploaded Excel/CSV and return raw ticker list + warnings."""
    content = await file.read()

    class _Buf:
        """Minimal file-like object expected by parse_tickers."""
        def __init__(self, data: bytes, name: str):
            self._b = io.BytesIO(data)
            self.name = name
        def read(self):   return self._b.read()
        def seek(self, p): return self._b.seek(p)

    named = _Buf(content, file.filename or "upload")
    tickers, warnings = parse_tickers(named)
    return {"tickers": tickers, "warnings": warnings}


@app.get("/api/evaluate/{symbol}")
def evaluate_symbol(
    symbol: str,
    exchange: str  = Query("NSE"),
    discount_rate:   float = Query(0.10),
    terminal_growth: float = Query(0.03),
):
    """Evaluate a single stock — takes 10–30 seconds."""
    sym = symbol.upper()
    suffix = EXCHANGE_SUFFIX.get(exchange.upper(), "")
    full_sym = sym if "." in sym else sym + suffix
    try:
        future = _eval_pool.submit(_run_evaluate, full_sym, discount_rate, terminal_growth)
        return future.result(timeout=90)
    except FuturesTimeout:
        return {"ticker": full_sym, "error": "Yahoo Finance timeout — try again.", "verdict": "N/A"}
    except Exception as e:
        logger.error("Evaluation failed for %s: %s", full_sym, e, exc_info=True)
        return {"ticker": full_sym, "error": str(e), "verdict": "N/A"}


@app.post("/api/evaluate/stream")
async def evaluate_stream(request: Request):
    """
    Stream evaluation results as Server-Sent Events.

    Request body:
    {
        "tickers": ["RELIANCE.NS", "TCS.NS", "AAPL"],
        "discount_rate": 0.10,
        "terminal_growth": 0.03
    }

    Event types:
      {"type":"progress", "index":N, "total":M, "ticker":"SYM"}
      {"type":"result",   "ticker":"SYM", "data": {...}}
      {"type":"complete"}
    """
    body = await request.json()
    tickers         = body.get("tickers", [])
    discount_rate   = float(body.get("discount_rate",   0.10))
    terminal_growth = float(body.get("terminal_growth", 0.03))
    total           = len(tickers)

    async def event_gen():
        for i, sym in enumerate(tickers):
            sym_up = str(sym).upper()
            # Progress event
            yield f"data: {json.dumps({'type':'progress','index':i,'total':total,'ticker':sym_up})}\n\n"
            # Evaluate
            try:
                future = _eval_pool.submit(_run_evaluate, sym_up, discount_rate, terminal_growth)
                result = future.result(timeout=90)
            except FuturesTimeout:
                result = {
                    "ticker": sym_up,
                    "error": "Yahoo Finance timeout — please try again.",
                    "verdict": "N/A",
                }
            except Exception as e:
                logger.error("Evaluation error for %s: %s", sym_up, e)
                result = {"ticker": sym_up, "error": str(e), "verdict": "N/A"}

            yield f"data: {json.dumps({'type':'result','ticker':sym_up,'data':result})}\n\n"

        yield f"data: {json.dumps({'type':'complete'})}\n\n"

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


# ── Serve built React frontend in production ─────────────────────────────────
_static_dir = Path(__file__).parent / "static"
if _static_dir.exists():
    app.mount("/", StaticFiles(directory=str(_static_dir), html=True), name="spa")


# ── Entrypoint ─────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import os
    port = int(os.environ.get("PORT", 8001))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=True)
