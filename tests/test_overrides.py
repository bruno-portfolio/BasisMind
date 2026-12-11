from basismind.overrides import (
    OverrideType,
    check_armadilha_premio,
    check_chicago_especulativo,
    check_competitividade_critica,
    check_logistica,
    check_queda_conjunta,
    evaluate_overrides,
    get_override_justification,
)
from basismind.scoring import (
    HedgeRecommendation,
    HedgeResult,
    Intensity,
    PhysicalRecommendation,
    PhysicalResult,
)

NEUTRAL_PHYSICAL = PhysicalResult(
    recommendation=PhysicalRecommendation.MANTER,
    intensity=Intensity.NEUTRA,
    sizing_pct=0.0,
)
NEUTRAL_HEDGE = HedgeResult(
    recommendation=HedgeRecommendation.MANTER,
    intensity=Intensity.NEUTRA,
    delta_pp=0.0,
    hedge_alvo_pct=60.0,
)

TRIPLE_OVERRIDE = dict(
    var_semanal_lineup=-15.0,
    percentil_premium=25.0,
    spread_adjusted=20.0,
    logistics_flag_active=True,
    logistics_reason="greve",
)


def evaluate(**overrides):
    defaults = dict(
        var_semanal_lineup=5.0,
        percentil_premium=50.0,
        spread_adjusted=0.0,
        logistics_flag_active=False,
        logistics_reason=None,
        is_speculative_spike=False,
        narrativa_confirmada=False,
        original_physical=NEUTRAL_PHYSICAL,
        original_hedge=NEUTRAL_HEDGE,
    )
    defaults.update(overrides)
    return evaluate_overrides(**defaults)


class TestQuedaConjunta:
    def test_lineup_caindo_e_premio_baixo_ativa(self):
        override = check_queda_conjunta(-12.0, 30.0)
        assert override is not None
        assert override.type == OverrideType.QUEDA_CONJUNTA
        assert override.physical_action.recommendation == PhysicalRecommendation.REDUZIR

    def test_premio_acima_do_limite_nao_ativa(self):
        assert check_queda_conjunta(-12.0, 45.0) is None

    def test_lineup_acima_do_limite_nao_ativa(self):
        assert check_queda_conjunta(-8.0, 30.0) is None

    def test_sem_dado_de_lineup_nao_ativa(self):
        assert check_queda_conjunta(None, 30.0) is None


class TestArmadilhaPremio:
    def test_premio_alto_com_lineup_caindo_ativa(self):
        override = check_armadilha_premio(-12.0, 85.0)
        assert override is not None
        assert override.type == OverrideType.ARMADILHA_PREMIO
        assert (
            override.physical_action.recommendation
            == PhysicalRecommendation.REDUZIR_FORTE
        )

    def test_premio_no_limite_nao_ativa(self):
        assert check_armadilha_premio(-12.0, 80.0) is None


class TestLogistica:
    def test_flag_ativa_com_motivo(self):
        override = check_logistica(True, "greve nos portos")
        assert override is not None
        assert override.reason == "greve nos portos"
        assert override.priority == 1

    def test_flag_ativa_sem_motivo_usa_default(self):
        override = check_logistica(True, None)
        assert override is not None
        assert override.reason == "Restricao logistica ativa"

    def test_flag_inativa(self):
        assert check_logistica(False) is None


class TestChicagoEspeculativo:
    def test_spike_sem_narrativa_ativa(self):
        override = check_chicago_especulativo(True, False)
        assert override is not None
        assert override.physical_action.recommendation == PhysicalRecommendation.MANTER
        assert override.hedge_inclinacao_pp == 20.0

    def test_spike_com_narrativa_confirmada_nao_ativa(self):
        assert check_chicago_especulativo(True, True) is None

    def test_sem_spike_nao_ativa(self):
        assert check_chicago_especulativo(False, False) is None


class TestCompetitividadeCritica:
    def test_spread_acima_do_limite_ativa(self):
        override = check_competitividade_critica(16.0)
        assert override is not None
        assert override.type == OverrideType.COMPETITIVIDADE_CRITICA

    def test_spread_no_limite_nao_ativa(self):
        assert check_competitividade_critica(15.0) is None


