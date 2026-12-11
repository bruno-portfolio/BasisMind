import json
from datetime import date

import pytest

from basismind.book import BookState
from basismind.engine import (
    DecisionEngine,
    MarketInputs,
    check_triggers,
    run_decision_engine,
)

OPPORTUNITY = dict(
    var_semanal_lineup=15.0,
    percentil_premium=82.0,
    spread_adjusted=-18.0,
    z_pace=1.2,
    var_cambio_5d=-2.0,
)

WEAK = dict(
    var_semanal_lineup=-8.0,
    percentil_premium=30.0,
    z_pace=-1.5,
    var_cambio_5d=3.0,
)


def make_inputs(**overrides):
    defaults = dict(
        dt=date(2024, 5, 15),
        var_semanal_lineup=8.0,
        percentil_premium=72.0,
        spread_adjusted=5.0,
        z_pace=0.5,
        var_cambio_5d=-0.8,
        chicago_percentile=65.0,
        chicago_is_spike=False,
        logistics_flag_active=False,
        logistics_reason=None,
    )
    defaults.update(overrides)
    return MarketInputs(**defaults)


def make_book(exposicao=30.0, hedge_atual=45.0):
    return BookState(
        exposicao_fisica_pct=exposicao,
        limite_long_pct=80.0,
        limite_short_pct=-50.0,
        hedge_atual_pct=hedge_atual,
        hedge_meta_pct=60.0,
    )


class TestCheckTriggers:
    def test_variacao_de_lineup_acima_do_limite_dispara(self):
        result = check_triggers(35.0, 10.0, None, False, None)
        assert result.lineup_triggered
        assert result.any_triggered

    def test_movimento_de_premio_dispara(self):
        result = check_triggers(None, None, 2.5, False, None)
        assert result.premium_triggered

    def test_chicago_dispara(self):
        result = check_triggers(None, None, None, False, 6.0)
        assert result.chicago_triggered

    def test_sem_dados_nao_dispara(self):
        result = check_triggers(None, None, None, False, None)
        assert not result.any_triggered
        assert result.triggered_reasons == []


