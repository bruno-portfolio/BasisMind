import logging
from collections.abc import Mapping
from datetime import date
from dataclasses import dataclass
from enum import Enum
from statistics import mean, stdev

from .config import (
    CRITICAL_SPREAD_THRESHOLD,
    FREIGHT_ABNORMAL_STD,
    COMPETITIVENESS_MUITO_BARATO,
    COMPETITIVENESS_BARATO,
    COMPETITIVENESS_CARO,
    COMPETITIVENESS_MUITO_CARO,
)

logger = logging.getLogger(__name__)


class CompetitivenessClass(Enum):
    BRASIL_MUITO_BARATO = "brasil_muito_barato"
    BRASIL_BARATO = "brasil_barato"
    NEUTRO = "neutro"
    BRASIL_CARO = "brasil_caro"
    BRASIL_MUITO_CARO = "brasil_muito_caro"


@dataclass(frozen=True)
class CompetitivenessResult:
    date: date
    fob_paranagua: float
    fob_us_gulf: float
    spread_fob: float
    freight_adjustment: float
    spread_adjusted: float
    classification: CompetitivenessClass
    freight_is_abnormal: bool


COMPETITIVENESS_THRESHOLDS: dict[CompetitivenessClass, tuple[float, float]] = {
    CompetitivenessClass.BRASIL_MUITO_BARATO: (
        float("-inf"),
        COMPETITIVENESS_MUITO_BARATO,
    ),
    CompetitivenessClass.BRASIL_BARATO: (
        COMPETITIVENESS_MUITO_BARATO,
        COMPETITIVENESS_BARATO,
    ),
    CompetitivenessClass.NEUTRO: (COMPETITIVENESS_BARATO, COMPETITIVENESS_CARO),
    CompetitivenessClass.BRASIL_CARO: (
        COMPETITIVENESS_CARO,
        COMPETITIVENESS_MUITO_CARO,
    ),
    CompetitivenessClass.BRASIL_MUITO_CARO: (COMPETITIVENESS_MUITO_CARO, float("inf")),
}


def get_freight_adjustment(
    month: int, freight_differential: Mapping[int, float] | None = None
) -> float:
    """Monthly freight differential (USD/ton) added to the FOB spread.

    There is no built-in table: without one the spread is not adjusted. Callers
    with real freight data pass their own month -> USD/ton mapping.
    """
    if freight_differential is None:
        return 0.0
    return freight_differential.get(month, 0.0)


def calculate_spread_fob(fob_paranagua: float, fob_us_gulf: float) -> float:
    return round(fob_paranagua - fob_us_gulf, 2)


def calculate_spread_adjusted(spread_fob: float, freight_adjustment: float) -> float:
    return round(spread_fob + freight_adjustment, 2)


def classify_competitiveness(spread_adjusted: float) -> CompetitivenessClass:
    for classification, (lower, upper) in COMPETITIVENESS_THRESHOLDS.items():
        if lower <= spread_adjusted < upper:
            return classification
    return CompetitivenessClass.BRASIL_MUITO_CARO


def is_freight_abnormal(
    current_freight: float, historical_freight: list[float]
) -> bool:
    if len(historical_freight) < 10:
        return False
    avg = mean(historical_freight)
    std = stdev(historical_freight) if len(historical_freight) > 1 else 0
    if std == 0:
        return False
    z_score = abs(current_freight - avg) / std
    return z_score > FREIGHT_ABNORMAL_STD


def compute_competitiveness(
    dt: date,
    fob_paranagua: float,
    fob_us_gulf: float,
    current_freight: float | None = None,
    historical_freight: list[float] | None = None,
    freight_differential: Mapping[int, float] | None = None,
) -> CompetitivenessResult:
    spread_fob = calculate_spread_fob(fob_paranagua, fob_us_gulf)
    freight_adjustment = get_freight_adjustment(dt.month, freight_differential)
    spread_adjusted = calculate_spread_adjusted(spread_fob, freight_adjustment)
    classification = classify_competitiveness(spread_adjusted)

    freight_abnormal = False
    if current_freight is not None and historical_freight:
        freight_abnormal = is_freight_abnormal(current_freight, historical_freight)
        if freight_abnormal:
            logger.warning("Frete anormal detectado para %s", dt)

    return CompetitivenessResult(
        date=dt,
        fob_paranagua=fob_paranagua,
        fob_us_gulf=fob_us_gulf,
        spread_fob=spread_fob,
        freight_adjustment=freight_adjustment,
        spread_adjusted=spread_adjusted,
        classification=classification,
        freight_is_abnormal=freight_abnormal,
    )


def is_brazil_not_competitive(spread_adjusted: float) -> bool:
    return spread_adjusted > CRITICAL_SPREAD_THRESHOLD
