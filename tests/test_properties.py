from datetime import date
from functools import cache
from itertools import product

import pytest

from basismind.book import BookState
from basismind.config import (
    CAMBIO_FORTE_THRESHOLD,
    COMPETITIVENESS_BARATO,
    COMPETITIVENESS_CARO,
    COMPETITIVENESS_MUITO_BARATO,
    COMPETITIVENESS_MUITO_CARO,
    CRITICAL_SPREAD_THRESHOLD,
    DEFAULT_HEDGE_META_PCT,
    DEFAULT_LIMITE_LONG_PCT,
    DEFAULT_LIMITE_SHORT_PCT,
    DEMAND_Z_FORTE,
    HEDGE_PERCENTIL_ALTO,
    HEDGE_PERCENTIL_BAIXO,
    HEDGE_PERCENTIL_MUITO_ALTO,
    HEDGE_PERCENTIL_MUITO_BAIXO,
    LINEUP_DROP_OVERRIDE_THRESHOLD,
    LINEUP_TREND_ALTA,
    LINEUP_TREND_FORTE_ALTA,
    LINEUP_TREND_FORTE_QUEDA,
    LINEUP_TREND_QUEDA,
    PREMIUM_THRESHOLD_ALTO,
    PREMIUM_THRESHOLD_BAIXO,
    PREMIUM_THRESHOLD_MUITO_BAIXO,
    PREMIUM_THRESHOLD_NEUTRO,
)
from basismind.engine import MarketInputs, run_decision_engine
from basismind.scoring import HEDGE_BANDA_PP

LINEUP = (
    LINEUP_TREND_FORTE_QUEDA,
    LINEUP_DROP_OVERRIDE_THRESHOLD - 0.5,
    LINEUP_DROP_OVERRIDE_THRESHOLD,
    LINEUP_TREND_QUEDA,
    0.0,
    LINEUP_TREND_ALTA,
    LINEUP_TREND_FORTE_ALTA,
)
PREMIO = (
    0.0,
    PREMIUM_THRESHOLD_MUITO_BAIXO,
    PREMIUM_THRESHOLD_BAIXO - 1.0,
    PREMIUM_THRESHOLD_BAIXO,
    PREMIUM_THRESHOLD_NEUTRO,
    PREMIUM_THRESHOLD_ALTO,
    PREMIUM_THRESHOLD_ALTO + 1.0,
    100.0,
)
SPREAD = (
    COMPETITIVENESS_MUITO_CARO,
    CRITICAL_SPREAD_THRESHOLD + 0.5,
    CRITICAL_SPREAD_THRESHOLD,
    COMPETITIVENESS_CARO,
    0.0,
    COMPETITIVENESS_BARATO,
    COMPETITIVENESS_MUITO_BARATO,
)
Z_PACE = (-DEMAND_Z_FORTE, 0.0, DEMAND_Z_FORTE)
CAMBIO = (CAMBIO_FORTE_THRESHOLD, 0.0, -CAMBIO_FORTE_THRESHOLD)
CHICAGO = (
    0.0,
    HEDGE_PERCENTIL_MUITO_BAIXO,
    HEDGE_PERCENTIL_MUITO_BAIXO + 0.5,
    HEDGE_PERCENTIL_BAIXO,
    HEDGE_PERCENTIL_BAIXO + 0.5,
    50.0,
    HEDGE_PERCENTIL_ALTO - 0.5,
    HEDGE_PERCENTIL_ALTO,
    HEDGE_PERCENTIL_MUITO_ALTO - 0.5,
    HEDGE_PERCENTIL_MUITO_ALTO,
    100.0,
)
FLAGS = tuple(product((False, True), repeat=3))

SIGNAL_AXES = {
    "lineup": (0, LINEUP),
    "premio": (1, PREMIO),
    "spread": (2, SPREAD),
    "z_pace": (3, Z_PACE),
    "cambio": (4, CAMBIO),
}


def _inputs(
    lineup=0.0,
    premio=PREMIUM_THRESHOLD_NEUTRO,
    spread=0.0,
    z_pace=0.0,
    cambio=0.0,
    spike=False,
    logistica=False,
    frete=False,
    chicago=50.0,
):
    return MarketInputs(
        dt=date(2024, 5, 15),
        var_semanal_lineup=lineup,
        percentil_premium=premio,
        spread_adjusted=spread,
        z_pace=z_pace,
        var_cambio_5d=cambio,
        chicago_percentile=chicago,
        chicago_is_spike=spike,
        logistics_flag_active=logistica,
        logistics_reason=None,
        freight_is_abnormal=frete,
    )


@cache
def _sizing(sinais, spike, logistica, frete):
    report = run_decision_engine(_inputs(*sinais, spike, logistica, frete))
    return report.recomendacao_fisica["sizing_pct"]


def _pares_monotonos(eixo):
    posicao, pontos = SIGNAL_AXES[eixo]
    outros = [valores for nome, (_, valores) in SIGNAL_AXES.items() if nome != eixo]
    for resto, flags in product(product(*outros), FLAGS):
        for pior, melhor in zip(pontos, pontos[1:]):
            base = list(resto)
            base.insert(posicao, pior)
            sinais_pior = tuple(base)
            base[posicao] = melhor
            yield sinais_pior, tuple(base), flags


