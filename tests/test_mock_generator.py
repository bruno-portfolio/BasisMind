import sys
from pathlib import Path
from statistics import fmean

import pytest
from basismind.config import LOGISTICS_LOADING_RATE_MIN
from basismind.engine import run_decision_engine
from basismind.mock_generator import generate_6y_history
from basismind.overrides import OverrideType

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "dashboard"))

import data  # noqa: E402


@pytest.fixture(scope="module")
def history():
    return generate_6y_history(seed=42)


@pytest.fixture(scope="module")
def last_two_years(history):
    start = next(i for i, d in enumerate(history) if d.date.year >= 2023)
    return [
        (data.derive_market_inputs(history[: i + 1]), history[i])
        for i in range(start, len(history))
    ]


@pytest.fixture(scope="module")
def reports(last_two_years):
    return [run_decision_engine(inputs) for inputs, _ in last_two_years]


def _month_turn_ratio(history, field):
    turn, inside = [], []
    for previous, current in zip(history, history[1:]):
        change = abs(getattr(current, field) / getattr(previous, field) - 1)
        (turn if current.date.month != previous.date.month else inside).append(change)
    return fmean(turn) / fmean(inside)


def _episodes(flags):
    return sum(1 for before, now in zip([False] + flags, flags) if now and not before)


@pytest.mark.parametrize("field", ["premium_paranagua", "lineup_liquido"])
def test_seasonality_has_no_step_at_month_turn(history, field):
    assert _month_turn_ratio(history, field) < 1.5


def test_generator_is_deterministic_by_seed(history):
    assert generate_6y_history(seed=42) == history
    assert generate_6y_history(seed=7) != history


@pytest.mark.parametrize("override", list(OverrideType))
def test_each_override_is_an_exception(reports, override):
    flags = [override.value in r.overrides_ativos for r in reports]
    years = len(reports) / 261

    assert 0.5 <= _episodes(flags) / years <= 2.5


def test_overrides_and_lineup_saturation_are_rare(reports):
    with_override = sum(1 for r in reports if r.overrides_ativos)
    saturated = sum(1 for r in reports if r.componentes["lineup"]["score"] in (0, 100))

    assert with_override / len(reports) < 0.10
    assert saturated / len(reports) < 0.15


def test_logistics_flag_comes_from_loading_rate(last_two_years):
    for inputs, day in last_two_years:
        assert inputs.logistics_flag_active == (
            day.taxa_embarque < LOGISTICS_LOADING_RATE_MIN
        )


def test_demand_z_uses_one_value_per_week_from_five_prior_years(history, monkeypatch):
    week = history[-1].date.isocalendar()[:2]
    assert {
        d.exports_weekly_tons for d in history if d.date.isocalendar()[:2] == week
    } == {history[-1].exports_weekly_tons}

    bases = []
    original = data.calculate_z_pace

    def spy(exports_weekly, historical_same_week):
        bases.append(historical_same_week)
        return original(exports_weekly, historical_same_week)

    monkeypatch.setattr(data, "calculate_z_pace", spy)
    data.derive_market_inputs(history)

    assert len(bases[0]) == 5
