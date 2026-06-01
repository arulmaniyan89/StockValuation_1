import streamlit as st
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd

from evaluation.models import StockVerdict
from evaluation.technicals import get_technical_signals, compute_sma, compute_rsi
from ui.components import (
    verdict_banner, score_gauge, price_target_bar, status_badge
)
from utils.helpers import format_price, format_pct


def render_stock_detail(verdict: StockVerdict, data, key_prefix: str = ""):
    """Full detail view for a single stock.

    key_prefix — unique string (e.g. "g0s1") to disambiguate Plotly chart
    keys when the same ticker appears in more than one file-group tab.
    """
    # Build a per-stock key base that is unique even if ticker is duplicated
    # across groups (e.g. AAPL in both File-1 and File-2 groups).
    kb = f"{key_prefix}_{verdict.ticker}" if key_prefix else verdict.ticker

    # ── Header ───────────────────────────────────────────────────────────
    verdict_banner(
        ticker=verdict.ticker,
        verdict_str=verdict.verdict,
        score=verdict.overall_score,
    )

    info_line = f"{verdict.company_name} &nbsp;|&nbsp; {verdict.sector} → {verdict.industry}"
    if verdict.current_price:
        info_line += f" &nbsp;|&nbsp; Current: **{verdict.currency}{verdict.current_price:,.2f}**"
    if verdict.upside_pct is not None:
        sign = "+" if verdict.upside_pct >= 0 else ""
        info_line += f" &nbsp;|&nbsp; Upside: **{sign}{verdict.upside_pct*100:.1f}%**"
    st.markdown(info_line, unsafe_allow_html=True)

    # ── Score Gauges ─────────────────────────────────────────────────────
    g1, g2, g3, g4 = st.columns(4)
    with g1:
        score_gauge(verdict.category_scores.get("valuation", 0), "Valuation", key=f"g_val_{kb}")
    with g2:
        score_gauge(verdict.category_scores.get("fundamentals", 0), "Fundamentals", key=f"g_fund_{kb}")
    with g3:
        score_gauge(verdict.category_scores.get("risk", 0), "Risk", key=f"g_risk_{kb}")
    with g4:
        score_gauge(verdict.category_scores.get("future", 0), "Future Potential", key=f"g_fut_{kb}")

    # ── Price Target Bar ─────────────────────────────────────────────────
    analyst = data.get_analyst_targets()
    price_target_bar(
        price=verdict.current_price,
        pt_low=verdict.price_target_low,
        pt_mid=verdict.price_target_mid,
        pt_high=verdict.price_target_high,
        dcf_intrinsic=verdict.dcf.intrinsic,
        analyst_target=analyst.get("targetMeanPrice"),
        currency=verdict.currency,
        key=f"ptbar_{kb}",
    )

    # ── Detail Tabs ──────────────────────────────────────────────────────
    tab_val, tab_fund, tab_risk, tab_future, tab_charts = st.tabs([
        "📊 Valuation", "💪 Fundamentals", "⚠️ Risk", "🚀 Future Potential", "📈 Charts"
    ])

    with tab_val:
        _render_valuation_tab(verdict)

    with tab_fund:
        _render_fundamentals_tab(verdict)

    with tab_risk:
        _render_risk_tab(verdict)

    with tab_future:
        _render_future_tab(verdict, data, kb)

    with tab_charts:
        _render_charts_tab(verdict, data, kb)


def _render_valuation_tab(verdict: StockVerdict):
    st.markdown("#### Valuation Checklist")
    st.caption("Evaluating whether the stock is overpriced or a bargain")
    checks = verdict.checks.get("valuation", [])
    if not checks:
        st.info("No valuation data available.")
        return

    _check_header()
    for c in checks:
        _check_row(c)

    if verdict.dcf.intrinsic:
        st.divider()
        st.markdown("**DCF Details**")
        cols = st.columns(4)
        with cols[0]:
            st.metric("Intrinsic Value", f"{verdict.currency}{verdict.dcf.intrinsic:.2f}")
        with cols[1]:
            bull = verdict.dcf.bull
            st.metric("Bull Case", f"{verdict.currency}{bull:.2f}" if bull else "N/A")
        with cols[2]:
            bear = verdict.dcf.bear
            st.metric("Bear Case", f"{verdict.currency}{bear:.2f}" if bear else "N/A")
        with cols[3]:
            g = verdict.dcf.growth_rate_used
            st.metric("Growth Rate Used", f"{g*100:.1f}%" if g else "N/A")
        st.caption(f"Method: {verdict.dcf.method}")


