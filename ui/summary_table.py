import io
import pandas as pd
import streamlit as st
from evaluation.models import StockVerdict


_VERDICT_ICON = {"BUY": "🟢 BUY", "HOLD": "🟡 HOLD", "AVOID": "🔴 AVOID", "N/A": "⚪ N/A"}


def _fmt_price(v, currency):
    if v is None:
        return "N/A"
    return f"{currency}{v:,.2f}"


def _fmt_score(v):
    if v is None:
        return "N/A"
    return f"{v:.0f}"


def _fmt_upside(v):
    if v is None:
        return "N/A"
    sign = "+" if v >= 0 else ""
    return f"{sign}{v*100:.1f}%"


def build_summary_df(verdicts: dict[str, StockVerdict]) -> pd.DataFrame:
    rows = []
    for ticker, v in verdicts.items():
        rows.append({
            "Ticker": ticker,
            "Company": v.company_name or ticker,
            "Sector": v.sector,
            "Price": _fmt_price(v.current_price, v.currency),
            "Overall": _fmt_score(v.overall_score),
            "Valuation": _fmt_score(v.category_scores.get("valuation")),
            "Fundamentals": _fmt_score(v.category_scores.get("fundamentals")),
            "Risk": _fmt_score(v.category_scores.get("risk")),
            "Future": _fmt_score(v.category_scores.get("future")),
            "Verdict": _VERDICT_ICON.get(v.verdict, v.verdict),
            "Upside": _fmt_upside(v.upside_pct),
            "Price Target": _fmt_price(v.price_target_mid, v.currency),
            "Error": v.error or "",
        })
    return pd.DataFrame(rows)


def _color_verdict(val: str):
    if "BUY" in val:
        return "background-color: #d4edda; color: #155724; font-weight: bold"
    elif "HOLD" in val:
        return "background-color: #fff3cd; color: #856404; font-weight: bold"
    elif "AVOID" in val:
        return "background-color: #f8d7da; color: #721c24; font-weight: bold"
    return ""


def _color_score(val: str):
    try:
        score = float(val)
        if score >= 70:
            return "color: #155724; font-weight: bold"
        elif score >= 50:
            return "color: #856404"
        else:
            return "color: #721c24"
    except (ValueError, TypeError):
        return ""


def render_summary(verdicts: dict[str, StockVerdict], key: str = "overall"):
    df = build_summary_df(verdicts)

    # Hide error column in display
    display_cols = [c for c in df.columns if c != "Error"]
    display_df = df[display_cols]

    st.markdown("### Portfolio Overview")

    buy_count = sum(1 for v in verdicts.values() if v.verdict == "BUY")
    hold_count = sum(1 for v in verdicts.values() if v.verdict == "HOLD")
    avoid_count = sum(1 for v in verdicts.values() if v.verdict == "AVOID")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Stocks", len(verdicts))
    c2.metric("🟢 BUY", buy_count)
    c3.metric("🟡 HOLD", hold_count)
    c4.metric("🔴 AVOID", avoid_count)

    st.divider()

    styled = (
        display_df.style
        .map(_color_verdict, subset=["Verdict"])
        .map(_color_score, subset=["Overall", "Valuation", "Fundamentals", "Risk", "Future"])
        .set_properties(**{"text-align": "center"}, subset=["Overall", "Valuation", "Fundamentals", "Risk", "Future", "Verdict", "Upside"])
    )
    st.dataframe(styled, use_container_width=True, hide_index=True)

    # Show errors if any
    errors = [(t, v.error) for t, v in verdicts.items() if v.error]
    if errors:
        with st.expander(f"⚠️ {len(errors)} stock(s) had errors"):
            for ticker, err in errors:
                st.warning(f"**{ticker}**: {err}")

    # Download button
    buf = io.BytesIO()
    df.to_excel(buf, index=False, engine="openpyxl")
    buf.seek(0)
    st.download_button(
        label="⬇️ Download Results as Excel",
        data=buf,
        file_name=f"stock_evaluation_{key}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key=f"download_{key}",
    )
