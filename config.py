"""
config.py
---------
Central configuration for the European Cross-Commodity Risk Pack.
All API keys, model parameters, and constants live here.
"""

# ── API Keys ──────────────────────────────────────────────────────────────────
GIE_AGSI_KEY = "09efdf79b7b883e4ce68b1b9004229fd"   # GIE AGSI gas storage

# ENTSO-E token: not required - we use their public CSV export endpoints
ENTSOE_TOKEN = None

# Anthropic key: set as environment variable ANTHROPIC_API_KEY on your Mac
# Never paste it here. Run: export ANTHROPIC_API_KEY="your-key" in Terminal first.

# ── SRMC Model Parameters ─────────────────────────────────────────────────────
# Short-Run Marginal Cost formula:
#   SRMC_gas   = TTF_price / gas_efficiency + carbon_intensity_gas * EUA_price
#   SRMC_coal  = coal_price / coal_efficiency + carbon_intensity_coal * EUA_price

GAS_EFFICIENCY        = 0.50    # CCGT heat rate: 50% (range 48-52%)
COAL_EFFICIENCY       = 0.37    # Hard coal steam plant: 37% (range 35-40%)

CARBON_INTENSITY_GAS  = 0.202   # tCO2 per MWh thermal gas (IPCC default)
CARBON_INTENSITY_COAL = 0.341   # tCO2 per MWh thermal coal (IPCC default)

# Coal price proxy (API2 Rotterdam): no free live API exists.
# We use a fixed recent reference price, flagged clearly in the report.
COAL_PRICE_REF_USD_T  = 115.0   # USD/tonne, approximate Q2 2026 level
COAL_ENERGY_CONTENT   = 6.978   # MWh per tonne (hard coal, net calorific value)
EUR_USD_FX            = 1.08    # EUR/USD exchange rate proxy

# ── Market Reference Points ───────────────────────────────────────────────────
# Fuel switching price: the TTF level at which coal becomes cheaper than gas in merit order.
# Derived algebraically - calculated live in model.py

# Storage: EU 5-year seasonal average (% full) by month - used for deviation calc
STORAGE_5YR_AVG = {
    1: 69.5, 2: 57.0, 3: 46.0, 4: 40.0,
    5: 42.0, 6: 52.0, 7: 63.0, 8: 74.0,
    9: 83.0, 10: 89.0, 11: 87.0, 12: 80.0
}

# ── Data Sources ──────────────────────────────────────────────────────────────
GIE_AGSI_BASE_URL   = "https://agsi.gie.eu/api"
ENTSOG_BASE_URL     = "https://transparency.entsog.eu/api/v1"
ENTSOE_BASE_URL     = "https://web-api.tp.entsoe.eu/api"

# ENTSO-E bidding zone EIC codes
ENTSOE_ZONES = {
    "DE": "10Y1001A1001A83F",   # Germany-Luxembourg
    "FR": "10YFR-RTE------C",   # France
    "NL": "10YNL----------L",   # Netherlands
    "BE": "10YBE----------2",   # Belgium
}

# ── Output Paths ──────────────────────────────────────────────────────────────
OUTPUT_DIR    = "outputs"
CHART_DIR     = "outputs/charts"
REPORT_NAME   = "EU_Cross_Commodity_Risk_Pack"