def _render_fundamentals_tab(verdict: StockVerdict):
    st.markdown("#### Fundamental Strength Checklist")
    checks = verdict.checks.get("fundamentals", [])
    if not checks:
        st.info("No fundamental data available.")
        return

    # Group by category
    growth = checks[:3]
    profitability = checks[3:8]
    health = checks[8:]

    with st.expander("📈 Growth", expanded=True):
        _check_header()
        for c in growth:
            _check_row(c)

    with st.expander("💰 Profitability", expanded=True):
        _check_header()
        for c in profitability:
            _check_row(c)

    with st.expander("🏦 Financial Health & Competitive Strength", expanded=True):
        _check_header()
        for c in health:
            _check_row(c)


def _render_risk_tab(verdict: StockVerdict):
    st.markdown("#### Risk Checklist")
    checks = verdict.checks.get("risk", [])
    if not checks:
        st.info("No risk data available.")
        return

    red_count = sum(1 for c in checks if c.status == "red")
    if red_count >= 3:
        st.error(f"⚠️ {red_count} high-severity risk factors detected — strong AVOID signal")
    elif red_count >= 1:
        st.warning(f"⚠️ {red_count} elevated risk factor(s) detected")
    else:
        st.success("✅ No major risk flags detected")

    _check_header()
    for c in checks:
        _check_row(c)


def _render_future_tab(verdict: StockVerdict, data, kb: str = ""):
    st.markdown("#### Future Price Potential")
    checks = verdict.checks.get("future", [])
    if not checks:
        st.info("No future potential data available.")
        return

    # Earnings-based (3), Cash flow-based (2), Market-based (2), Technical (1)
    with st.expander("📊 Earnings-Based Targets", expanded=True):
        _check_header()
        for c in checks[:3]:
            _check_row(c)

    with st.expander("💵 Cash Flow-Based Targets", expanded=True):
        _check_header()
        for c in checks[3:5]:
            _check_row(c)

    with st.expander("👥 Market-Based Targets", expanded=True):
        _check_header()
        for c in checks[5:7]:
            _check_row(c)

    with st.expander("📉 Technical Trend", expanded=True):
        _check_header()
        for c in checks[7:]:
            _check_row(c)

    # Analyst vs DCF comparison bar chart
    analyst = data.get_analyst_targets()
    target_mean = analyst.get("targetMeanPrice")
    dcf_int = verdict.dcf.intrinsic
    price = verdict.current_price

    if any([target_mean, dcf_int]):
        st.divider()
        st.markdown("**Price Target Comparison**")
        labels, values, colors = [], [], []
        if price:
            labels.append("Current Price")
            values.append(price)
            colors.append("#343a40")
        if dcf_int:
            labels.append("DCF Intrinsic")
            values.append(dcf_int)
            colors.append("#6f42c1")
        if target_mean:
            labels.append("Analyst Target")
            values.append(target_mean)
            colors.append("#fd7e14")
        if verdict.price_target_mid:
            labels.append("Fair Value (avg)")
            values.append(verdict.price_target_mid)
            colors.append("#28a745")

        fig = go.Figure(go.Bar(
            x=labels, y=values,
            marker_color=colors,
            text=[f"{verdict.currency}{v:,.2f}" for v in values],
            textposition="outside",
        ))
        fig.update_layout(
            height=280, margin=dict(l=10, r=10, t=10, b=10),
            yaxis_title=f"Price ({verdict.currency})",
            showlegend=False,
        )
        st.plotly_chart(fig, use_container_width=True, key=f"future_cmp_{kb}")