def _violacoes(eixo, excluir=lambda pior, melhor: False):
    return [
        (pior, melhor, flags)
        for pior, melhor, flags in _pares_monotonos(eixo)
        if not excluir(pior, melhor) and _sizing(melhor, *flags) < _sizing(pior, *flags)
    ]


def _entra_na_armadilha(pior, melhor):
    return (
        pior[0] < LINEUP_DROP_OVERRIDE_THRESHOLD
        and pior[1] <= PREMIUM_THRESHOLD_ALTO < melhor[1]
    )


@pytest.mark.parametrize("eixo", ["lineup", "spread", "z_pace", "cambio"])
def test_melhorar_um_sinal_nunca_aperta_o_fisico(eixo):
    assert _violacoes(eixo)[:3] == []


def test_premio_subir_nunca_aperta_o_fisico_fora_da_entrada_na_armadilha():
    assert _violacoes("premio", excluir=_entra_na_armadilha)[:3] == []


def test_armadilha_de_premio_aperta_quando_o_premio_sobe():
    antes = run_decision_engine(
        _inputs(
            lineup=LINEUP_TREND_FORTE_QUEDA - 5.0,
            premio=PREMIUM_THRESHOLD_ALTO,
            spread=COMPETITIVENESS_MUITO_BARATO - 5.0,
            z_pace=DEMAND_Z_FORTE,
            cambio=-CAMBIO_FORTE_THRESHOLD,
        )
    )
    depois = run_decision_engine(
        _inputs(
            lineup=LINEUP_TREND_FORTE_QUEDA - 5.0,
            premio=PREMIUM_THRESHOLD_ALTO + 1.0,
            spread=COMPETITIVENESS_MUITO_BARATO - 5.0,
            z_pace=DEMAND_Z_FORTE,
            cambio=-CAMBIO_FORTE_THRESHOLD,
        )
    )
    assert antes.recomendacao_fisica["acao"] == "aumentar"
    assert antes.recomendacao_fisica["sizing_pct"] == 15.0
    assert depois.override_dominante == "armadilha_premio"
    assert depois.recomendacao_fisica["acao"] == "reduzir_forte"
    assert depois.recomendacao_fisica["sizing_pct"] == -25.0
    assert [
        (pior, melhor, flags)
        for pior, melhor, flags in _pares_monotonos("premio")
        if _entra_na_armadilha(pior, melhor) and _sizing(melhor, *flags) > -25.0
    ] == []


def test_ligar_logistica_nunca_afrouxa_o_fisico():
    violacoes = [
        (sinais, spike, frete)
        for sinais in product(LINEUP, PREMIO, SPREAD, Z_PACE, CAMBIO)
        for spike, frete in product((False, True), repeat=2)
        if _sizing(sinais, spike, True, frete) > _sizing(sinais, spike, False, frete)
    ]
    assert violacoes[:3] == []


def test_ligar_spike_nunca_afrouxa_o_fisico():
    violacoes = [
        (sinais, logistica, frete)
        for sinais in product(LINEUP, PREMIO, SPREAD, Z_PACE, CAMBIO)
        for logistica, frete in product((False, True), repeat=2)
        if _sizing(sinais, True, logistica, frete)
        > _sizing(sinais, False, logistica, frete)
    ]
    assert violacoes[:3] == []


HEDGE_BOOKS = [
    pytest.param(hedge, id=f"hedge_{hedge:.0f}")
    for hedge in (0.0, DEFAULT_HEDGE_META_PCT, DEFAULT_HEDGE_META_PCT + 25.0)
]


CENARIOS_FISICOS = {
    "neutro": {},
    "logistica": {"logistica": True},
    "queda_conjunta": {
        "lineup": LINEUP_DROP_OVERRIDE_THRESHOLD - 0.5,
        "premio": PREMIUM_THRESHOLD_BAIXO - 1.0,
    },
    "armadilha": {
        "lineup": LINEUP_DROP_OVERRIDE_THRESHOLD - 0.5,
        "premio": PREMIUM_THRESHOLD_ALTO + 1.0,
    },
    "competitividade": {"spread": CRITICAL_SPREAD_THRESHOLD + 0.5},
}


@cache
def _hedge(chicago, spike, hedge_atual, cenario, banda=HEDGE_BANDA_PP):
    book = BookState(
        exposicao_fisica_pct=0.0,
        limite_long_pct=DEFAULT_LIMITE_LONG_PCT,
        limite_short_pct=DEFAULT_LIMITE_SHORT_PCT,
        hedge_atual_pct=hedge_atual,
        hedge_meta_pct=DEFAULT_HEDGE_META_PCT,
        banda_hedge_pp=banda,
    )
    report = run_decision_engine(
        _inputs(chicago=chicago, spike=spike, **CENARIOS_FISICOS[cenario]), book
    )
    return report.recomendacao_hedge


