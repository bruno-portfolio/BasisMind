import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

from basismind.book import BookState
from basismind.config import (
    DEFAULT_HEDGE_META_PCT,
    FREIGHT_ABNORMAL_WEIGHT_MODIFIER,
    SCORING_FISICO_FORTE,
    SCORING_FISICO_FRACO,
    SCORING_FISICO_MUITO_FORTE,
    SCORING_FISICO_MUITO_FRACO,
    SCORING_WEIGHT_CAMBIO,
    SCORING_WEIGHT_COMPETITIVENESS,
    SCORING_WEIGHT_DEMAND,
    SCORING_WEIGHT_LINEUP,
    SCORING_WEIGHT_PREMIUM,
)
from basismind.engine import DecisionReport, MarketInputs
from basismind.overrides import evaluate_overrides
from basismind.scoring import HEDGE_BANDA_PP, compute_scoring

BG = "#0B0F17"
SURFACE = "#131A26"
SURFACE_2 = "#1A2332"
BORDER = "#243044"
TEXT = "#E8EDF5"
MUTED = "#8B98AC"
AMBER = "#E8B84B"
GREEN = "#2FBF71"
GREEN_DEEP = "#1A9E5C"
ORANGE = "#F2913D"
RED = "#E5484D"
BLUE = "#4C9AFF"

CLASS_COLORS = {
    "muito_forte": GREEN_DEEP,
    "forte": GREEN,
    "neutro": AMBER,
    "fraco": ORANGE,
    "muito_fraco": RED,
}

CLASS_LABELS = {
    "muito_forte": "VERY STRONG",
    "forte": "STRONG",
    "neutro": "NEUTRAL",
    "fraco": "WEAK",
    "muito_fraco": "VERY WEAK",
}

ACTION_LABELS = {
    "aumentar_forte": "STRONG INCREASE",
    "aumentar": "INCREASE",
    "manter": "HOLD",
    "reduzir": "REDUCE",
    "reduzir_forte": "STRONG REDUCE",
}

ACTION_COLORS = {
    "aumentar_forte": GREEN_DEEP,
    "aumentar": GREEN,
    "manter": AMBER,
    "reduzir": ORANGE,
    "reduzir_forte": RED,
}

INTENSITY_LABELS = {"forte": "strong", "moderada": "moderate", "neutra": "neutral"}

OVERRIDE_LABELS = {
    "logistica": "Logistics",
    "queda_conjunta": "Joint Drop",
    "armadilha_premio": "Premium Trap",
    "competitividade_critica": "Competitiveness",
    "chicago_especulativo": "Chicago Spike",
}

COMPONENT_LABELS = {
    "lineup": "Line-up",
    "premio": "Premium",
    "competitividade": "Competitiveness",
    "demanda": "Demand",
    "cambio": "FX Rate",
}

COMPONENT_WEIGHTS = {
    "lineup": round(SCORING_WEIGHT_LINEUP * 100),
    "premio": round(SCORING_WEIGHT_PREMIUM * 100),
    "competitividade": round(SCORING_WEIGHT_COMPETITIVENESS * 100),
    "demanda": round(SCORING_WEIGHT_DEMAND * 100),
    "cambio": round(SCORING_WEIGHT_CAMBIO * 100),
}

_TEMPLATE = go.layout.Template(
    layout=go.Layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color=TEXT, size=13),
        margin=dict(l=10, r=10, t=36, b=10),
        xaxis=dict(gridcolor=BORDER, zerolinecolor=BORDER, linecolor=BORDER),
        yaxis=dict(gridcolor=BORDER, zerolinecolor=BORDER, linecolor=BORDER),
        colorway=[AMBER, BLUE, GREEN, ORANGE, RED, MUTED],
        hoverlabel=dict(bgcolor=SURFACE_2, bordercolor=BORDER, font_color=TEXT),
        legend=dict(bgcolor="rgba(0,0,0,0)"),
    )
)
pio.templates["basismind"] = _TEMPLATE
pio.templates.default = "basismind"

_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;600;700&display=swap');

html, body, [class*="css"] {{
    font-family: 'Inter', sans-serif;
}}

#MainMenu, footer, [data-testid="stToolbar"] {{ visibility: hidden; }}

.block-container {{ padding-top: 2.2rem; padding-bottom: 4rem; }}

h1, h2, h3 {{ letter-spacing: -0.02em; }}

[data-testid="stSidebar"] {{
    background: #080C12;
    border-right: 1px solid {BORDER};
}}