class TestEvaluateOverrides:
    def test_sem_condicoes_nao_ha_override(self):
        evaluation = evaluate()
        assert not evaluation.has_override
        assert evaluation.final_physical == NEUTRAL_PHYSICAL
        assert evaluation.final_hedge == NEUTRAL_HEDGE

    def test_logistica_domina_outros_overrides(self):
        evaluation = evaluate(**TRIPLE_OVERRIDE)
        assert evaluation.dominant_override.type == OverrideType.LOGISTICA
        assert len(evaluation.active_overrides) == 3
        assert (
            evaluation.final_physical.recommendation
            == PhysicalRecommendation.REDUZIR_FORTE
        )
        assert evaluation.final_hedge == NEUTRAL_HEDGE

    def test_justificativa_lista_overrides_secundarios(self):
        justification = get_override_justification(evaluate(**TRIPLE_OVERRIDE))
        assert "LOGISTICA" in justification
        assert "queda_conjunta" in justification

    def test_spike_com_logistica_compoe_hedge_do_spike(self):
        evaluation = evaluate(
            logistics_flag_active=True,
            is_speculative_spike=True,
            original_hedge=HedgeResult(
                recommendation=HedgeRecommendation.REDUZIR,
                intensity=Intensity.MODERADA,
                delta_pp=-10.0,
                hedge_alvo_pct=50.0,
            ),
        )
        assert evaluation.dominant_override.type == OverrideType.LOGISTICA
        assert (
            evaluation.final_physical.recommendation
            == PhysicalRecommendation.REDUZIR_FORTE
        )
        assert (
            evaluation.final_hedge.recommendation == HedgeRecommendation.AUMENTAR_FORTE
        )
        assert evaluation.final_hedge.delta_pp == 20.0
        assert evaluation.final_hedge.hedge_alvo_pct == 80.0

    def test_spike_dentro_da_banda_sobe_o_alvo_sem_ordem(self):
        evaluation = evaluate(is_speculative_spike=True, hedge_atual_pct=75.0)
        assert evaluation.final_hedge.recommendation == HedgeRecommendation.MANTER
        assert evaluation.final_hedge.delta_pp == 0.0
        assert evaluation.final_hedge.hedge_alvo_pct == 80.0

    def test_spike_nao_baixa_alvo_mais_alto(self):
        alvo_alto = HedgeResult(
            recommendation=HedgeRecommendation.AUMENTAR_FORTE,
            intensity=Intensity.FORTE,
            delta_pp=20.0,
            hedge_alvo_pct=80.0,
        )
        evaluation = evaluate(is_speculative_spike=True, original_hedge=alvo_alto)
        assert evaluation.final_hedge == alvo_alto

    def test_spike_com_override_fisico_de_prioridade_maior(self):
        evaluation = evaluate(
            var_semanal_lineup=-12.0,
            percentil_premium=30.0,
            is_speculative_spike=True,
        )
        assert evaluation.dominant_override.type == OverrideType.QUEDA_CONJUNTA
        assert (
            evaluation.final_physical.recommendation == PhysicalRecommendation.REDUZIR
        )
        assert evaluation.final_physical.sizing_pct == -20.0
        assert evaluation.final_hedge.delta_pp == 20.0

    def test_override_nao_afrouxa_score_reduzir_forte(self):
        score_physical = PhysicalResult(
            recommendation=PhysicalRecommendation.REDUZIR_FORTE,
            intensity=Intensity.FORTE,
            sizing_pct=-25.0,
        )
        evaluation = evaluate(spread_adjusted=16.0, original_physical=score_physical)
        assert evaluation.has_override
        assert evaluation.final_physical == score_physical

    def test_spike_nao_cancela_venda_do_score(self):
        score_physical = PhysicalResult(
            recommendation=PhysicalRecommendation.REDUZIR_FORTE,
            intensity=Intensity.FORTE,
            sizing_pct=-25.0,
        )
        evaluation = evaluate(
            is_speculative_spike=True, original_physical=score_physical
        )
        assert evaluation.final_physical == score_physical

    def test_spike_bloqueia_compra_do_score(self):
        evaluation = evaluate(
            is_speculative_spike=True,
            original_physical=PhysicalResult(
                recommendation=PhysicalRecommendation.AUMENTAR,
                intensity=Intensity.MODERADA,
                sizing_pct=15.0,
            ),
        )
        assert evaluation.final_physical.recommendation == PhysicalRecommendation.MANTER
        assert evaluation.final_physical.sizing_pct == 0.0