def _render_charts_tab(verdict: StockVerdict, data, kb: str = ""):
    st.markdown("#### Price Charts")
    # get_history always returns the cached 5yr dataset; slice to last 1yr for display
    hist_full = data.get_history("5y")

    if hist_full is None or hist_full.empty:
        st.info("Price history not available.")
        return

    # Slice to last ~252 trading days (≈ 1 year)
    hist = hist_full.tail(252)
    close = hist["Close"].dropna()
    if len(close) < 20:
        st.info("Insufficient price history for charts.")
        return

    # Compute technicals on the full 5yr series so 200MA is available
    tech = get_technical_signals(hist_full)
    sma50_series = tech.get("sma50_series") if tech else None
    sma200_series = tech.get("sma200_series") if tech else None
    rsi_series = tech.get("rsi_series") if tech else None

    # Align MA/RSI series to the 1yr close index
    if sma50_series is not None:
        sma50_series = sma50_series.reindex(close.index, method="nearest")
    if sma200_series is not None:
        sma200_series = sma200_series.reindex(close.index, method="nearest")
    if rsi_series is not None:
        rsi_series = rsi_series.reindex(close.index, method="nearest")

    # Build subplot: price + RSI
    has_rsi = rsi_series is not None and not rsi_series.dropna().empty

    if has_rsi:
        fig = make_subplots(
            rows=2, cols=1, shared_xaxes=True,
            row_heights=[0.7, 0.3],
            vertical_spacing=0.05,
        )
        rsi_row = 2
    else:
        fig = make_subplots(rows=1, cols=1)
        rsi_row = None

    # Price trace
    fig.add_trace(go.Scatter(
        x=close.index, y=close.values,
        name="Price", line=dict(color="#0d6efd", width=1.5),
    ), row=1, col=1)

    if sma50_series is not None:
        fig.add_trace(go.Scatter(
            x=sma50_series.index, y=sma50_series.values,
            name="50 MA", line=dict(color="#fd7e14", width=1, dash="dot"),
        ), row=1, col=1)

    if sma200_series is not None:
        fig.add_trace(go.Scatter(
            x=sma200_series.index, y=sma200_series.values,
            name="200 MA", line=dict(color="#dc3545", width=1, dash="dash"),
        ), row=1, col=1)

    if has_rsi and rsi_row:
        rsi_clean = rsi_series.dropna()
        fig.add_trace(go.Scatter(
            x=rsi_clean.index, y=rsi_clean.values,
            name="RSI(14)", line=dict(color="#6f42c1", width=1.5),
            fill="tozeroy", fillcolor="rgba(111,66,193,0.1)",
        ), row=rsi_row, col=1)

        for level, color, label in [(30, "green", "Oversold"), (70, "red", "Overbought")]:
            fig.add_hline(
                y=level, line_color=color, line_dash="dot", line_width=1,
                annotation_text=label, annotation_position="right",
                row=rsi_row, col=1,
            )

    fig.update_layout(
        height=450 if has_rsi else 320,
        margin=dict(l=10, r=10, t=20, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        yaxis_title=f"Price ({verdict.currency})",
    )
    if has_rsi:
        fig.update_yaxes(title_text="RSI", row=2, col=1)

    st.plotly_chart(fig, use_container_width=True, key=f"price_chart_{kb}")

    # RSI current value callout
    if has_rsi:
        rsi_cur = tech.get("rsi_current")
        if rsi_cur:
            if rsi_cur < 30:
                st.success(f"RSI = {rsi_cur:.0f} — Oversold territory (potential buy signal)")
            elif rsi_cur > 70:
                st.warning(f"RSI = {rsi_cur:.0f} — Overbought territory (potential sell signal)")
            else:
                st.info(f"RSI = {rsi_cur:.0f} — Neutral zone")


# ── Shared helpers ────────────────────────────────────────────────────────

def _check_header():
    h1, h2, h3, h4 = st.columns([0.08, 0.32, 0.25, 0.35])
    h1.markdown("**Status**")
    h2.markdown("**Check**")
    h3.markdown("**Value**")
    h4.markdown("**Note**")
    st.divider()


def _check_row(c):
    col1, col2, col3, col4 = st.columns([0.08, 0.32, 0.25, 0.35])
    with col1:
        st.markdown(status_badge(c.status), unsafe_allow_html=True)
    with col2:
        st.markdown(f"**{c.name}**")
    with col3:
        val = str(c.value) if c.value is not None else "N/A"
        st.code(val, language=None)
    with col4:
        st.caption(c.note or c.benchmark or "")
    st.markdown("---", unsafe_allow_html=True)
