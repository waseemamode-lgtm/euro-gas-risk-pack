# European Cross-Commodity Risk Pack
### Gas · Carbon · Power Price Transmission Monitor

A fully automated daily analytical pipeline covering the **TTF → EUA → Power** price transmission mechanism across European energy markets. Built as an end-to-end system: live data ingestion, quantitative modelling, chart generation, LLM-drafted narrative, and Word report output — triggered by a single command.

---

## What It Does

Each run of `main.py` executes five sequential steps:

| Step | Module | Output |
|------|--------|--------|
| 1. Data pipeline | `data_pipeline.py` | Live market data from 4 sources |
| 2. Quantitative model | `model.py` | SRMC, spreads, switching price, 8 metrics |
| 3. Chart generation | `charts.py` | 4 PNG charts |
| 4. LLM narrative | `llm_narrative.py` | 3-paragraph analyst desk note draft |
| 5. Word report | `report_builder.py` | Final `.docx` submission document |

---

## Quantitative Framework

### SRMC Formula
The Short-Run Marginal Cost of generation is the theoretical minimum power price when a given fuel sets the merit order:

```
SRMC_gas  = TTF / η_gas  + EI_gas  × EUA
SRMC_coal = Coal / η_coal + EI_coal × EUA
```

| Parameter | Value | Description |
|-----------|-------|-------------|
| η_gas | 0.50 | CCGT thermal efficiency |
| η_coal | 0.37 | Hard coal plant efficiency |
| EI_gas | 0.202 tCO₂/MWh | Gas carbon intensity (IPCC) |
| EI_coal | 0.341 tCO₂/MWh | Coal carbon intensity (IPCC) |

### Fuel Switching Price
The TTF level at which gas and coal have identical SRMC — the regime boundary:

```
TTF* = η_gas × [Coal/η_coal + EUA × (EI_coal − EI_gas)]
```

When TTF > TTF*: coal is marginal (gas demand from power sector suppressed)  
When TTF < TTF*: gas is marginal (gas demand from power sector supported)

### Clean Spreads
```
CSS (Clean Spark Spread) = DA_price − SRMC_gas    # gas plant profitability
CDS (Clean Dark Spread)  = DA_price − SRMC_coal   # coal plant profitability
```

---

## 8 Daily Monitor Metrics

| # | Metric | Unit | Causal Link |
|---|--------|------|-------------|
| 1 | TTF Front-Month | EUR/MWh | Primary SRMC input; sets gas plant marginal cost |
| 2 | EUA Carbon Price | EUR/tCO₂ | Carbon uplift on both gas and coal SRMC |
| 3 | Gas SRMC (CCGT) | EUR/MWh | Power price floor when gas is merit-order setter |
| 4 | Clean Spark Spread (DE) | EUR/MWh | Gas plant profitability signal |
| 5 | Fuel Switching Signal | EUR/MWh TTF | Regime indicator — gas vs coal marginal |
| 6 | EU Storage vs 5yr Avg | pp deviation | Most reliable short-term TTF price signal |
| 7 | DE Day-Ahead Power | EUR/MWh | European power benchmark |
| 8 | Total EU Gas Entry Flows | GWh/day | Supply-side balance indicator |

---

## Data Sources

| Data Point | Source | Access |
|------------|--------|--------|
| EU gas storage | [GIE AGSI+](https://agsi.gie.eu) | Free API key |
| Pipeline flows | [ENTSOG](https://transparency.entsog.eu) | Public API |
| Day-ahead power prices | [ENTSO-E](https://web-api.tp.entsoe.eu) | Free registration |
| TTF / EUA prices | Yahoo Finance (proxy) | Free, no key |
| Coal price | API2 Rotterdam reference | No free live feed — reference value used |

> **Note on price proxies:** TTF and EUA live prices are professionally sourced via Bloomberg/ICE (paywalled). Yahoo Finance tickers are used as proxies and are clearly flagged in the methodology section of the output report. For live trading desk deployment, replace with ICE or Bloomberg data feeds.

---

## Setup

### Requirements
- Python 3.9+
- A GIE AGSI+ API key (free — [register here](https://agsi.gie.eu))
- An Anthropic API key (for LLM narrative — [console.anthropic.com](https://console.anthropic.com))

### Installation

```bash
# 1. Clone the repository
git clone https://github.com/yourusername/euro-gas-risk-pack.git
cd euro-gas-risk-pack

# 2. Install dependencies
pip install -r requirements.txt

# 3. Set up your API keys
cp .env.example .env
# Open .env and fill in your keys

# 4. Run the pipeline
python main.py
```

### Output
Running `main.py` produces:
```
outputs/
  charts/
    1_srmc_waterfall.png
    2_spread_comparison.png
    3_storage_gauge.png
    4_monitor_table.png
  narrative_YYYY-MM-DD.txt
  EU_Cross_Commodity_Risk_Pack_YYYY-MM-DD.docx
```

---

## Project Structure

```
euro-gas-risk-pack/
├── main.py              # Master orchestrator — run this
├── config.py            # All parameters, keys, and constants
├── data_pipeline.py     # Live data ingestion (GIE, ENTSOG, ENTSO-E, Yahoo)
├── model.py             # SRMC, spread, and switching price calculations
├── charts.py            # Chart generation (matplotlib)
├── llm_narrative.py     # Anthropic API — auto-drafts desk note narrative
├── report_builder.py    # Word report assembly (python-docx)
├── requirements.txt     # Python dependencies
├── .env.example         # API key template
└── .gitignore
```

---

## Analytical Context

This monitor covers the three-commodity price transmission chain at the core of European power markets:

**Natural Gas (TTF)** sets the short-run marginal cost of gas-fired generation. As the fuel most frequently setting the European merit order, TTF movements transmit directly into day-ahead power prices.

**Carbon (EUA)** adds a cost uplift to every thermal plant in proportion to its emissions intensity. Higher EUA prices widen the gap between gas and coal SRMC, shifting the fuel switching threshold and influencing which fuel is marginal.

**Power (DA Price)** clears at the SRMC of the marginal plant. The Clean Spark and Dark Spreads measure the profitability of gas and coal plant respectively, signalling demand-side pull on each fuel.

**Storage** is the most reliable short-term gas price driver: deviation from the 5-year seasonal average creates systematic pressure on prompt TTF, analogous to the EIA storage deviation metric in US natural gas markets.

---

*Built by Waseem Amode | Manaar Energy | June 2026*
