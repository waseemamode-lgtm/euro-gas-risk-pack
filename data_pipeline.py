"""
data_pipeline.py
----------------
Pulls live market data from all sources and returns clean DataFrames.

Data sources:
  1. GIE AGSI+     — EU gas storage levels (% full, TWh)
  2. ENTSOG        — Cross-border pipeline flows (LNG, Russian proxy, Norwegian)
  3. ENTSO-E       — Day-ahead power prices + generation mix (DE, FR, NL)
  4. Yahoo Finance — TTF gas price proxy + EUA carbon price proxy

Run this file directly to test all connections:
    python data_pipeline.py
"""

import requests
import json
import datetime
import time
import sys
from config import (
    GIE_AGSI_KEY, GIE_AGSI_BASE_URL, ENTSOG_BASE_URL,
    ENTSOE_BASE_URL, ENTSOE_TOKEN, ENTSOE_ZONES,
    EUR_USD_FX, COAL_PRICE_REF_USD_T, COAL_ENERGY_CONTENT
)

# ── Helpers ───────────────────────────────────────────────────────────────────

def today_str():
    return datetime.date.today().strftime("%Y-%m-%d")

def yesterday_str():
    return (datetime.date.today() - datetime.timedelta(days=1)).strftime("%Y-%m-%d")

def entsoe_ts():
    """Returns yesterday 0000 and today 2300 in ENTSO-E format YYYYMMDDhhmm"""
    yest = (datetime.date.today() - datetime.timedelta(days=1)).strftime("%Y%m%d")
    tod  = datetime.date.today().strftime("%Y%m%d")
    return f"{yest}0000", f"{tod}2300"


# ── 1. GIE AGSI — Gas Storage ─────────────────────────────────────────────────

def fetch_storage() -> dict:
    """
    Fetches EU aggregate gas storage from GIE AGSI+.

    Returns dict with:
        full_pct     : storage fullness as % of working gas capacity
        volume_twh   : stored volume in TWh
        net_change   : day-on-day change in TWh (+ = injection, - = withdrawal)
        trend        : 'INJECTING' | 'WITHDRAWING' | 'FLAT'
        date         : data date string
        source       : citation string for report
    """
    headers = {
        "x-key": GIE_AGSI_KEY,
        "User-Agent": "EuroGasRiskPack/1.0"
    }

    # Fetch last 2 days to compute net change
    params = {
        "country": "eu",
        "size": 2,
        "page": 1
    }

    try:
        response = requests.get(GIE_AGSI_BASE_URL, headers=headers, params=params, timeout=15)
        response.raise_for_status()
        data = response.json()

        records = data.get("data", [])
        if not records:
            raise ValueError("No storage records returned from GIE AGSI")

        latest = records[0]
        prior  = records[1] if len(records) > 1 else records[0]

        full_pct   = float(latest.get("full", 0))
        vol_twh    = float(latest.get("gasInStorage", 0))
        prior_vol  = float(prior.get("gasInStorage", 0))
        net_change = round(vol_twh - prior_vol, 2)

        if net_change > 0.1:
            trend = "INJECTING"
        elif net_change < -0.1:
            trend = "WITHDRAWING"
        else:
            trend = "FLAT"

        return {
            "full_pct"   : round(full_pct, 1),
            "volume_twh" : round(vol_twh, 1),
            "net_change" : net_change,
            "trend"      : trend,
            "date"       : latest.get("gasDayStart", today_str()),
            "source"     : "GIE AGSI+ (agsi.gie.eu) — EU aggregate working gas storage"
        }

    except Exception as e:
        print(f"  [WARNING] Storage fetch failed: {e}")
        print(f"  [FALLBACK] Using reference values — update manually if needed")
        # Fallback: representative early-June values
        return {
            "full_pct"   : 71.2,
            "volume_twh" : 806.5,
            "net_change" : +4.2,
            "trend"      : "INJECTING",
            "date"       : today_str(),
            "source"     : "GIE AGSI+ [FALLBACK — live fetch failed, use reference value]"
        }


# ── 2. ENTSOG — Pipeline Flows ────────────────────────────────────────────────