@pytest.mark.parametrize("hedge_atual", HEDGE_BOOKS)
def test_ligar_spike_nunca_reduz_o_hedge(hedge_atual):
    violacoes = [
        (chicago, cenario, campo)
        for chicago, cenario in product(CHICAGO, CENARIOS_FISICOS)
        for campo in ("hedge_alvo_pct", "delta_pp")
        if _hedge(chicago, True, hedge_atual, cenario)[campo]
        < _hedge(chicago, False, hedge_atual, cenario)[campo]
    ]
    assert violacoes == []


def test_spike_nunca_emite_reducao_de_hedge():
    violacoes = [
        (chicago, hedge_atual, cenario, hedge)
        for chicago, hedge_atual, cenario in product(
            CHICAGO, range(0, 101, 5), CENARIOS_FISICOS
        )
        if (hedge := _hedge(chicago, True, float(hedge_atual), cenario))["delta_pp"] < 0
        or hedge["acao"].startswith("reduzir")
    ]
    assert violacoes[:3] == []


@pytest.mark.parametrize("cenario", list(CENARIOS_FISICOS))
@pytest.mark.parametrize("spike", [False, True])
@pytest.mark.parametrize("hedge_atual", HEDGE_BOOKS)
def test_hedge_desejado_nao_decresce_com_o_percentil_de_chicago(
    spike, hedge_atual, cenario
):
    alvos = [
        _hedge(chicago, spike, hedge_atual, cenario)["hedge_alvo_pct"]
        for chicago in CHICAGO
    ]
    assert alvos == sorted(alvos)


HEDGE_GRADE = list(
    product(
        CHICAGO,
        (False, True),
        (0.0, 45.0, 50.0, 55.0, 60.0, 69.0, 70.0, 75.0, 85.0, 100.0),
        CENARIOS_FISICOS,
        (0.0, HEDGE_BANDA_PP, 2 * HEDGE_BANDA_PP),
    )
)


def test_dentro_da_banda_nao_sai_ordem():
    violacoes = [
        (args, hedge)
        for args in HEDGE_GRADE
        if abs((hedge := _hedge(*args))["hedge_alvo_pct"] - args[2]) < args[4]
        and (hedge["delta_pp"] != 0.0 or hedge["acao"] != "manter")
    ]
    assert violacoes[:3] == []


def test_ordem_emitida_leva_ao_hedge_desejado():
    violacoes = [
        (args, hedge)
        for args in HEDGE_GRADE
        if (hedge := _hedge(*args))["delta_pp"] != 0.0
        and (
            abs(args[2] + hedge["delta_pp"] - hedge["hedge_alvo_pct"]) > 0.1
            or abs(hedge["delta_pp"]) < args[4] - 0.1
            or SINAL_DO_ROTULO[hedge["acao"]] != (1 if hedge["delta_pp"] > 0 else -1)
            or hedge["acao"].endswith("forte") != (abs(hedge["delta_pp"]) >= 20.0)
        )
    ]
    assert violacoes[:3] == []


def test_hedge_desejado_fica_em_0_100_e_na_meta_mais_ou_menos_20():
    piso = max(0.0, DEFAULT_HEDGE_META_PCT - 20.0)
    teto = min(100.0, DEFAULT_HEDGE_META_PCT + 20.0)
    violacoes = [
        (args, hedge)
        for args in HEDGE_GRADE
        if not piso <= (hedge := _hedge(*args))["hedge_alvo_pct"] <= teto
    ]
    assert violacoes[:3] == []


BOOKS = [
    BookState(exposicao, long_, short, hedge, DEFAULT_HEDGE_META_PCT)
    for exposicao, (long_, short), hedge in product(
        (-60.0, -50.0, -49.0, 0.0, 49.0, 79.0, 80.0, 95.0),
        ((DEFAULT_LIMITE_LONG_PCT, DEFAULT_LIMITE_SHORT_PCT), (50.0, -20.0)),
        (0.0, DEFAULT_HEDGE_META_PCT, DEFAULT_HEDGE_META_PCT + 25.0),
    )
]
SINAL_DO_ROTULO = {
    "aumentar_forte": 1,
    "aumentar": 1,
    "manter": 0,
    "reduzir": -1,
    "reduzir_forte": -1,
}


@pytest.mark.parametrize("logistica", [False, True])
def test_sizing_respeita_o_book_e_o_sinal_bate_com_o_rotulo(logistica):
    violacoes = []
    for book, lineup, premio, spread in product(
        BOOKS, LINEUP[::2], PREMIO, SPREAD[::2]
    ):
        fisica = run_decision_engine(
            _inputs(lineup, premio, spread, logistica=logistica), book
        ).recomendacao_fisica
        sizing = fisica["sizing_pct"]
        sinal = (sizing > 0) - (sizing < 0)
        if (
            sizing > book.exposicao_disponivel_long
            or sizing < -book.exposicao_disponivel_short
            or sinal != SINAL_DO_ROTULO[fisica["acao"]]
        ):
            violacoes.append((book, lineup, premio, spread, fisica))
    assert violacoes[:3] == []
