import streamlit as st
import time
import uuid
import io
import pandas as pd

st.set_page_config(
    page_title="Stock Evaluation Dashboard",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

from utils.excel_parser import parse_tickers, apply_exchange_suffix
from data.fetcher import fetch_all_stocks
from evaluation.scorer import evaluate
from evaluation.models import StockVerdict
from ui.summary_table import render_summary
from ui.stock_detail import render_stock_detail
import config as cfg


# ── BytesIO wrapper that carries a .name attribute ─────────────────────
class _NamedBytesIO(io.BytesIO):
    def __init__(self, data: bytes, name: str):
        super().__init__(data)
        self.name = name


# ── Session state initialisation ───────────────────────────────────────
if "verdicts" not in st.session_state:
    st.session_state.verdicts = {}
if "stock_data" not in st.session_state:
    st.session_state.stock_data = {}
if "file_groups" not in st.session_state:
    # Each entry: {"label": str, "tickers": list[str]}
    st.session_state.file_groups = []
if "file_store" not in st.session_state:
    st.session_state.file_store = []
if "uploader_key" not in st.session_state:
    st.session_state.uploader_key = 0


# ── Helpers ─────────────────────────────────────────────────────────────
def _tickers_for_entry(entry: dict) -> tuple[list[str], list[str]]:
    """Return (raw_tickers, warnings) for a stored file entry."""
    buf = _NamedBytesIO(entry["data"], entry["filename"])
    return parse_tickers(buf)


def _exch_key(val: str) -> str:
    return "US" if val.startswith("US") else val


def _short(name: str, n: int = 22) -> str:
    """Truncate long filenames for tab labels."""
    return name if len(name) <= n else name[:n - 1] + "…"


def _verdict_icon(v: StockVerdict) -> str:
    return {"BUY": "🟢", "HOLD": "🟡", "AVOID": "🔴"}.get(v.verdict, "⚪")


def _render_stock_tab(ticker: str, verdict: StockVerdict, stock_data: dict, key_prefix: str = ""):
    """Render a single stock's detail or error inside an already-active tab.

    key_prefix — passed down to render_stock_detail so every Plotly chart
    element gets a unique key even if the same ticker appears in multiple
    file-group tabs.
    """
    if verdict.error:
        st.error(f"Could not evaluate **{ticker}**: {verdict.error}")
    else:
        data = stock_data.get(ticker)
        if data:
            render_stock_detail(verdict, data, key_prefix=key_prefix)
        else:
            st.error(f"No data available for {ticker}")


# ══════════════════════════════════════════════════════════════════════
# SIDEBAR
# ══════════════════════════════════════════════════════════════════════
with st.sidebar:
    st.title("📈 Stock Evaluator")
    st.caption("Upload one or more stock lists and evaluate them")
    st.divider()

    # ── Upload new file ────────────────────────────────────────────────
    st.markdown("**Upload a stock list**")
    st.caption("Columns accepted: Ticker / Symbol / Stock / Scrip — no suffix needed")

    new_file = st.file_uploader(
        "Upload Excel or CSV",
        type=["xlsx", "xls", "csv"],
        key=f"uploader_{st.session_state.uploader_key}",
        label_visibility="collapsed",
    )

    if new_file is not None:
        file_bytes = new_file.read()
        if not any(f["filename"] == new_file.name for f in st.session_state.file_store):
            # Use list-concatenation (not .append) so Streamlit always detects
            # the session-state change, even on older versions.
            st.session_state.file_store = [
                *st.session_state.file_store,
                {
                    "id": uuid.uuid4().hex[:8],
                    "filename": new_file.name,
                    "data": file_bytes,
                },
            ]
        # Bump the key so the uploader resets on the *next* natural rerun,
        # but do NOT call st.rerun() here.  Calling rerun() would abort this
        # run before the sidebar finishes building all_tickers, leaving the
        # button disabled.  The rest of this run will see the updated
        # file_store and enable the button right away.
        st.session_state.uploader_key += 1

    # ── Uploaded files list ────────────────────────────────────────────
    # Build all_tickers AND file_groups_live (current sidebar state)
    all_tickers: list[str] = []
    file_groups_live: list[dict] = []   # {"label", "tickers"}

    if st.session_state.file_store:
        st.markdown("**Uploaded files**")

        for entry in st.session_state.file_store:
            fid = entry["id"]
            exch_state_key = f"exch_{fid}"
            raw_tickers, parse_warnings = _tickers_for_entry(entry)

            with st.container(border=True):
                hcol1, hcol2 = st.columns([5, 1])
                with hcol1:
                    st.markdown(f"📄 **{entry['filename']}**")
                    if raw_tickers:
                        st.caption(f"✅ {len(raw_tickers)} ticker(s) found")
                    else:
                        st.caption("⚠️ 0 tickers — see warning below")
                with hcol2:
                    if st.button("🗑", key=f"del_{fid}", help="Remove this file"):
                        st.session_state.file_store = [
                            f for f in st.session_state.file_store if f["id"] != fid
                        ]
                        if exch_state_key in st.session_state:
                            del st.session_state[exch_state_key]
                        st.rerun()

                # Show informational parse notes / errors
                for msg in parse_warnings:
                    if not raw_tickers:
                        st.error(f"❌ {msg}")
                    else:
                        st.caption(f"ℹ️ {msg}")

                if not raw_tickers:
                    # Nothing more to render for this file
                    continue

                exchange_val = st.radio(
                    "Exchange",
                    options=["NSE", "BSE", "US (NYSE / NASDAQ)"],
                    key=exch_state_key,
                    horizontal=True,
                    label_visibility="collapsed",
                )
                exch = _exch_key(exchange_val)
                resolved = apply_exchange_suffix(raw_tickers, exch)
                all_tickers.extend(resolved)

                # Record this file's group for the results page
                file_groups_live.append({
                    "label": f"📄 {_short(entry['filename'])} ({exch})",
                    "tickers": resolved,
                })

                suffix_label = {"NSE": ".NS", "BSE": ".BO", "US": "no suffix"}[exch]
                with st.expander(f"🔍 Preview tickers — suffix: {suffix_label}", expanded=False):
                    st.json(resolved)   # explicit JSON rendering

    # ── Manual input ──────────────────────────────────────────────────
    st.divider()
    st.markdown("**Add tickers manually** *(optional)*")

    mc1, mc2 = st.columns([3, 2])
    with mc1:
        manual_input = st.text_input(
            "Tickers",
            placeholder="INFY, AAPL, HDFCBANK",
            label_visibility="collapsed",
        )
    with mc2:
        manual_exch_val = st.selectbox(
            "Exchange",
            options=["NSE", "BSE", "US"],
            key="manual_exchange",
            label_visibility="collapsed",
        )
    manual_exch = _exch_key(manual_exch_val)
    manual_tickers: list[str] = []

    if manual_input:
        raw_manual = [t.strip().upper() for t in manual_input.split(",") if t.strip()]
        manual_tickers = apply_exchange_suffix(raw_manual, manual_exch)
        all_tickers.extend(manual_tickers)
        file_groups_live.append({
            "label": f"✏️ Manual ({manual_exch})",
            "tickers": manual_tickers,
        })

    all_tickers = list(dict.fromkeys(all_tickers))

    # ── DCF settings + Run button ──────────────────────────────────────
    st.divider()
    with st.expander("⚙️ DCF Settings"):
        discount_rate = st.slider(
            "Discount Rate (%)", 8, 15, int(cfg.DCF_DISCOUNT_RATE * 100)
        ) / 100
        terminal_growth = st.slider(
            "Terminal Growth (%)", 1, 5, int(cfg.DCF_TERMINAL_GROWTH * 100)
        ) / 100

    st.divider()

    run_analysis = st.button(
        "🚀 Run Analysis",
        disabled=len(all_tickers) == 0,
        use_container_width=True,
        type="primary",
    )

    if all_tickers:
        st.caption(f"{len(all_tickers)} stock(s) ready: {', '.join(all_tickers)}")

    st.divider()
    st.caption("Data: Yahoo Finance · NSE (.NS) · BSE (.BO) · NYSE/NASDAQ")


# ══════════════════════════════════════════════════════════════════════
# RUN ANALYSIS
# ══════════════════════════════════════════════════════════════════════
if run_analysis and all_tickers:
    st.session_state.verdicts = {}
    st.session_state.stock_data = {}
    # Snapshot the current file grouping so results match what was analysed
    st.session_state.file_groups = file_groups_live

    progress_bar = st.progress(0, text="Initialising…")
    status_text = st.empty()

    def on_progress(i, total, ticker):
        progress_bar.progress(i / total, text=f"Fetching {ticker} ({i}/{total})…")
        status_text.info(f"Fetching data for **{ticker}**…")

    with st.spinner("Fetching market data…"):
        stock_data = fetch_all_stocks(all_tickers, progress_callback=on_progress)
    st.session_state.stock_data = stock_data

    progress_bar.progress(0, text="Evaluating stocks…")
    verdicts = {}
    for i, ticker in enumerate(all_tickers):
        status_text.info(f"Evaluating **{ticker}** ({i+1}/{len(all_tickers)})…")
        progress_bar.progress((i + 1) / len(all_tickers), text=f"Evaluating {ticker}…")
        data = stock_data.get(ticker)
        if data:
            verdicts[ticker] = evaluate(
                ticker, data,
                discount_rate=discount_rate,
                terminal_growth=terminal_growth,
            )
        else:
            verdicts[ticker] = StockVerdict(
                ticker=ticker,
                error=f"No data returned for {ticker}",
                verdict="N/A",
                verdict_color="gray",
            )

    st.session_state.verdicts = verdicts
    progress_bar.empty()
    status_text.empty()
    st.success(f"Analysis complete for {len(verdicts)} stock(s)!")
    time.sleep(0.5)
    st.rerun()


# ══════════════════════════════════════════════════════════════════════
# MAIN CONTENT
# ══════════════════════════════════════════════════════════════════════
verdicts   = st.session_state.verdicts
stock_data = st.session_state.stock_data
file_groups = st.session_state.file_groups   # set at run-time, stable until next run

if not verdicts:
    # ── Landing page ─────────────────────────────────────────────────
    st.title("📈 Ultimate Stock Evaluation Dashboard")
    st.markdown("""
Evaluate stocks across **5 categories** using public financial data:

| Category | Checks | Weight |
|---|---|---|
| 📊 Valuation | P/E, PEG, P/B, EV/EBITDA, FCF Yield, DCF, Historical P/E | 30% |
| 💪 Fundamentals | Revenue, EPS, Margins, ROE, ROIC, D/E, FCF trend, Moat | 35% |
| ⚠️ Risk | Earnings stability, Regulatory, Debt trend, Cyclicality, Insider selling | 20% |
| 🚀 Future Potential | Price targets, Analyst consensus, DCF range, Technicals | 15% |

### How to use
1. Prepare Excel / CSV files with a **Ticker** column — just the symbol, **no suffix needed**
2. Upload files in the sidebar — each stays until you delete it (🗑)
3. Choose the exchange (**NSE / BSE / US**) per file
4. Optionally add tickers manually, then click **Run Analysis**
5. Results are organised by file — each file gets its own tab with per-stock sub-tabs

> **Supported markets:** India NSE · India BSE · US NYSE / NASDAQ
> **Data source:** Yahoo Finance — free, no API key required
""")

    with st.expander("📥 Sample Excel format (no suffix needed)"):
        sample = pd.DataFrame({
            "Ticker": ["RELIANCE", "TCS", "HDFCBANK", "AAPL", "MSFT"],
            "Notes": [
                "Reliance Industries → select NSE or BSE",
                "Tata Consultancy → select NSE or BSE",
                "HDFC Bank → select NSE or BSE",
                "Apple Inc. → select US",
                "Microsoft Corp. → select US",
            ],
        })
        st.dataframe(sample, hide_index=True)

else:
    # ══════════════════════════════════════════════════════════════════
    # RESULTS — nested tabs: outer = file, inner = stock
    # ══════════════════════════════════════════════════════════════════

    # ── Stale-analysis warning ─────────────────────────────────────────
    # Show a hint when the user has uploaded more files since the last run.
    n_store = len(st.session_state.file_store)
    # file_groups entries that came from uploaded files (not manual input)
    n_analysed = sum(1 for fg in file_groups if not fg["label"].startswith("✏️"))
    if n_store > n_analysed:
        extra = n_store - n_analysed
        st.warning(
            f"⚠️ **{extra} file(s) uploaded after the last analysis** — "
            f"their stocks are not shown yet. "
            f"Click **🚀 Run Analysis** in the sidebar to include them.",
        )

    # Outer tab labels: "📋 Overall" + one per file group
    outer_labels = ["📋 Overall Summary"] + [fg["label"] for fg in file_groups]
    outer_tabs = st.tabs(outer_labels)

    # ── Outer tab 0: Overall Summary (all stocks) ─────────────────────
    with outer_tabs[0]:
        render_summary(verdicts, key="overall")

    # ── Outer tab N: one per file group ──────────────────────────────
    for oi, fg in enumerate(file_groups):
        with outer_tabs[oi + 1]:

            # Verdicts that belong to this file (preserve analysis order)
            group_verdicts = {
                t: verdicts[t] for t in fg["tickers"] if t in verdicts
            }

            if not group_verdicts:
                st.info("No results for this file.")
                st.caption(
                    f"Expected {len(fg['tickers'])} ticker(s): "
                    f"{', '.join(fg['tickers'])}. "
                    "These were not found in the last analysis — "
                    "click **🚀 Run Analysis** to fetch them."
                )
                continue

            # Inner tab labels: "📊 Summary" + one per stock
            inner_labels = ["📊 Summary"] + [
                f"{_verdict_icon(v)} {t}" for t, v in group_verdicts.items()
            ]
            inner_tabs = st.tabs(inner_labels)

            # Inner tab 0: summary table for this file's stocks
            with inner_tabs[0]:
                render_summary(group_verdicts, key=f"group_{oi}")

            # Inner tab N: per-stock detail
            # key_prefix ensures Plotly chart keys are unique even when the
            # same ticker appears in more than one file-group tab.
            for si, (ticker, verdict) in enumerate(group_verdicts.items()):
                with inner_tabs[si + 1]:
                    _render_stock_tab(ticker, verdict, stock_data, key_prefix=f"g{oi}s{si}")
