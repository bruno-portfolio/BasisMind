from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from .config import (
    LINEUP_DROP_OVERRIDE_THRESHOLD,
    PREMIUM_THRESHOLD_BAIXO,
    PREMIUM_THRESHOLD_ALTO,
    CRITICAL_SPREAD_THRESHOLD,
    DEFAULT_HEDGE_META_PCT,
)
from .scoring import (
    HEDGE_BANDA_PP,
    HEDGE_INCLINACAO_MAX_PP,
    PhysicalRecommendation,
    HedgeRecommendation,
    Intensity,
    PhysicalResult,
    HedgeResult,
    compute_hedge_alvo,
    compute_hedge_order,
)


class OverrideType(Enum):
    LOGISTICA = "logistica"
    QUEDA_CONJUNTA = "queda_conjunta"
    ARMADILHA_PREMIO = "armadilha_premio"
    COMPETITIVIDADE_CRITICA = "competitividade_critica"
    CHICAGO_ESPECULATIVO = "chicago_especulativo"


OVERRIDE_PRIORITY: dict[OverrideType, int] = {
    OverrideType.LOGISTICA: 1,
    OverrideType.QUEDA_CONJUNTA: 2,
    OverrideType.ARMADILHA_PREMIO: 3,
    OverrideType.COMPETITIVIDADE_CRITICA: 4,
    OverrideType.CHICAGO_ESPECULATIVO: 5,
}


@dataclass(frozen=True)
class Override:
    type: OverrideType
    reason: str
    physical_action: PhysicalResult | None
    hedge_inclinacao_pp: float | None
    priority: int

    @property
    def affects_physical(self) -> bool:
        return self.physical_action is not None

    @property
    def affects_hedge(self) -> bool:
        return self.hedge_inclinacao_pp is not None


@dataclass(frozen=True)
class OverrideEvaluation:
    active_overrides: tuple[Override, ...]
    dominant_override: Override | None
    original_physical: PhysicalResult
    original_hedge: HedgeResult
    final_physical: PhysicalResult
    final_hedge: HedgeResult

    @property
    def has_override(self) -> bool:
        return self.dominant_override is not None


def check_queda_conjunta(
    var_semanal_lineup: float | None,
    percentil_premium: float,
) -> Override | None:
    if var_semanal_lineup is None:
        return None

    lineup_caindo = var_semanal_lineup < LINEUP_DROP_OVERRIDE_THRESHOLD
    premio_baixo = percentil_premium < PREMIUM_THRESHOLD_BAIXO

    if lineup_caindo and premio_baixo:
        return Override(
            type=OverrideType.QUEDA_CONJUNTA,
            reason=f"Line-up caindo ({var_semanal_lineup:.1f}%) e premio baixo (percentil {percentil_premium:.0f})",
            physical_action=PhysicalResult(
                recommendation=PhysicalRecommendation.REDUZIR,
                intensity=Intensity.FORTE,
                sizing_pct=-20.0,
            ),
            hedge_inclinacao_pp=None,
            priority=OVERRIDE_PRIORITY[OverrideType.QUEDA_CONJUNTA],
        )
    return None


def check_armadilha_premio(
    var_semanal_lineup: float | None,
    percentil_premium: float,
) -> Override | None:
    if var_semanal_lineup is None:
        return None

    lineup_caindo = var_semanal_lineup < LINEUP_DROP_OVERRIDE_THRESHOLD
    premio_alto = percentil_premium > PREMIUM_THRESHOLD_ALTO

    if lineup_caindo and premio_alto:
        return Override(
            type=OverrideType.ARMADILHA_PREMIO,
            reason=f"Premio alto (percentil {percentil_premium:.0f}) mas line-up caindo ({var_semanal_lineup:.1f}%)",
            physical_action=PhysicalResult(
                recommendation=PhysicalRecommendation.REDUZIR_FORTE,
                intensity=Intensity.FORTE,
                sizing_pct=-25.0,
            ),
            hedge_inclinacao_pp=None,
            priority=OVERRIDE_PRIORITY[OverrideType.ARMADILHA_PREMIO],
        )
    return None


def check_logistica(
    logistics_flag_active: bool,
    logistics_reason: str | None = None,
) -> Override | None:
    if logistics_flag_active:
        reason = logistics_reason or "Restricao logistica ativa"
        return Override(
            type=OverrideType.LOGISTICA,
            reason=reason,
            physical_action=PhysicalResult(
                recommendation=PhysicalRecommendation.REDUZIR_FORTE,
                intensity=Intensity.FORTE,
                sizing_pct=-30.0,
            ),
            hedge_inclinacao_pp=None,
            priority=OVERRIDE_PRIORITY[OverrideType.LOGISTICA],
        )
    return None


