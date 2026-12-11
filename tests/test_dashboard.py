import sys
from datetime import date
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from basismind.config import FREIGHT_ABNORMAL_WEIGHT_MODIFIER
from basismind.engine import DecisionEngine, MarketInputs
from basismind.scoring import ComponentScores, compute_score_fisico

DASHBOARD = Path(__file__).resolve().parent.parent / "dashboard"
sys.path.insert(0, str(DASHBOARD))

import data  # noqa: E402
import ui  # noqa: E402

PAGES = [
    "views/home.py",
    "views/engine.py",
    "views/simulator.py",
    "views/market.py",
    "views/analysis.py",
    "views/docs.py",
]


@pytest.mark.parametrize("page", PAGES)
def test_page_runs_without_exception(page):
    at = AppTest.from_file(str(DASHBOARD / "app.py"), default_timeout=60)
    at.run()
    at.switch_page(page)
    at.run()
    assert not at.exception


@pytest.mark.parametrize("freight_is_abnormal", [False, True])
def test_waterfall_bars_sum_to_score(freight_is_abnormal):
    components = ComponentScores(
        lineup=50.0, premium=50.0, competitiveness=100.0, demand=50.0, cambio=50.0
    )
    score = compute_score_fisico(
        components,
        FREIGHT_ABNORMAL_WEIGHT_MODIFIER if freight_is_abnormal else 1.0,
    )
    componentes = {
        "lineup": {"score": components.lineup},
        "premio": {"score": components.premium},
        "competitividade": {"score": components.competitiveness},
        "demanda": {"score": components.demand},
        "cambio": {"score": components.cambio},
    }
    fig = ui.contribution_waterfall(
        componentes, score, freight_is_abnormal=freight_is_abnormal
    )
    assert sum(fig.data[0].y[:-1]) == pytest.approx(score)


def test_joint_drop_scenario_takes_override_action():
    inputs = MarketInputs(
        dt=date(2024, 4, 20),
        logistics_reason=None,
        **data.SCENARIO_VALUES["Joint drop"],
    )
    report = DecisionEngine().run(inputs)
    assert report.score_fisico > 20
    assert report.override_dominante == "queda_conjunta"
    assert report.recomendacao_fisica["acao"] == "reduzir"
    assert report.recomendacao_fisica["sizing_pct"] == -20.0
    assert ui.override_changed_action(inputs)


@pytest.mark.parametrize(
    "hedge_atual,expected",
    [
        (60.0, "gap +20.0pp clears the ±10pp band"),
        (75.0, "gap +5.0pp is inside the ±10pp band"),
    ],
)
def test_simulator_band_follows_current_hedge(hedge_atual, expected):
    at = AppTest.from_file(str(DASHBOARD / "app.py"), default_timeout=60)
    at.run()
    at.session_state["chicago_percentile"] = 85.0
    at.session_state["hedge_atual_pct"] = hedge_atual
    at.switch_page("views/simulator.py")
    at.run()
    assert not at.exception
    assert expected in at.caption[-1].value


@pytest.mark.parametrize(
    "scenario,expected",
    [
        (
            "Export boom",
            [
                "Physical score 91/100 (very strong)",
                "line-up (strong)",
                "STRONG INCREASE, buy or originate 25% of capacity",
                "sell Chicago futures to lift the hedge from 60% to 73%",
            ],
        ),
        (
            "Joint drop",
            [
                "The Joint Drop override has priority",
                "REDUCE, sell 20% of capacity",
                "no futures order today (desired hedge 53%)",
            ],
        ),
    ],
)
def test_explain_decision_in_english(scenario, expected):
    inputs = MarketInputs(
        dt=date(2024, 5, 1), logistics_reason=None, **data.SCENARIO_VALUES[scenario]
    )
    text = ui.explain_decision(DecisionEngine().run(inputs))
    for fragment in expected:
        assert fragment in text
    for portuguese in ("Fisico", "Drivers:", "Recomendacao", "OVERRIDE ATIVO", "|"):
        assert portuguese not in text


def test_history_page_runs_without_exception():
    at = AppTest.from_file(str(DASHBOARD / "app.py"), default_timeout=60)
    at.run()
    at.switch_page("views/history.py")
    at.run()
    assert not at.exception


def test_simulated_history_is_stable_and_bounded():
    days = data.simulate_decisions(data.generate_6y_history(seed=42))
    rerun = data.simulate_decisions(data.generate_6y_history(seed=42))
    assert [(h, r.to_dict()) for h, r in days] == [(h, r.to_dict()) for h, r in rerun]
    held = [data.DEFAULT_HEDGE_META_PCT] + [h for h, _ in days]
    for before, after, (_, report) in zip(held, held[1:], days):
        assert 0.0 <= after <= 100.0
        if report.recomendacao_hedge["delta_pp"] == 0:
            assert after == before
    years = len({r.data_referencia.year for _, r in days})
    actions = [r.recomendacao_fisica["acao"] for _, r in days]
    orders = sum(r.recomendacao_hedge["delta_pp"] != 0 for _, r in days)
    assert len(days) == 522
    assert orders / years <= 22
    assert sum(a != b for a, b in zip(actions, actions[1:])) / years <= 61
