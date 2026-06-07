"""
model.py
--------
The quantitative core of the European Cross-Commodity Risk Pack.

Computes:
  1. SRMC (Short-Run Marginal Cost) for gas and coal plant
  2. Clean Spark Spread (CSS) — gas plant profitability signal
  3. Clean Dark Spread (CDS) — coal plant profitability signal
  4. Fuel Switching Price — TTF level at which coal displaces gas in merit order
  5. All 8 Daily Monitor Metrics with signals and causal links

Formula reference:
  SRMC_gas  = (TTF / η_gas)  + (EI_gas  × EUA)
  SRMC_coal = (Coal / η_coal) + (EI_coal × EUA)
  CSS = DA_price - SRMC_gas
  CDS = DA_price - SRMC_coal
  Switch price: TTF* = η_gas × [(Coal/η_coal) + EUA×(EI_coal - EI_gas)]
"""

import datetime
from config import (
    GAS_EFFICIENCY, COAL_EFFICIENCY,
    CARBON_INTENSITY_GAS, CARBON_INTENSITY_COAL,
    STORAGE_5YR_AVG
)


# ── SRMC Calculations ─────────────────────────────────────────────────────────

def calc_srmc_gas(ttf: float, eua: float) -> float:
    """
    Short-Run Marginal Cost of a CCGT gas plant (EUR/MWh electricity).

    Args:
        ttf : TTF front-month price (EUR/MWh thermal)
        eua : EUA carbon price (EUR/tCO2)

    Returns:
        SRMC in EUR/MWh (electrical output)
    """
    fuel_cost   = ttf / GAS_EFFICIENCY
    carbon_cost = CARBON_INTENSITY_GAS * eua
    return round(fuel_cost + carbon_cost, 2)


def calc_srmc_coal(coal_eur_mwh: float, eua: float) -> float:
    """
    Short-Run Marginal Cost of a hard coal steam plant (EUR/MWh electricity).

    Args:
        coal_eur_mwh : API2 coal price in EUR/MWh thermal
        eua          : EUA carbon price (EUR/tCO2)

    Returns:
        SRMC in EUR/MWh (electrical output)
    """
    fuel_cost   = coal_eur_mwh / COAL_EFFICIENCY
    carbon_cost = CARBON_INTENSITY_COAL * eua
    return round(fuel_cost + carbon_cost, 2)


def calc_fuel_switching_price(coal_eur_mwh: float, eua: float) -> float:
    """
    The TTF price at which gas and coal have identical SRMC.
    Below this TTF: gas is cheaper than coal (gas dominates merit order).
    Above this TTF: coal is cheaper than gas (coal displaces gas).

    Derivation:
        SRMC_gas = SRMC_coal
        TTF/η_gas + EI_gas×EUA = Coal/η_coal + EI_coal×EUA
        TTF = η_gas × [Coal/η_coal + EUA×(EI_coal - EI_gas)]

    Args:
        coal_eur_mwh : coal price in EUR/MWh thermal
        eua          : EUA price (EUR/tCO2)

    Returns:
        Fuel switching TTF price in EUR/MWh
    """
    switch_price = GAS_EFFICIENCY * (
        coal_eur_mwh / COAL_EFFICIENCY
        + eua * (CARBON_INTENSITY_COAL - CARBON_INTENSITY_GAS)
    )
    return round(switch_price, 2)


def calc_clean_spark_spread(da_price: float, ttf: float, eua: float) -> float:
    """
    Clean Spark Spread: profit margin of a gas plant selling into day-ahead.
    Positive = gas plant is profitable (bullish for gas demand).
    Negative = gas plant runs at a loss (bearish for gas demand).

    CSS = DA_price - SRMC_gas
    """
    return round(da_price - calc_srmc_gas(ttf, eua), 2)


def calc_clean_dark_spread(da_price: float, coal_eur_mwh: float, eua: float) -> float:
    """
    Clean Dark Spread: profit margin of a coal plant selling into day-ahead.
    CDS > CSS: coal is more competitive than gas in the merit order.

    CDS = DA_price - SRMC_coal
    """
    return round(da_price - calc_srmc_coal(coal_eur_mwh, eua), 2)


# ── Storage Deviation ─────────────────────────────────────────────────────────

def calc_storage_deviation(full_pct: float) -> dict:
    """
    Computes deviation of current storage from 5-year seasonal average.
    This is the European analogue of the US EIA storage deviation metric —
    the single most important short-term gas price driver.

    Args:
        full_pct : current EU storage fullness (%)

    Returns:
        dict with deviation_pct, signal, and interpretation
    """
    month = datetime.date.today().month
    avg   = STORAGE_5YR_AVG.get(month, 65.0)
    dev   = round(full_pct - avg, 1)

    if dev > 5:
        signal = "BEARISH GAS"
        interp = f"Storage {dev}pp above 5yr avg — supply buffer ample, downward TTF pressure"
    elif dev < -5:
        signal = "BULLISH GAS"
        interp = f"Storage {abs(dev)}pp below 5yr avg — tighter supply, upward TTF pressure"
    else:
        signal = "NEUTRAL"
        interp = f"Storage within {dev:+.1f}pp of 5yr avg — broadly seasonal"

    return {
        "current_pct"   : full_pct,
        "avg_5yr_pct"   : avg,
        "deviation_pp"  : dev,
        "signal"        : signal,
        "interpretation": interp
    }


