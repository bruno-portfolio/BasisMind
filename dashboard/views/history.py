import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from basismind.config import (
    DEFAULT_HEDGE_META_PCT,
    SCORING_FISICO_FORTE,
    SCORING_FISICO_FRACO,
    SCORING_FISICO_MUITO_FORTE,
    SCORING_FISICO_MUITO_FRACO,
)
from basismind.scoring import HEDGE_BANDA_PP
from data import load_history, simulate_decisions
from ui import (
    ACTION_COLORS,
    ACTION_LABELS,
    AMBER,
    BLUE,
    GREEN,
    MUTED,
    ORANGE,
    OVERRIDE_LABELS,
    RED,
    TEXT,
    note,
    plot,
)

st.title("Decision History")
st.caption(
    "The engine run on every trading day of 2023–2024, one day at a time, each "
    "day seeing only the data up to that day — the same rolling-window inputs the "
    "Overview computes for the last day. Synthetic data, illustrative thresholds. "
    "The demand z-score baseline uses up to 5 prior years: 4 for 2023, since the "
    "history starts in 2019."
)


@st.cache_data
def load_df() -> pd.DataFrame:
    days = simulate_decisions(load_history())
    return pd.DataFrame(
        {
            "date": [r.data_referencia for _, r in days],
            "score": [r.score_fisico for _, r in days],
            "physical": [r.recomendacao_fisica["acao"] for _, r in days],
            "hedge": [hedge for hedge, _ in days],
            "desired": [r.recomendacao_hedge["hedge_alvo_pct"] for _, r in days],
            "order": [r.recomendacao_hedge["delta_pp"] for _, r in days],
            "overrides": [tuple(r.overrides_ativos) for _, r in days],
        }
    )


df = load_df()
years = df.date.map(lambda d: d.year).nunique()
has_order = df.order != 0
active = {key: df.overrides.map(lambda o, key=key: key in o) for key in OVERRIDE_LABELS}

note(
    "<b>This is not a backtest.</b> There is no financial result here: a P&amp;L "
    "computed on synthetic prices would prove nothing. The page shows how often the "
    "engine changes its mind, trades the hedge and lets an override take over."
)

k1, k2, k3, k4 = st.columns(4)
k1.metric(
    "Physical action changes / year",
    f"{(df.physical != df.physical.shift()).iloc[1:].sum() / years:.1f}",
)
k2.metric("Hedge orders / year", f"{has_order.sum() / years:.1f}")
k3.metric("Days without a hedge order", f"{(~has_order).mean():.0%}")
k4.metric("Days with an override", f"{df.overrides.map(bool).mean():.0%}")

st.markdown("#### Override episodes per year")
for col, (key, label) in zip(st.columns(len(OVERRIDE_LABELS)), OVERRIDE_LABELS.items()):
    on = active[key]
    col.metric(label, f"{(on & ~on.shift(fill_value=False)).sum() / years:.1f}")

st.markdown("## Physical axis")
st.caption(
    "The physical position stays at the default flat book every day: the page "
    "shows the physical recommendation, it does not execute it."
)

fig = make_subplots(
    rows=2, cols=1, shared_xaxes=True, row_heights=[0.62, 0.38], vertical_spacing=0.04
)
fig.add_scatter(
    x=df.date,
    y=df.score,
    mode="lines",
    name="Physical score",
    line=dict(color=TEXT, width=1.3),
    hovertemplate="%{x}<br>score %{y:.0f}<extra></extra>",
    row=1,
    col=1,
)
bands = [
    (0, SCORING_FISICO_MUITO_FRACO, "reduzir_forte"),
    (SCORING_FISICO_MUITO_FRACO, SCORING_FISICO_FRACO, "reduzir"),
    (SCORING_FISICO_FRACO, SCORING_FISICO_FORTE, "manter"),
    (SCORING_FISICO_FORTE, SCORING_FISICO_MUITO_FORTE, "aumentar"),
    (SCORING_FISICO_MUITO_FORTE, 100, "aumentar_forte"),
]
for y0, y1, acao in bands:
    fig.add_hrect(
        y0=y0,
        y1=y1,
        fillcolor=ACTION_COLORS[acao],
        opacity=0.10,
        line_width=0,
        layer="below",
        annotation_text=ACTION_LABELS[acao].lower(),
        annotation_position="top left",
        annotation_font=dict(color=MUTED, size=10),
        row=1,
        col=1,
    )