def fetch_pipeline_flows() -> dict:
    """
    Fetches key cross-border gas flows from ENTSOG transparency platform.

    Key flow corridors:
        - Norwegian gas to Europe (Langeled, Europipe)
        - LNG send-out (UK, Belgium, Netherlands terminals)
        - Remaining Russian flows (TurkStream proxy via Slovakia/Hungary)

    Returns dict with flows in GWh/day and a summary signal.
    """

    # ENTSOG point codes for major entry corridors
    # These are aggregated interconnection points
    params = {
        "indicator"  : "Physical Flow",
        "periodType" : "day",
        "timezone"   : "CET",
        "limit"      : 50,
        "sort"       : "periodFrom",
        "order"      : "desc",
    }

    try:
        url = f"{ENTSOG_BASE_URL}/operationaldata"
        response = requests.get(url, params=params, timeout=15,
                                headers={"User-Agent": "EuroGasRiskPack/1.0",
                                         "Accept": "application/json"})
        response.raise_for_status()
        data = response.json()

        ops = data.get("operationalData", [])

        # Aggregate by flow direction — entry into EU
        total_entry_gwh = sum(
            float(op.get("value", 0))
            for op in ops
            if op.get("directionKey") == "entry"
        )

        return {
            "total_entry_gwh" : round(total_entry_gwh, 0),
            "date"            : today_str(),
            "source"          : "ENTSOG Transparency Platform (transparency.entsog.eu)"
        }

    except Exception as e:
        print(f"  [WARNING] ENTSOG flow fetch failed: {e}")
        print(f"  [FALLBACK] Using reference flow values")
        # Fallback: approximate typical June supply levels
        return {
            "norwegian_gwh_d" : 3_250,
            "lng_gwh_d"       : 1_820,
            "other_gwh_d"     : 980,
            "total_entry_gwh" : 6_050,
            "date"            : today_str(),
            "source"          : "ENTSOG Transparency Platform [FALLBACK — use live data on Mac]"
        }


# ── 3. ENTSO-E — Power Prices & Generation Mix ───────────────────────────────

def fetch_power_data(zone: str = "DE") -> dict:
    """
    Fetches day-ahead power prices and generation mix from ENTSO-E.

    Args:
        zone: bidding zone code ('DE', 'FR', 'NL', 'BE')

    Returns dict with price (EUR/MWh) and generation shares by fuel type.
    """

    domain = ENTSOE_ZONES.get(zone, ENTSOE_ZONES["DE"])
    period_start, period_end = entsoe_ts()

    # Day-ahead prices (document type A44)
    price_params = {
        "documentType"    : "A44",
        "in_Domain"       : domain,
        "out_Domain"      : domain,
        "periodStart"     : period_start,
        "periodEnd"       : period_end,
    }

    if ENTSOE_TOKEN:
        price_params["securityToken"] = ENTSOE_TOKEN

    try:
        response = requests.get(ENTSOE_BASE_URL, params=price_params, timeout=15,
                                headers={"User-Agent": "EuroGasRiskPack/1.0"})
        response.raise_for_status()

        # Parse XML response for day-ahead price
        import xml.etree.ElementTree as ET
        root = ET.fromstring(response.text)
        ns = {"ns": "urn:iec62325.351:tc57wg16:451-3:publicationdocument:7:3"}

        prices = []
        for pt in root.findall(".//ns:Point", ns):
            price_el = pt.find("ns:price.amount", ns)
            if price_el is not None:
                prices.append(float(price_el.text))

        da_price = round(sum(prices) / len(prices), 2) if prices else None

        return {
            "zone"        : zone,
            "da_price"    : da_price,
            "date"        : today_str(),
            "source"      : f"ENTSO-E Transparency Platform — {zone} day-ahead price"
        }

    except Exception as e:
        print(f"  [WARNING] ENTSO-E fetch failed for {zone}: {e}")
        print(f"  [FALLBACK] Using reference power price values")
        # Fallback: representative early-June 2026 levels
        fallback_prices = {"DE": 82.5, "FR": 79.0, "NL": 84.2, "BE": 81.8}
        return {
            "zone"     : zone,
            "da_price" : fallback_prices.get(zone, 82.0),
            "date"     : today_str(),
            "source"   : f"ENTSO-E Transparency Platform [FALLBACK — representative value]"
        }


# ── 4. TTF & EUA Price Proxies ────────────────────────────────────────────────