# ── 8 Monitor Metrics ─────────────────────────────────────────────────────────

def compute_monitor_metrics(data: dict) -> list:
    """
    Computes all 8 daily monitor metrics from the raw data dict.
    Each metric includes: name, value, unit, signal, and causal link to power prices.

    Args:
        data : output from data_pipeline.fetch_all_data()

    Returns:
        List of 8 metric dicts — ready for report and chart generation
    """

    ttf          = data["prices"]["TTF"]
    eua          = data["prices"]["EUA"]
    coal_eur_mwh = data["coal"]["coal_eur_mwh"]
    da_de        = data["power"]["DE"]["da_price"]
    da_fr        = data["power"]["FR"]["da_price"]
    da_nl        = data["power"]["NL"]["da_price"]
    storage_pct  = data["storage"]["full_pct"]
    storage_chg  = data["storage"]["net_change"]
    total_flows  = data["flows"].get("total_entry_gwh", 6050)

    # Pre-compute model outputs
    srmc_gas     = calc_srmc_gas(ttf, eua)
    srmc_coal    = calc_srmc_coal(coal_eur_mwh, eua)
    css_de       = calc_clean_spark_spread(da_de, ttf, eua)
    cds_de       = calc_clean_dark_spread(da_de, coal_eur_mwh, eua)
    switch_price = calc_fuel_switching_price(coal_eur_mwh, eua)
    storage_dev  = calc_storage_deviation(storage_pct)
    fuel_spread  = round(css_de - cds_de, 2)   # CSS minus CDS: negative = coal preferred

    # Determine fuel switching regime
    if ttf < switch_price:
        fuel_regime = "GAS MARGINAL"
        fuel_signal = "BULLISH POWER"
    else:
        fuel_regime = "COAL MARGINAL"
        fuel_signal = "BEARISH GAS DEMAND"

    metrics = [
        {
            "rank"        : 1,
            "name"        : "TTF Front-Month",
            "value"       : ttf,
            "unit"        : "EUR/MWh",
            "signal"      : "BEARISH" if ttf < 30 else ("BULLISH" if ttf > 45 else "NEUTRAL"),
            "causal_link" : "Primary gas cost input into SRMC; directly sets gas plant marginal cost "
                            "and therefore the floor for power prices when gas is merit-order setter."
        },
        {
            "rank"        : 2,
            "name"        : "EUA Carbon Price",
            "value"       : eua,
            "unit"        : "EUR/tCO2",
            "signal"      : "BEARISH" if eua < 55 else ("BULLISH" if eua > 80 else "NEUTRAL"),
            "causal_link" : "Carbon cost adds EUR/MWh to SRMC of both gas and coal plant. "
                            f"At current levels: +{round(CARBON_INTENSITY_GAS*eua,1)} EUR/MWh to gas SRMC, "
                            f"+{round(CARBON_INTENSITY_COAL*eua,1)} EUR/MWh to coal SRMC."
        },
        {
            "rank"        : 3,
            "name"        : "Gas SRMC (CCGT)",
            "value"       : srmc_gas,
            "unit"        : "EUR/MWh",
            "signal"      : "HIGH" if srmc_gas > 90 else ("LOW" if srmc_gas < 60 else "MODERATE"),
            "causal_link" : "Theoretical minimum power price when gas sets the merit order. "
                            "DA price below SRMC gas signals gas is NOT marginal; "
                            "above SRMC gas confirms gas as price-setter."
        },
        {
            "rank"        : 4,
            "name"        : "Clean Spark Spread (DE)",
            "value"       : css_de,
            "unit"        : "EUR/MWh",
            "signal"      : "BULLISH" if css_de > 10 else ("BEARISH" if css_de < 0 else "NEUTRAL"),
            "causal_link" : "Gas plant profitability signal. Positive CSS = gas dispatch is economic, "
                            "sustaining gas demand from power sector. Negative CSS = gas plants lose "
                            "money at current prices, reducing gas burn and weighing on TTF."
        },
        {
            "rank"        : 5,
            "name"        : "Fuel Switching Signal",
            "value"       : switch_price,
            "unit"        : "EUR/MWh (TTF threshold)",
            "signal"      : fuel_regime,
            "causal_link" : f"Current TTF ({ttf}) vs switching price ({switch_price}). "
                            f"Regime: {fuel_regime}. "
                            "When TTF > switch price, coal is marginal — suppresses gas demand "
                            "from power sector and lowers TTF."
        },
        {
            "rank"        : 6,
            "name"        : "EU Storage vs 5yr Avg",
            "value"       : storage_dev["deviation_pp"],
            "unit"        : "pp vs 5yr avg",
            "signal"      : storage_dev["signal"],
            "causal_link" : storage_dev["interpretation"] + ". Analogue to US EIA storage deviation "
                            "— most reliable short-term gas price signal."
        },
        {
            "rank"        : 7,
            "name"        : "DE Day-Ahead Power Price",
            "value"       : da_de,
            "unit"        : "EUR/MWh",
            "signal"      : "HIGH" if da_de > 100 else ("LOW" if da_de < 50 else "MODERATE"),
            "causal_link" : "German DA price is the European power benchmark. "
                            f"CSS = {css_de} EUR/MWh vs CDS = {cds_de} EUR/MWh — "
                            "spread confirms which fuel is setting price today."
        },
        {
            "rank"        : 8,
            "name"        : "Total EU Gas Entry Flows",
            "value"       : total_flows,
            "unit"        : "GWh/day",
            "signal"      : "TIGHT" if total_flows < 5500 else ("AMPLE" if total_flows > 7000 else "NORMAL"),
            "causal_link" : "Aggregate supply-side flow indicator. Low flows relative to seasonal norm "
                            "tighten supply-demand balance, supportive of TTF. High flows "
                            "build storage inventory, weighing on prompt prices."
        }
    ]

    return metrics


