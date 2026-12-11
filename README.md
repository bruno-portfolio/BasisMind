# BasisMind 🌾

[![CI](https://github.com/bruno-portfolio/BasisMind/actions/workflows/ci.yml/badge.svg)](https://github.com/bruno-portfolio/BasisMind/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.51+-FF4B4B.svg)](https://streamlit.io/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

> **Basis** (commodity trading term) + **Mind** (intelligence) — A decision support system for physical grain trading operations, transforming scattered market signals into consistent and auditable recommendations.

> **What is real / what is not**
> - **Real:** the decision engine (scoring, overrides, book modulation), its test suite (behaviour, scenario and grid-based property tests) and CI on Python 3.11–3.14.
> - **Not real:** the market data, which comes from a seeded synthetic generator, and the thresholds and weights, which are hand-set and illustrative, not calibrated on market data.

## Overview

The **Decision Engine** standardizes market reading and reduces subjective bias in commodity trading decisions. It formalizes into explicit rules the logic that experienced professionals apply intuitively.

### Key Questions Answered

| Axis | Question |
|------|----------|
| **Physical** | Buy (originate) more, hold, or sell down the physical position? |
| **Hedge** | Increase Chicago hedge, hold, or reduce? |

Physical exposure is the desk's net physical position as a % of its capacity (the base is yours to choose; the engine does not fix it): positive = net long, negative = net short. **INCREASE** = buy/originate physical, toward the long limit; **REDUCE** = sell physical, toward the short limit. The Chicago hedge is counted separately and is not part of that position; raising the hedge means selling more Chicago futures.

Every recommendation includes a **traceable justification** showing which signals drove the decision.

## Features

- **📊 Weighted Scoring** - Combines 5 market indicators into a single [0-100] score
- **⚡ Override Rules** - 5 rules that dominate scoring in critical market situations
- **📈 Book Modulation** - Adjusts recommendations based on current exposure limits
- **🔍 Full Traceability** - Every decision includes detailed justification
- **🎛️ Interactive Simulator** - Test any scenario in real-time

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                          MARKET INPUTS                              │
│   Premium │ Lineup │ Competitiveness │ FX Rate │ Demand │ Chicago  │
└─────────────────────────────────┬───────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        SCORING ENGINE                               │
│   ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐           │
│   │ Lineup │ │Premium │ │ Compet │ │ Demand │ │   FX   │           │
│   │  30%   │ │  25%   │ │  20%   │ │  15%   │ │  10%   │           │
│   └───┬────┘ └───┬────┘ └───┬────┘ └───┬────┘ └───┬────┘           │
│       └──────────┴──────────┴──────────┴──────────┘                 │
│                    Aggregated Score [0-100]                         │
└─────────────────────────────────┬───────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                        OVERRIDE RULES                               │
│  Logistics │ Joint Drop │ Premium Trap │ Competitiveness │ Spike   │
└─────────────────────────────────┬───────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                       BOOK MODULATION                               │
│         Exposure Limits │ Hedge Target │ Effective Sizing           │
└─────────────────────────────────┬───────────────────────────────────┘
                                  │
                                  ▼
┌─────────────────────────────────────────────────────────────────────┐
│                       DECISION OUTPUT                               │
│     Physical Recommendation │ Hedge Recommendation │ Justification  │
└─────────────────────────────────────────────────────────────────────┘
```

## Quick Start

### Installation

```bash
# Clone the repository
git clone https://github.com/bruno-portfolio/BasisMind.git
cd BasisMind

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or: venv\Scripts\activate  # Windows

# Install the package
pip install -e .
```

### Run the Dashboard

```bash
streamlit run dashboard/app.py
# or: python run_dashboard.py
```

Open **http://localhost:8501** in your browser.

**Decision History** page: the engine run on each of the 522 trading days of 2023–2024 with rolling-window inputs and a stateful hedge (physical score against the action bands, hedge held vs desired with every order, override episodes, churn metrics). Synthetic data, illustrative thresholds; not a backtest, so no P&L is computed.

### Run the Tests

```bash
pip install -e .[dev]
pytest
```

## Score Components

| Component | Weight | Description |
|-----------|--------|-------------|
| **Lineup** | 30% | Real demand: scheduled vessels for shipment |
| **Premium** | 25% | Price level vs historical (by crop/off-season regime) |
| **Competitiveness** | 20% | Brazil vs US Gulf FOB spread |
| **Demand** | 15% | Export pace vs 5-year average |
| **FX Rate** | 10% | USD/BRL variation (margin modulator) |

## Hedge Axis

The desired hedge is the book's target tilted by the Chicago percentile: `(P − 50) / 30 × 20`, capped at ±20pp (P80 → +20pp, P20 → −20pp) and kept within 0–100%. An order goes out only when the desired hedge is at least 10pp away from the current one (the no-trade band, hand-set and illustrative, configurable per book); inside the band the call is HOLD. `delta_pp` is the order, `hedge_alvo_pct` the desired hedge.

## Override Rules

Overrides **dominate** the score when triggered:

| Priority | Override | Condition | Action |
|----------|----------|-----------|--------|
| 1 | **Logistics** | Port congestion, strikes | Sell urgently |
| 2 | **Joint Drop** | Lineup ↓ AND Premium ↓ | Sell down |
| 3 | **Premium Trap** | Premium ↑ AND Lineup ↓ | Capture via sale |
| 4 | **Competitiveness** | Spread > +15 USD/ton | Sell |
| 5 | **Chicago Spike** | >5% rise without fundamentals | Hedge, don't buy |

## Project Structure

```
BasisMind/
├── src/basismind/            # Core engine (installable package)
│   ├── __init__.py           # Public API: DecisionEngine, MarketInputs, BookState
│   ├── config.py             # Constants and thresholds
│   ├── scoring.py            # Scoring engine
│   ├── overrides.py          # Override rules
│   ├── book.py               # Book modulation
│   ├── engine.py             # Main integrated engine
│   ├── premium.py            # Crop regime + premium percentile
│   ├── lineup.py             # Net line-up, cancellations, weekly variation
│   ├── competitiveness.py    # FOB spread + freight adjustment
│   ├── auxiliaries.py        # FX, demand pace, logistics flag, Chicago
│   └── mock_generator.py     # Synthetic data generator
├── dashboard/                # Streamlit dashboard
│   ├── app.py                # Entrypoint (navigation + theme)
│   ├── ui.py                 # Design system: palette, charts, cards
│   ├── data.py               # Mock data → real signal metrics → MarketInputs
│   └── views/                # One file per page
├── tests/                    # Behaviour, scenario and grid-based property tests
├── examples/
│   └── demo.py               # CLI demonstration
└── notebooks/
    └── demo.ipynb            # Jupyter notebook
```

## Usage Example

```python
from datetime import date
from basismind import DecisionEngine, MarketInputs, BookState

# Initialize engine with book state
book = BookState(
    exposicao_fisica_pct=30.0,
    limite_long_pct=80.0,
    limite_short_pct=-50.0,
    hedge_atual_pct=45.0,
    hedge_meta_pct=60.0,
)
engine = DecisionEngine(book)

# Prepare market inputs
inputs = MarketInputs(
    dt=date(2024, 6, 1),
    var_semanal_lineup=15.0,
    percentil_premium=82.0,
    spread_adjusted=-18.0,
    z_pace=1.2,
    var_cambio_5d=-2.0,
    chicago_percentile=70.0,
    chicago_is_spike=False,
    logistics_flag_active=False,
    logistics_reason=None,
)

# Run engine
report = engine.run(inputs)

print(f"Score: {report.score_fisico:.1f}")
print(f"Physical: {report.recomendacao_fisica['acao']}")
print(f"Hedge: {report.recomendacao_hedge['acao']}")
# Score: 91.3
# Physical: aumentar_forte
# Hedge: aumentar_forte
```

## JSON Output

```json
{
  "data_referencia": "2024-06-01",
  "score_fisico": 91.3,
  "classificacao": "muito_forte",
  "recomendacao_fisica": {
    "acao": "aumentar_forte",
    "intensidade": "forte",
    "sizing_pct": 25.0
  },
  "recomendacao_hedge": {
    "acao": "aumentar_forte",
    "intensidade": "forte",
    "delta_pp": 28.3,
    "hedge_alvo_pct": 73.3
  },
  "componentes": {
    "lineup": {"score": 100.0, "var_semanal": 15.0},
    "premio": {"score": 82.0, "percentil": 82.0},
    "competitividade": {"score": 95.0, "spread": -18.0},
    "demanda": {"score": 90.0, "z_pace": 1.2},
    "cambio": {"score": 83.3, "var_5d": -2.0}
  },
  "overrides_ativos": [],
  "override_dominante": null,
  "modulacao_aplicada": false,
  "modulacao_razao": null,
  "justificativa": "Fisico muito_forte (score 91) | Drivers: lineup forte, competitividade forte | Recomendacao: aumentar_forte (fisica), aumentar_forte (hedge)"
}
```

## Limitations

The Decision Engine does **NOT**:
- Predict future prices
- Replace human judgment
- Capture geopolitical events
- Guarantee results

## Tech Stack

- **Python 3.11+**
- **Streamlit** - Interactive dashboard
- **Plotly** - Interactive charts
- **Pandas** - Data manipulation

## License

MIT License - see [LICENSE](LICENSE) for details.

---

<p align="center">
  <b>Built as a portfolio project demonstrating skills in:</b><br>
  Python • Data Engineering • Trading Systems • Decision Support • Streamlit
</p>

<p align="center">
  <a href="#quick-start">Quick Start</a> •
  <a href="#features">Features</a> •
  <a href="#architecture">Architecture</a> •
  <a href="#usage-example">Usage</a>
</p>