[data-testid="stMetric"] {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 12px;
    padding: 0.9rem 1.1rem;
}}
[data-testid="stMetricValue"] {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 1.6rem;
}}
[data-testid="stMetricLabel"] {{ color: {MUTED}; }}

.bm-brand {{
    padding: 0.4rem 0 1.1rem 0;
    border-bottom: 1px solid {BORDER};
    margin-bottom: 0.6rem;
}}
.bm-brand .word {{
    font-size: 1.45rem; font-weight: 800; color: {TEXT}; letter-spacing: -0.02em;
}}
.bm-brand .word span {{ color: {AMBER}; }}
.bm-brand .tag {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.68rem; color: {MUTED}; letter-spacing: 0.14em; text-transform: uppercase;
}}

.bm-hero {{
    background: linear-gradient(140deg, {SURFACE} 0%, #0E1420 60%, #11192A 100%);
    border: 1px solid {BORDER};
    border-radius: 16px;
    padding: 2.1rem 2.3rem;
    margin-bottom: 1.4rem;
}}
.bm-hero h1 {{
    margin: 0; font-size: 2.4rem; font-weight: 800; color: {TEXT};
}}
.bm-hero h1 span {{ color: {AMBER}; }}
.bm-hero p {{
    margin: 0.5rem 0 0 0; color: {MUTED}; font-size: 1.05rem; max-width: 46rem;
}}
.bm-chips {{ margin-top: 1.1rem; }}
.bm-chip {{
    display: inline-block;
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.72rem;
    color: {MUTED};
    border: 1px solid {BORDER};
    border-radius: 999px;
    padding: 0.25rem 0.7rem;
    margin-right: 0.45rem;
}}

.bm-card {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 14px;
    padding: 1.2rem 1.4rem;
    height: 100%;
}}
.bm-card .k {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.7rem; color: {AMBER}; letter-spacing: 0.12em; text-transform: uppercase;
}}
.bm-card h4 {{ margin: 0.35rem 0 0.4rem 0; color: {TEXT}; font-size: 1.02rem; }}
.bm-card p {{ margin: 0; color: {MUTED}; font-size: 0.88rem; line-height: 1.45; }}

.bm-action {{
    border-radius: 12px;
    padding: 0.95rem 1.15rem;
    margin-bottom: 0.7rem;
    border: 1px solid {BORDER};
    background: {SURFACE};
    border-left: 4px solid var(--accent);
}}
.bm-action .axis {{
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.68rem; color: {MUTED}; letter-spacing: 0.14em; text-transform: uppercase;
}}
.bm-action .act {{
    font-size: 1.18rem; font-weight: 700; color: var(--accent); margin: 0.1rem 0;
}}
.bm-action .sub {{ font-size: 0.82rem; color: {MUTED}; }}

.bm-ov {{
    display: inline-block;
    font-size: 0.74rem; font-weight: 600;
    border-radius: 999px;
    padding: 0.28rem 0.75rem;
    margin: 0 0.4rem 0.4rem 0;
    border: 1px solid {BORDER};
    color: {MUTED};
    background: {SURFACE};
}}
.bm-ov.on {{
    color: #fff; background: {RED}; border-color: {RED};
}}

.bm-note {{
    border: 1px dashed {BORDER};
    border-radius: 12px;
    padding: 0.8rem 1rem;
    color: {MUTED};
    font-size: 0.86rem;
    background: rgba(232, 184, 75, 0.04);
}}
</style>
"""


def inject_css() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


def sidebar_brand() -> None:
    st.sidebar.markdown(
        """
        <div class="bm-brand">
            <div class="word">🌾 Basis<span>Mind</span></div>
            <div class="tag">Grain Trading Intelligence</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def plot(fig: go.Figure) -> None:
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})