strip_rows = ["Physical action"] + list(OVERRIDE_LABELS.values())
for acao, label in ACTION_LABELS.items():
    days = df[df.physical == acao]
    fig.add_scatter(
        x=days.date,
        y=["Physical action"] * len(days),
        mode="markers",
        name=label.lower(),
        marker=dict(color=ACTION_COLORS[acao], symbol="square", size=7),
        hovertemplate=f"%{{x}}<br>{label.lower()}<extra></extra>",
        row=2,
        col=1,
    )
for key, label in OVERRIDE_LABELS.items():
    days = df[active[key]]
    fig.add_scatter(
        x=days.date,
        y=[label] * len(days),
        mode="markers",
        name=label,
        marker=dict(color=ORANGE, symbol="square", size=7),
        hovertemplate=f"%{{x}}<br>{label} override<extra></extra>",
        row=2,
        col=1,
    )
fig.update_yaxes(range=[0, 100], title_text="score", row=1, col=1)
fig.update_yaxes(
    categoryorder="array",
    categoryarray=strip_rows[::-1],
    showgrid=False,
    row=2,
    col=1,
)
fig.update_layout(height=560, showlegend=False)
plot(fig)

st.markdown("## Hedge axis")
st.caption(
    f"The hedge is stateful: it starts at the {DEFAULT_HEDGE_META_PCT:.0f}% target "
    "and each day's order becomes the next day's current hedge. An order fires only "
    f"when the desired hedge leaves the ±{HEDGE_BANDA_PP:.0f}pp no-trade band "
    "around the hedge held."
)

fig = go.Figure()
fig.add_scatter(
    x=df.date,
    y=df.hedge + HEDGE_BANDA_PP,
    mode="lines",
    line=dict(width=0, shape="hv"),
    showlegend=False,
    hoverinfo="skip",
)
fig.add_scatter(
    x=df.date,
    y=df.hedge - HEDGE_BANDA_PP,
    mode="lines",
    name="No-trade band",
    line=dict(width=0, shape="hv"),
    fill="tonexty",
    fillcolor="rgba(76, 154, 255, 0.08)",
    hoverinfo="skip",
)
fig.add_hline(
    y=DEFAULT_HEDGE_META_PCT,
    line=dict(color=MUTED, width=1, dash="dot"),
    annotation_text="target",
    annotation_font_color=MUTED,
)
fig.add_scatter(
    x=df.date,
    y=df.desired,
    mode="lines",
    name="Desired hedge",
    line=dict(color=AMBER, width=1.2),
    hovertemplate="%{x}<br>desired %{y:.0f}%<extra></extra>",
)
fig.add_scatter(
    x=df.date,
    y=df.hedge,
    mode="lines",
    name="Hedge held",
    line=dict(color=BLUE, width=2, shape="hv"),
    hovertemplate="%{x}<br>held %{y:.0f}%<extra></extra>",
)
for up, color, symbol, label in [
    (True, GREEN, "triangle-up", "Order: increase"),
    (False, RED, "triangle-down", "Order: reduce"),
]:
    orders = df[(df.order > 0) if up else (df.order < 0)]
    fig.add_scatter(
        x=orders.date,
        y=orders.hedge,
        mode="markers",
        name=label,
        marker=dict(color=color, symbol=symbol, size=11),
        customdata=orders.order,
        hovertemplate="%{x}<br>order %{customdata:+.0f}pp → %{y:.0f}%<extra></extra>",
    )
fig.update_layout(
    height=400,
    yaxis_title="% hedged",
    legend=dict(orientation="h", y=1.12, x=0),
)
plot(fig)