class TestRunDecisionEngine:
    def test_cenario_neutro(self):
        report = run_decision_engine(make_inputs())
        assert report.score_fisico == pytest.approx(64.8, abs=0.1)
        assert report.classificacao == "neutro"
        assert report.recomendacao_fisica["acao"] == "manter"
        assert report.recomendacao_hedge["acao"] == "aumentar"
        assert report.overrides_ativos == []
        assert not report.modulacao_aplicada

    def test_cenario_oportunidade(self):
        inputs = make_inputs(
            dt=date(2024, 6, 1), chicago_percentile=70.0, **OPPORTUNITY
        )
        report = run_decision_engine(inputs, make_book())
        assert report.score_fisico == pytest.approx(91.3, abs=0.1)
        assert report.classificacao == "muito_forte"
        assert report.recomendacao_fisica["acao"] == "aumentar_forte"
        assert report.recomendacao_fisica["sizing_pct"] == 25.0

    def test_override_armadilha_domina_score(self):
        inputs = make_inputs(var_semanal_lineup=-12.0, percentil_premium=85.0)
        report = run_decision_engine(inputs)
        assert "armadilha_premio" in report.overrides_ativos
        assert report.override_dominante == "armadilha_premio"
        assert report.recomendacao_fisica["acao"] == "reduzir_forte"

    def test_frete_anormal_reduz_peso_da_competitividade(self):
        base = run_decision_engine(make_inputs(spread_adjusted=-18.0))
        abnormal = run_decision_engine(
            make_inputs(spread_adjusted=-18.0, freight_is_abnormal=True)
        )
        assert abnormal.score_fisico < base.score_fisico
        assert "Frete anormal" in abnormal.justificativa

    def test_frete_normal_nao_altera_score(self):
        base = run_decision_engine(make_inputs())
        explicit = run_decision_engine(make_inputs(freight_is_abnormal=False))
        assert explicit.score_fisico == base.score_fisico
        assert "Frete anormal" not in explicit.justificativa

    def test_book_no_limite_long_modula_recomendacao(self):
        inputs = make_inputs(**OPPORTUNITY)
        book = make_book(exposicao=80.0, hedge_atual=60.0)
        report = run_decision_engine(inputs, book)
        assert report.modulacao_aplicada
        assert report.recomendacao_fisica["acao"] == "manter"
        assert report.recomendacao_fisica["sizing_pct"] == 0.0

    def test_sizing_efetivo_limitado_pelo_headroom(self):
        inputs = make_inputs(**OPPORTUNITY)
        report = run_decision_engine(inputs, make_book(exposicao=70.0))
        assert report.recomendacao_fisica["sizing_pct"] == 10.0

    def test_json_round_trip(self):
        report = run_decision_engine(make_inputs())
        data = json.loads(report.to_json())
        assert data["data_referencia"] == "2024-05-15"
        assert data["score_fisico"] == 64.8
        assert set(data["componentes"]) == {
            "lineup",
            "premio",
            "competitividade",
            "demanda",
            "cambio",
        }

    def test_competitividade_nao_afrouxa_score_muito_fraco(self):
        report = run_decision_engine(make_inputs(spread_adjusted=16.0, **WEAK))
        assert report.score_fisico == pytest.approx(16.5, abs=0.1)
        assert report.override_dominante == "competitividade_critica"
        assert report.recomendacao_fisica["acao"] == "reduzir_forte"
        assert report.recomendacao_fisica["sizing_pct"] == -25.0

    def test_spike_nao_cancela_venda_com_score_muito_fraco(self):
        inputs = make_inputs(spread_adjusted=10.0, chicago_is_spike=True, **WEAK)
        report = run_decision_engine(inputs)
        assert report.score_fisico == pytest.approx(19.5, abs=0.1)
        assert report.recomendacao_fisica["acao"] == "reduzir_forte"

    def test_spike_bloqueia_compra_com_score_forte(self):
        report = run_decision_engine(make_inputs(chicago_is_spike=True, **OPPORTUNITY))
        assert report.score_fisico >= 65.0
        assert report.recomendacao_fisica["acao"] == "manter"

    def test_spike_com_logistica_mantem_hedge_do_spike(self):
        inputs = make_inputs(
            chicago_percentile=30.0,
            chicago_is_spike=True,
            logistics_flag_active=True,
        )
        report = run_decision_engine(inputs, make_book())
        assert report.override_dominante == "logistica"
        assert report.recomendacao_hedge["acao"] == "aumentar_forte"
        assert report.recomendacao_hedge["hedge_alvo_pct"] == 80.0
        assert report.recomendacao_hedge["delta_pp"] == 35.0

    def test_sizing_cortado_pelo_book_reporta_modulacao(self):
        inputs = make_inputs(**OPPORTUNITY)
        report = run_decision_engine(inputs, make_book(exposicao=79.0))
        assert report.recomendacao_fisica["acao"] == "aumentar_forte"
        assert report.recomendacao_fisica["sizing_pct"] == 1.0
        assert report.modulacao_aplicada
        assert report.modulacao_razao == (
            "Sizing limitado pelo headroom do book (25.0% -> 1.0%)"
        )

    def test_hedge_acima_da_meta_reduz_ate_o_alvo(self):
        report = run_decision_engine(make_inputs(), make_book(hedge_atual=85.0))
        assert report.recomendacao_hedge["acao"] == "reduzir"
        assert report.recomendacao_hedge["hedge_alvo_pct"] == 70.0
        assert report.recomendacao_hedge["delta_pp"] == -15.0
        assert not report.modulacao_aplicada

    def test_exposicao_acima_do_limite_long_e_reportada(self):
        report = run_decision_engine(make_inputs(), make_book(exposicao=95.0))
        assert report.recomendacao_fisica["acao"] == "manter"
        assert report.recomendacao_fisica["sizing_pct"] == 0.0
        assert report.modulacao_aplicada
        assert report.modulacao_razao == (
            "Exposicao acima do limite long (95.0% vs limite 80.0%)"
        )

    def test_exposicao_abaixo_do_limite_short_e_reportada(self):
        report = run_decision_engine(make_inputs(), make_book(exposicao=-60.0))
        assert report.recomendacao_fisica["acao"] == "manter"
        assert report.recomendacao_fisica["sizing_pct"] == 0.0
        assert report.modulacao_aplicada
        assert report.modulacao_razao == (
            "Exposicao abaixo do limite short (-60.0% vs limite -50.0%)"
        )

    def test_exposicao_dentro_dos_limites_nao_modula(self):
        for exposicao in (-50.0, 0.0, 80.0):
            report = run_decision_engine(make_inputs(), make_book(exposicao=exposicao))
            assert report.recomendacao_fisica["acao"] == "manter"
            assert not report.modulacao_aplicada
            assert report.modulacao_razao is None

    def test_meta_do_book_chega_ao_scoring_e_ao_spike(self):
        book = BookState(0.0, 80.0, -50.0, hedge_atual_pct=40.0, hedge_meta_pct=40.0)
        sem_spike = run_decision_engine(make_inputs(chicago_percentile=50.0), book)
        com_spike = run_decision_engine(
            make_inputs(chicago_percentile=50.0, chicago_is_spike=True), book
        )
        assert sem_spike.recomendacao_hedge["hedge_alvo_pct"] == 40.0
        assert sem_spike.recomendacao_hedge["acao"] == "manter"
        assert com_spike.recomendacao_hedge["hedge_alvo_pct"] == 60.0
        assert com_spike.recomendacao_hedge["delta_pp"] == 20.0

    def test_spike_com_hedge_acima_do_alvo_mantem(self):
        inputs = make_inputs(chicago_percentile=50.0, chicago_is_spike=True)
        report = run_decision_engine(inputs, make_book(hedge_atual=100.0))
        assert report.recomendacao_hedge == {
            "acao": "manter",
            "intensidade": "neutra",
            "delta_pp": 0.0,
            "hedge_alvo_pct": 80.0,
        }

    def test_book_padrao_nasce_com_hedge_na_meta(self):
        report = run_decision_engine(make_inputs(chicago_percentile=50.0))
        assert DecisionEngine().book.hedge_atual_pct == 60.0
        assert report.recomendacao_hedge == {
            "acao": "manter",
            "intensidade": "neutra",
            "delta_pp": 0.0,
            "hedge_alvo_pct": 60.0,
        }


class TestDecisionEngineClass:
    def test_guarda_ultimo_relatorio(self):
        engine = DecisionEngine()
        assert engine.last_report is None
        report = engine.run(make_inputs())
        assert engine.last_report is report

    def test_update_book(self):
        engine = DecisionEngine()
        new_book = make_book(exposicao=50.0)
        engine.update_book(new_book)
        assert engine.book is new_book