def hero(title_html: str, tagline: str, chips: list[str]) -> None:
    chips_html = "".join(f'<span class="bm-chip">{c}</span>' for c in chips)
    st.markdown(
        f"""
        <div class="bm-hero">
            <h1>{title_html}</h1>
            <p>{tagline}</p>
            <div class="bm-chips">{chips_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def card(kicker: str, title: str, body: str) -> None:
    st.markdown(
        f"""
        <div class="bm-card">
            <div class="k">{kicker}</div>
            <h4>{title}</h4>
            <p>{body}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def action_card(axis: str, acao: str, sub: str) -> None:
    color = ACTION_COLORS.get(acao, AMBER)
    label = ACTION_LABELS.get(acao, acao.upper())
    st.markdown(
        f"""
        <div class="bm-action" style="--accent: {color};">
            <div class="axis">{axis}</div>
            <div class="act">{label}</div>
            <div class="sub">{sub}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def recommendation_cards(report) -> None:
    action_card(
        "Physical position",
        report.recomendacao_fisica["acao"],
        f"sizing {report.recomendacao_fisica['sizing_pct']:+.0f}% · "
        f"{INTENSITY_LABELS[report.recomendacao_fisica['intensidade']]} intensity",
    )
    action_card(
        "Chicago hedge",
        report.recomendacao_hedge["acao"],
        hedge_order_text(report.recomendacao_hedge)
        + f" · {INTENSITY_LABELS[report.recomendacao_hedge['intensidade']]} intensity",
    )


def hedge_order_text(hedge: dict) -> str:
    if hedge["delta_pp"] == 0:
        return f"no order · target {hedge['hedge_alvo_pct']:.0f}%"
    return f"order {hedge['delta_pp']:+.0f}pp → {hedge['hedge_alvo_pct']:.0f}%"


def _driver_label(score: float) -> str:
    if score > SCORING_FISICO_FORTE:
        return "strong"
    if score < SCORING_FISICO_FRACO:
        return "weak"
    return "neutral"


def explain_decision(report: DecisionReport) -> str:
    drivers = sorted(
        ["lineup", "premio", "competitividade"],
        key=lambda k: abs(report.componentes[k]["score"] - 50),
        reverse=True,
    )[:2]
    driver_text = " and ".join(
        f"{COMPONENT_LABELS[k].lower()} ({_driver_label(report.componentes[k]['score'])})"
        for k in drivers
        if _driver_label(report.componentes[k]["score"]) != "neutral"
    )
    sentences = [
        f"Physical score {report.score_fisico:.0f}/100 "
        f"({CLASS_LABELS[report.classificacao].lower()}), "
        + (
            f"driven mostly by {driver_text}."
            if driver_text
            else "with no signal standing out."
        )
    ]

    if report.override_dominante:
        others = [
            OVERRIDE_LABELS[o]
            for o in report.overrides_ativos
            if o != report.override_dominante
        ]
        also = f" ({', '.join(others)} also active)" if others else ""
        sentences.append(
            f"The {OVERRIDE_LABELS[report.override_dominante]} override has priority{also}."
        )

    physical = report.recomendacao_fisica
    sizing = physical["sizing_pct"]
    if sizing > 0:
        physical_move = f"buy or originate {sizing:.0f}% of capacity"
    elif sizing < 0:
        physical_move = f"sell {-sizing:.0f}% of capacity"
    else:
        physical_move = "keep the physical position as it is"
    sentences.append(f"Physical: {ACTION_LABELS[physical['acao']]}, {physical_move}.")

    hedge = report.recomendacao_hedge
    target = hedge["hedge_alvo_pct"]
    delta = hedge["delta_pp"]
    if delta > 0:
        hedge_move = f"sell Chicago futures to lift the hedge from {target - delta:.0f}% to {target:.0f}%"
    elif delta < 0:
        hedge_move = (
            f"buy back Chicago futures to lower the hedge from {target - delta:.0f}% "
            f"to {target:.0f}%"
        )
    else:
        hedge_move = f"no futures order today (desired hedge {target:.0f}%)"
    sentences.append(f"Hedge: {ACTION_LABELS[hedge['acao']]}, {hedge_move}.")

    if report.modulacao_aplicada:
        sentences.append("Book limits flagged or trimmed this call.")

    return " ".join(sentences)


def override_chips(active: list[str]) -> None:
    html = "".join(
        f'<span class="bm-ov {"on" if key in active else ""}">{label}</span>'
        for key, label in OVERRIDE_LABELS.items()
    )
    st.markdown(html, unsafe_allow_html=True)


def note(text: str) -> None:
    st.markdown(f'<div class="bm-note">{text}</div>', unsafe_allow_html=True)


def score_gauge(score: float, classificacao: str, height: int = 260) -> go.Figure:
    color = CLASS_COLORS.get(classificacao, AMBER)
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=score,
            number=dict(
                font=dict(family="JetBrains Mono, monospace", size=44, color=TEXT),
                valueformat=".0f",
            ),
            title=dict(
                text=CLASS_LABELS.get(classificacao, classificacao.upper()),
                font=dict(size=15, color=color),
            ),
            gauge=dict(
                axis=dict(range=[0, 100], tickcolor=MUTED, tickfont=dict(size=10)),
                bar=dict(color=color, thickness=0.32),
                bgcolor=SURFACE_2,
                borderwidth=0,
                steps=[
                    dict(
                        range=[0, SCORING_FISICO_MUITO_FRACO],
                        color="rgba(229, 72, 77, 0.28)",
                    ),
                    dict(
                        range=[SCORING_FISICO_MUITO_FRACO, SCORING_FISICO_FRACO],
                        color="rgba(242, 145, 61, 0.22)",
                    ),
                    dict(
                        range=[SCORING_FISICO_FRACO, SCORING_FISICO_FORTE],
                        color="rgba(232, 184, 75, 0.14)",
                    ),
                    dict(
                        range=[SCORING_FISICO_FORTE, SCORING_FISICO_MUITO_FORTE],
                        color="rgba(47, 191, 113, 0.20)",
                    ),
                    dict(
                        range=[SCORING_FISICO_MUITO_FORTE, 100],
                        color="rgba(26, 158, 92, 0.30)",
                    ),
                ],
            ),
        )
    )
    fig.update_layout(height=height, margin=dict(l=24, r=24, t=44, b=8))
    return fig


def effective_weights(freight_is_abnormal: bool = False) -> dict[str, float]:
    weights = {
        "lineup": SCORING_WEIGHT_LINEUP,
        "premio": SCORING_WEIGHT_PREMIUM,
        "competitividade": SCORING_WEIGHT_COMPETITIVENESS
        * (FREIGHT_ABNORMAL_WEIGHT_MODIFIER if freight_is_abnormal else 1.0),
        "demanda": SCORING_WEIGHT_DEMAND,
        "cambio": SCORING_WEIGHT_CAMBIO,
    }
    total = sum(weights.values())
    return {key: weight / total for key, weight in weights.items()}


def override_changed_action(
    inputs: MarketInputs, book: BookState | None = None
) -> bool:
    hedge_book = dict(
        hedge_atual_pct=book.hedge_atual_pct if book else DEFAULT_HEDGE_META_PCT,
        hedge_meta_pct=book.hedge_meta_pct if book else DEFAULT_HEDGE_META_PCT,
        banda_hedge_pp=book.banda_hedge_pp if book else HEDGE_BANDA_PP,
    )
    scoring = compute_scoring(
        dt=inputs.dt,
        var_semanal_lineup=inputs.var_semanal_lineup,
        percentil_premium=inputs.percentil_premium,
        spread_adjusted=inputs.spread_adjusted,
        z_pace=inputs.z_pace,
        var_cambio_5d=inputs.var_cambio_5d,
        chicago_percentile=inputs.chicago_percentile,
        chicago_is_spike=inputs.chicago_is_spike,
        competitiveness_weight_modifier=(
            FREIGHT_ABNORMAL_WEIGHT_MODIFIER if inputs.freight_is_abnormal else 1.0
        ),
        **hedge_book,
    )
    evaluation = evaluate_overrides(
        var_semanal_lineup=inputs.var_semanal_lineup,
        percentil_premium=inputs.percentil_premium,
        spread_adjusted=inputs.spread_adjusted,
        logistics_flag_active=inputs.logistics_flag_active,
        logistics_reason=inputs.logistics_reason,
        is_speculative_spike=inputs.chicago_is_spike,
        narrativa_confirmada=inputs.narrativa_confirmada,
        original_physical=scoring.physical,
        original_hedge=scoring.hedge,
        **hedge_book,
    )
    return (
        evaluation.final_physical != evaluation.original_physical
        or evaluation.final_hedge != evaluation.original_hedge
    )


def contribution_waterfall(
    componentes: dict,
    score: float,
    height: int = 300,
    freight_is_abnormal: bool = False,
) -> go.Figure:
    weights = effective_weights(freight_is_abnormal)
    names = [COMPONENT_LABELS[k] for k in weights]
    contributions = [componentes[k]["score"] * weights[k] for k in weights]
    fig = go.Figure(
        go.Waterfall(
            orientation="v",
            x=names + ["Score"],
            y=contributions + [score],
            measure=["relative"] * len(names) + ["total"],
            text=[f"{v:.1f}" for v in contributions] + [f"{score:.1f}"],
            textposition="outside",
            textfont=dict(family="JetBrains Mono, monospace", size=12),
            connector=dict(line=dict(color=BORDER, width=1)),
            increasing=dict(marker=dict(color=BLUE)),
            totals=dict(marker=dict(color=AMBER)),
        )
    )
    fig.update_layout(
        height=height,
        yaxis=dict(range=[0, 105], title=None),
        showlegend=False,
        title=dict(
            text="weight x component score = contribution",
            font=dict(size=12, color=MUTED),
        ),
    )
    return fig