# ── Full Model Run ─────────────────────────────────────────────────────────────

def run_model(data: dict, verbose: bool = True) -> dict:
    """
    Runs the full model and returns all computed outputs.

    Args:
        data    : output from data_pipeline.fetch_all_data()
        verbose : print summary to console

    Returns:
        Full model output dict — passed to chart generator and report writer
    """

    ttf          = data["prices"]["TTF"]
    eua          = data["prices"]["EUA"]
    coal_eur_mwh = data["coal"]["coal_eur_mwh"]
    da_de        = data["power"]["DE"]["da_price"]

    srmc_gas     = calc_srmc_gas(ttf, eua)
    srmc_coal    = calc_srmc_coal(coal_eur_mwh, eua)
    css_de       = calc_clean_spark_spread(da_de, ttf, eua)
    cds_de       = calc_clean_dark_spread(da_de, coal_eur_mwh, eua)
    switch_price = calc_fuel_switching_price(coal_eur_mwh, eua)
    storage_dev  = calc_storage_deviation(data["storage"]["full_pct"])
    metrics      = compute_monitor_metrics(data)

    output = {
        "run_date"     : datetime.date.today().isoformat(),
        "inputs"       : {
            "ttf"          : ttf,
            "eua"          : eua,
            "coal_eur_mwh" : coal_eur_mwh,
            "da_de"        : da_de,
            "da_fr"        : data["power"]["FR"]["da_price"],
            "da_nl"        : data["power"]["NL"]["da_price"],
        },
        "srmc"         : {
            "gas_srmc"     : srmc_gas,
            "coal_srmc"    : srmc_coal,
            "switch_price" : switch_price,
        },
        "spreads"      : {
            "css_de"       : css_de,
            "cds_de"       : cds_de,
            "spread_diff"  : round(css_de - cds_de, 2),
        },
        "storage"      : {
            **data["storage"],
            **storage_dev,
        },
        "flows"        : data["flows"],
        "metrics"      : metrics,
    }

    if verbose:
        print("\n── MODEL OUTPUTS ──────────────────────────────────────")
        print(f"  TTF:            {ttf} EUR/MWh")
        print(f"  EUA:            {eua} EUR/tCO2")
        print(f"  SRMC Gas:       {srmc_gas} EUR/MWh")
        print(f"  SRMC Coal:      {srmc_coal} EUR/MWh")
        print(f"  Fuel Switch ╪:  {switch_price} EUR/MWh TTF")
        print(f"  CSS (DE):       {css_de} EUR/MWh")
        print(f"  CDS (DE):       {cds_de} EUR/MWh")
        print(f"  Storage dev:    {storage_dev['deviation_pp']:+.1f}pp vs 5yr avg ({storage_dev['signal']})")
        print("───────────────────────────────────────────────────────\n")

    return output


# ── Standalone test ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    # Use representative fallback data for standalone testing
    test_data = {
        "prices"  : {"TTF": 34.5, "EUA": 67.2, "NG": 3.45},
        "coal"    : {"coal_eur_mwh": 15.26, "coal_usd_t": 115.0},
        "power"   : {
            "DE": {"da_price": 82.5, "zone": "DE"},
            "FR": {"da_price": 79.0, "zone": "FR"},
            "NL": {"da_price": 84.2, "zone": "NL"},
        },
        "storage" : {"full_pct": 71.2, "volume_twh": 806.5, "net_change": 4.2, "trend": "INJECTING"},
        "flows"   : {"total_entry_gwh": 6050},
    }

    result = run_model(test_data, verbose=True)

    print("8 Monitor Metrics:")
    print("-" * 80)
    for m in result["metrics"]:
        print(f"  [{m['rank']}] {m['name']:<30} {str(m['value']):<10} {m['unit']:<18} [{m['signal']}]")