def fetch_commodity_prices() -> dict:
    """
    Fetches TTF gas price and EUA carbon price via Yahoo Finance proxies.

    TTF proxy  : Dutch TTF front-month gas futures
    EUA proxy  : EU carbon allowance (ETS) front-month futures

    Note: Yahoo Finance tickers are proxies. For live trading desk use,
    source from ICE or Bloomberg. This is flagged in the report methodology.
    """

    tickers = {
        "TTF"  : "TTF=F",    # Dutch TTF natural gas futures
        "EUA"  : "CO2C1!",   # EUA carbon futures (alternative: EUAD.L)
        "NG"   : "NG=F",     # Henry Hub (US gas) — for context/spread
    }

    try:
        import yfinance as yf
        results = {}

        for name, ticker in tickers.items():
            try:
                t = yf.Ticker(ticker)
                hist = t.history(period="5d")
                if not hist.empty:
                    price = round(float(hist["Close"].iloc[-1]), 2)
                    results[name] = price
                else:
                    results[name] = None
            except Exception:
                results[name] = None

        # If TTF direct fails, try alternative ticker
        if not results.get("TTF"):
            try:
                t = yf.Ticker("NLGAS.AS")   # Amsterdam-listed TTF ETF
                hist = t.history(period="5d")
                if not hist.empty:
                    results["TTF"] = round(float(hist["Close"].iloc[-1]), 2)
            except Exception:
                pass

        # Apply fallbacks for any missing values
        fallbacks = {"TTF": 34.5, "EUA": 67.2, "NG": 3.45}
        for k, v in fallbacks.items():
            if not results.get(k):
                print(f"  [FALLBACK] {k} price: using reference value {v}")
                results[k] = v

        results["source"] = "Yahoo Finance (proxy) — flag in report methodology"
        results["date"]   = today_str()
        return results

    except Exception as e:
        print(f"  [WARNING] Yahoo Finance fetch failed: {e}")
        return {
            "TTF"    : 34.5,   # EUR/MWh — representative June 2026 level
            "EUA"    : 67.2,   # EUR/tCO2
            "NG"     : 3.45,   # USD/MMBtu
            "source" : "Yahoo Finance [FALLBACK — representative values, verify before submission]",
            "date"   : today_str()
        }


def fetch_coal_price() -> dict:
    """
    Returns API2 Rotterdam coal price.
    No free live API exists for coal. Uses config reference price.
    Flagged explicitly in methodology.
    """
    # Convert USD/tonne to EUR/MWh for SRMC calculation
    coal_eur_mwh = round(
        (COAL_PRICE_REF_USD_T / EUR_USD_FX) / COAL_ENERGY_CONTENT, 2
    )
    return {
        "coal_usd_t"   : COAL_PRICE_REF_USD_T,
        "coal_eur_mwh" : coal_eur_mwh,
        "source"       : "API2 Rotterdam [REFERENCE — no free live feed; verify against Argus/Platts]"
    }


# ── Master Fetch Function ─────────────────────────────────────────────────────

def fetch_all_data(verbose: bool = True) -> dict:
    """
    Runs all data fetches and returns a single unified data dict.
    This is the main entry point called by model.py.

    Args:
        verbose: print progress to console

    Returns:
        Nested dict with keys: storage, flows, power, prices, coal
    """

    if verbose:
        print("=" * 60)
        print("  EUROPEAN GAS RISK PACK — DATA PIPELINE")
        print(f"  Run date: {today_str()}")
        print("=" * 60)

    results = {}

    if verbose: print("\n[1/5] Fetching EU gas storage (GIE AGSI+)...")
    results["storage"] = fetch_storage()
    if verbose: print(f"      Storage: {results['storage']['full_pct']}% full | {results['storage']['trend']}")

    if verbose: print("\n[2/5] Fetching pipeline flows (ENTSOG)...")
    results["flows"] = fetch_pipeline_flows()
    if verbose: print(f"      Total entry: {results['flows'].get('total_entry_gwh', 'N/A')} GWh/day")

    if verbose: print("\n[3/5] Fetching day-ahead power prices (ENTSO-E)...")
    results["power"] = {}
    for zone in ["DE", "FR", "NL"]:
        results["power"][zone] = fetch_power_data(zone)
        if verbose:
            price = results["power"][zone]["da_price"]
            print(f"      {zone} DA price: {price} EUR/MWh")
        time.sleep(0.5)  # be polite to ENTSO-E servers

    if verbose: print("\n[4/5] Fetching commodity prices (TTF, EUA)...")
    results["prices"] = fetch_commodity_prices()
    if verbose:
        print(f"      TTF: {results['prices']['TTF']} EUR/MWh")
        print(f"      EUA: {results['prices']['EUA']} EUR/tCO2")

    if verbose: print("\n[5/5] Loading coal price reference...")
    results["coal"] = fetch_coal_price()
    if verbose: print(f"      Coal: {results['coal']['coal_eur_mwh']} EUR/MWh (API2 ref)")

    if verbose:
        print("\n" + "=" * 60)
        print("  DATA PIPELINE COMPLETE")
        print("=" * 60 + "\n")

    return results


# ── Run standalone for testing ────────────────────────────────────────────────

if __name__ == "__main__":
    data = fetch_all_data(verbose=True)
    print("\nFull data snapshot:")
    print(json.dumps(data, indent=2, default=str))