def check_chicago_especulativo(
    is_speculative_spike: bool,
    narrativa_confirmada: bool = False,
) -> Override | None:
    if is_speculative_spike and not narrativa_confirmada:
        return Override(
            type=OverrideType.CHICAGO_ESPECULATIVO,
            reason="Spike especulativo em Chicago (>5% em 5d) sem narrativa confirmada",
            physical_action=PhysicalResult(
                recommendation=PhysicalRecommendation.MANTER,
                intensity=Intensity.MODERADA,
                sizing_pct=0.0,
            ),
            hedge_inclinacao_pp=HEDGE_INCLINACAO_MAX_PP,
            priority=OVERRIDE_PRIORITY[OverrideType.CHICAGO_ESPECULATIVO],
        )
    return None


def check_competitividade_critica(
    spread_adjusted: float,
) -> Override | None:
    if spread_adjusted > CRITICAL_SPREAD_THRESHOLD:
        return Override(
            type=OverrideType.COMPETITIVIDADE_CRITICA,
            reason=f"Brasil nao-competitivo (spread +{spread_adjusted:.1f} USD/ton)",
            physical_action=PhysicalResult(
                recommendation=PhysicalRecommendation.REDUZIR,
                intensity=Intensity.MODERADA,
                sizing_pct=-15.0,
            ),
            hedge_inclinacao_pp=None,
            priority=OVERRIDE_PRIORITY[OverrideType.COMPETITIVIDADE_CRITICA],
        )
    return None


def evaluate_overrides(
    var_semanal_lineup: float | None,
    percentil_premium: float,
    spread_adjusted: float,
    logistics_flag_active: bool,
    logistics_reason: str | None,
    is_speculative_spike: bool,
    narrativa_confirmada: bool,
    original_physical: PhysicalResult,
    original_hedge: HedgeResult,
    hedge_atual_pct: float = DEFAULT_HEDGE_META_PCT,
    hedge_meta_pct: float = DEFAULT_HEDGE_META_PCT,
    banda_hedge_pp: float = HEDGE_BANDA_PP,
) -> OverrideEvaluation:
    active: list[Override] = []

    if override := check_logistica(logistics_flag_active, logistics_reason):
        active.append(override)

    if override := check_queda_conjunta(var_semanal_lineup, percentil_premium):
        active.append(override)

    if override := check_armadilha_premio(var_semanal_lineup, percentil_premium):
        active.append(override)

    if override := check_competitividade_critica(spread_adjusted):
        active.append(override)

    if override := check_chicago_especulativo(
        is_speculative_spike, narrativa_confirmada
    ):
        active.append(override)

    active.sort(key=lambda o: o.priority)

    dominant: Override | None = active[0] if active else None

    physical_action = next(
        (o.physical_action for o in active if o.physical_action), None
    )
    hedge_inclinacao = next(
        (o.hedge_inclinacao_pp for o in active if o.affects_hedge), None
    )

    final_physical = original_physical
    if physical_action and physical_action.sizing_pct <= original_physical.sizing_pct:
        final_physical = physical_action

    final_hedge = original_hedge
    if hedge_inclinacao is not None:
        hedge_alvo = compute_hedge_alvo(hedge_meta_pct, hedge_inclinacao)
        final_hedge = compute_hedge_order(hedge_alvo, hedge_atual_pct, banda_hedge_pp)
        if final_hedge.delta_pp < 0:
            final_hedge = HedgeResult(
                recommendation=HedgeRecommendation.MANTER,
                intensity=Intensity.NEUTRA,
                delta_pp=0.0,
                hedge_alvo_pct=hedge_alvo,
            )

    return OverrideEvaluation(
        active_overrides=tuple(active),
        dominant_override=dominant,
        original_physical=original_physical,
        original_hedge=original_hedge,
        final_physical=final_physical,
        final_hedge=final_hedge,
    )


def get_override_justification(evaluation: OverrideEvaluation) -> str:
    if not evaluation.has_override:
        return "Nenhum override ativo. Recomendacao baseada no score."

    assert evaluation.dominant_override is not None

    lines = [f"OVERRIDE ATIVO: {evaluation.dominant_override.type.value.upper()}"]
    lines.append(f"Motivo: {evaluation.dominant_override.reason}")

    if len(evaluation.active_overrides) > 1:
        others = [o.type.value for o in evaluation.active_overrides[1:]]
        lines.append(f"Outros overrides ativos (menor prioridade): {', '.join(others)}")

    if evaluation.final_physical != evaluation.original_physical:
        lines.append(
            f"Acao fisica: {evaluation.final_physical.recommendation.value} "
            f"(era: {evaluation.original_physical.recommendation.value})"
        )

    if evaluation.final_hedge != evaluation.original_hedge:
        lines.append(
            f"Acao hedge: {evaluation.final_hedge.recommendation.value}, "
            f"alvo {evaluation.final_hedge.hedge_alvo_pct:.0f}% "
            f"(era: {evaluation.original_hedge.recommendation.value}, "
            f"alvo {evaluation.original_hedge.hedge_alvo_pct:.0f}%)"
        )

    return " | ".join(lines)
