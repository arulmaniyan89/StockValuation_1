import streamlit as st
import plotly.graph_objects as go


STATUS_COLORS = {
    "green": "#28a745",
    "yellow": "#ffc107",
    "red": "#dc3545",
    "na": "#6c757d",
}

STATUS_EMOJI = {
    "green": "✅",
    "yellow": "⚠️",
    "red": "❌",
    "na": "➖",
}

VERDICT_BG = {
    "BUY": "#d4edda",
    "HOLD": "#fff3cd",
    "AVOID": "#f8d7da",
    "N/A": "#e2e3e5",
}

VERDICT_TEXT = {
    "BUY": "#155724",
    "HOLD": "#856404",
    "AVOID": "#721c24",
    "N/A": "#383d41",
}


def verdict_banner(verdict=None, ticker: str = "", verdict_str: str = "", score: float = 0.0):
    """Full-width verdict banner."""
    bg = VERDICT_BG.get(verdict_str, VERDICT_BG["N/A"])
    fg = VERDICT_TEXT.get(verdict_str, VERDICT_TEXT["N/A"])
    emoji = {"BUY": "🟢", "HOLD": "🟡", "AVOID": "🔴", "N/A": "⚪"}.get(verdict_str, "⚪")
    st.markdown(
        f"""
        <div style="background:{bg};color:{fg};padding:16px 20px;border-radius:8px;
                    text-align:center;font-size:1.4rem;font-weight:700;margin-bottom:16px;">
            {emoji} {ticker} &nbsp;—&nbsp; {verdict_str} &nbsp;&nbsp;
            <span style="font-size:1rem;font-weight:500;">Overall Score: {score:.0f}/100</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def status_badge(status: str) -> str:
    color = STATUS_COLORS.get(status, STATUS_COLORS["na"])
    emoji = STATUS_EMOJI.get(status, "➖")
    label = status.upper() if status != "na" else "N/A"
    return f'<span style="background:{color};color:white;padding:2px 8px;border-radius:4px;font-size:0.8rem;font-weight:600;">{emoji} {label}</span>'


def render_checks_table(checks, label: str = ""):
    if label:
        st.markdown(f"**{label}**")
    for c in checks:
        col1, col2, col3, col4 = st.columns([0.08, 0.32, 0.25, 0.35])
        with col1:
            st.markdown(status_badge(c.status), unsafe_allow_html=True)
        with col2:
            st.markdown(f"**{c.name}**")
        with col3:
            st.markdown(f"`{c.value}`" if c.value and c.value != "None" else "*N/A*")
        with col4:
            st.caption(c.note or c.benchmark)


def score_gauge(score: float, label: str, key: str = ""):
    """Compact plotly gauge for a category score."""
    color = "#28a745" if score >= 70 else ("#ffc107" if score >= 50 else "#dc3545")
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        title={"text": label, "font": {"size": 13}},
        number={"font": {"size": 20}},
        gauge={
            "axis": {"range": [0, 100], "tickwidth": 1},
            "bar": {"color": color},
            "steps": [
                {"range": [0, 50], "color": "#f8d7da"},
                {"range": [50, 70], "color": "#fff3cd"},
                {"range": [70, 100], "color": "#d4edda"},
            ],
        },
    ))
    fig.update_layout(height=180, margin=dict(l=10, r=10, t=30, b=10))
    st.plotly_chart(fig, use_container_width=True, key=key)


def price_target_bar(price, pt_low, pt_mid, pt_high, dcf_intrinsic, analyst_target, currency, key: str = ""):
    """Horizontal bar showing price targets vs current price."""
    if not price:
        st.info("Current price not available.")
        return

    all_vals = [v for v in [pt_low, pt_mid, pt_high, dcf_intrinsic, analyst_target, price] if v]
    if len(all_vals) < 2:
        st.info("Insufficient data for price target visualization.")
        return

    x_min = min(all_vals) * 0.85
    x_max = max(all_vals) * 1.15

    fig = go.Figure()

    # Range band
    if pt_low and pt_high:
        fig.add_shape(
            type="rect", x0=pt_low, x1=pt_high, y0=0.3, y1=0.7,
            fillcolor="rgba(40,167,69,0.15)", line=dict(color="rgba(40,167,69,0.4)", width=1),
        )

    def _add_vline(x, label, color, dash="solid"):
        fig.add_vline(x=x, line_color=color, line_dash=dash, line_width=2)
        fig.add_annotation(x=x, y=0.9, text=f"{label}<br>{currency}{x:.2f}",
                           showarrow=False, font=dict(size=10, color=color), yref="paper")

    # Price markers
    _add_vline(price, "Current", "#343a40")
    if pt_low:
        _add_vline(pt_low, "Bear", "#dc3545", "dot")
    if pt_mid:
        _add_vline(pt_mid, "Fair Value", "#28a745")
    if pt_high:
        _add_vline(pt_high, "Bull", "#007bff", "dot")
    if dcf_intrinsic:
        _add_vline(dcf_intrinsic, "DCF", "#6f42c1", "dash")
    if analyst_target:
        _add_vline(analyst_target, "Analyst", "#fd7e14", "dash")

    fig.update_layout(
        xaxis=dict(range=[x_min, x_max], title=f"Price ({currency})"),
        yaxis=dict(visible=False, range=[0, 1]),
        height=180,
        margin=dict(l=10, r=10, t=40, b=30),
        title=dict(text="Price Target Range", font=dict(size=14)),
        showlegend=False,
    )
    st.plotly_chart(fig, use_container_width=True, key=key if key else None)


