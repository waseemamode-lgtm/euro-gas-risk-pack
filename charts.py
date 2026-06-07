"""
charts.py
---------
Generates all charts for the European Cross-Commodity Risk Pack.

Charts produced:
  1. SRMC Waterfall      — cost build-up for gas vs coal plant (EUR/MWh)
  2. Spread Comparison   — CSS vs CDS vs DA price bar chart (DE)
  3. Storage Gauge       — EU storage % vs 5yr seasonal average
  4. Monitor Table       — all 8 metrics as a formatted visual table

All charts saved to outputs/charts/ as high-resolution PNG files.
These are embedded directly into the Word report.
"""

import matplotlib
matplotlib.use("Agg")   # non-interactive backend — works without a display
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import os
import datetime
from config import CHART_DIR, STORAGE_5YR_AVG

# ── Style Constants ────────────────────────────────────────────────────────────
NAVY    = "#0A2342"
TEAL    = "#1B6CA8"
AMBER   = "#E8A020"
RED     = "#C0392B"
GREEN   = "#1A7A4A"
LGREY   = "#F2F4F6"
DGREY   = "#4A4A4A"
WHITE   = "#FFFFFF"

FONT    = "DejaVu Sans"
plt.rcParams.update({
    "font.family"       : FONT,
    "axes.spines.top"   : False,
    "axes.spines.right" : False,
    "axes.facecolor"    : WHITE,
    "figure.facecolor"  : WHITE,
    "axes.labelcolor"   : DGREY,
    "xtick.color"       : DGREY,
    "ytick.color"       : DGREY,
    "text.color"        : DGREY,
})


def ensure_dirs():
    os.makedirs(CHART_DIR, exist_ok=True)


def save(fig, filename: str) -> str:
    ensure_dirs()
    path = os.path.join(CHART_DIR, filename)
    fig.savefig(path, dpi=180, bbox_inches="tight", facecolor=WHITE)
    plt.close(fig)
    print(f"  Saved: {path}")
    return path


# ── Chart 1: SRMC Waterfall ────────────────────────────────────────────────────

def chart_srmc_waterfall(model_output: dict) -> str:
    """
    Stacked bar waterfall showing the cost build-up for gas and coal plant.
    Clearly visualises how TTF/coal + carbon cost = SRMC, vs DA price.
    """
    inp  = model_output["inputs"]
    srmc = model_output["srmc"]

    from config import (GAS_EFFICIENCY, COAL_EFFICIENCY,
                        CARBON_INTENSITY_GAS, CARBON_INTENSITY_COAL)

    ttf          = inp["ttf"]
    eua          = inp["eua"]
    coal_eur_mwh = inp["coal_eur_mwh"]
    da_de        = inp["da_de"]

    gas_fuel     = round(ttf / GAS_EFFICIENCY, 2)
    gas_carbon   = round(CARBON_INTENSITY_GAS * eua, 2)
    coal_fuel    = round(coal_eur_mwh / COAL_EFFICIENCY, 2)
    coal_carbon  = round(CARBON_INTENSITY_COAL * eua, 2)

    fig, ax = plt.subplots(figsize=(9, 5.5))

    bars    = ["Gas (CCGT)", "Coal (Hard)"]
    fuel    = [gas_fuel,  coal_fuel]
    carbon  = [gas_carbon, coal_carbon]
    x       = np.array([0, 1])
    width   = 0.45

    b1 = ax.bar(x, fuel,   width, color=TEAL,  label="Fuel cost (EUR/MWh el.)", zorder=3)
    b2 = ax.bar(x, carbon, width, bottom=fuel, color=AMBER, label="Carbon cost (EUA × intensity)", zorder=3)

    # DA price reference line
    ax.axhline(da_de, color=RED, linewidth=1.8, linestyle="--", zorder=4, label=f"DE DA price ({da_de} €/MWh)")

    # Value labels on bars
    for i, (f, c) in enumerate(zip(fuel, carbon)):
        ax.text(x[i], f/2,     f"€{f:.1f}",       ha="center", va="center", fontsize=9,  color=WHITE, fontweight="bold")
        ax.text(x[i], f+c/2,   f"€{c:.1f}",       ha="center", va="center", fontsize=9,  color=NAVY,  fontweight="bold")
        ax.text(x[i], f+c+1.5, f"SRMC = €{f+c:.1f}", ha="center", va="bottom", fontsize=9.5, color=NAVY, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(bars, fontsize=11, fontweight="bold")
    ax.set_ylabel("EUR / MWh (electrical output)", fontsize=10)
    ax.set_title("SRMC Cost Build-Up: Gas vs Coal", fontsize=13, fontweight="bold", color=NAVY, pad=14)
    ax.legend(fontsize=9, loc="upper right", framealpha=0.9)
    ax.set_ylim(0, max(gas_fuel+gas_carbon, coal_fuel+coal_carbon) * 1.25)
    ax.yaxis.grid(True, linestyle="--", alpha=0.5, zorder=0)
    ax.set_axisbelow(True)

    # Footnote
    fig.text(0.01, -0.02,
             f"Inputs: TTF={ttf} €/MWh | EUA={eua} €/tCO₂ | Coal={coal_eur_mwh} €/MWh | "
             f"η_gas={GAS_EFFICIENCY} | η_coal={COAL_EFFICIENCY}",
             fontsize=7.5, color="grey")

    return save(fig, "1_srmc_waterfall.png")


# ── Chart 2: Spread Comparison ─────────────────────────────────────────────────

def chart_spread_comparison(model_output: dict) -> str:
    """
    Bar chart comparing CSS, CDS, and their spread differential for DE.
    Shows at a glance which fuel is more competitive in the merit order.
    """
    spreads = model_output["spreads"]
    inp     = model_output["inputs"]
    da_de   = inp["da_de"]
    css     = spreads["css_de"]
    cds     = spreads["cds_de"]
    diff    = spreads["spread_diff"]

    fig, ax = plt.subplots(figsize=(8, 5))

    labels = ["Clean Spark\nSpread (CSS)", "Clean Dark\nSpread (CDS)", "CSS − CDS\n(Gas vs Coal margin)"]
    values = [css, cds, diff]
    colors = [GREEN if v >= 0 else RED for v in values]
    colors[2] = AMBER   # spread diff always amber

    x = np.arange(len(labels))
    bars = ax.bar(x, values, width=0.5, color=colors, zorder=3, edgecolor="white", linewidth=0.5)

    ax.axhline(0, color=DGREY, linewidth=1.0, zorder=4)

    for bar, val in zip(bars, values):
        ypos = val + 0.4 if val >= 0 else val - 1.5
        ax.text(bar.get_x() + bar.get_width()/2, ypos,
                f"€{val:.2f}", ha="center", va="bottom", fontsize=10, fontweight="bold", color=NAVY)

    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=10)
    ax.set_ylabel("EUR / MWh", fontsize=10)
    ax.set_title("Clean Spread Comparison — Germany Day-Ahead", fontsize=13, fontweight="bold", color=NAVY, pad=14)
    ax.yaxis.grid(True, linestyle="--", alpha=0.5, zorder=0)
    ax.set_axisbelow(True)

    # Interpretation box
    if css < cds:
        interp = "Coal more profitable than gas → Coal marginal, gas demand at risk"
        icolor = RED
    else:
        interp = "Gas more profitable than coal → Gas marginal, gas demand supported"
        icolor = GREEN

    ax.text(0.5, 0.97, interp, transform=ax.transAxes,
            ha="center", va="top", fontsize=9, color=icolor,
            bbox=dict(boxstyle="round,pad=0.3", facecolor=LGREY, edgecolor=icolor, alpha=0.9))

    fig.text(0.01, -0.02,
             f"CSS = DA({da_de}) − SRMC_gas({model_output['srmc']['gas_srmc']}) | "
             f"CDS = DA({da_de}) − SRMC_coal({model_output['srmc']['coal_srmc']})",
             fontsize=7.5, color="grey")

    return save(fig, "2_spread_comparison.png")


# ── Chart 3: Storage Gauge ─────────────────────────────────────────────────────

def chart_storage_gauge(model_output: dict) -> str:
    """
    EU gas storage level vs 5-year seasonal average across the injection season.
    The most important supply-side context chart for the desk note.
    """
    storage  = model_output["storage"]
    curr_pct = storage["full_pct"]
    curr_dev = storage["deviation_pp"]
    trend    = storage["trend"]

    months      = list(range(1, 13))
    avg_5yr     = [STORAGE_5YR_AVG[m] for m in months]
    month_names = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]

    curr_month  = datetime.date.today().month

    fig, ax = plt.subplots(figsize=(10, 5))

    # 5yr average line
    ax.plot(months, avg_5yr, color=DGREY, linewidth=2, linestyle="--",
            label="5yr seasonal average", zorder=3)

    # Shaded band ±5pp around average
    upper = [v + 5 for v in avg_5yr]
    lower = [v - 5 for v in avg_5yr]
    ax.fill_between(months, lower, upper, color=DGREY, alpha=0.12,
                    label="±5pp normal range", zorder=2)

    # Current storage point
    dev_color = GREEN if curr_dev > 0 else RED
    ax.scatter([curr_month], [curr_pct], color=dev_color, s=120, zorder=6,
               label=f"Current: {curr_pct}% ({curr_dev:+.1f}pp vs avg)")

    # Vertical line for current month
    ax.axvline(curr_month, color=dev_color, linewidth=1, linestyle=":", alpha=0.6, zorder=4)

    ax.set_xticks(months)
    ax.set_xticklabels(month_names, fontsize=9)
    ax.set_ylabel("EU Storage Fullness (%)", fontsize=10)
    ax.set_ylim(20, 105)
    ax.set_title("EU Gas Storage vs 5-Year Seasonal Average", fontsize=13,
                 fontweight="bold", color=NAVY, pad=14)
    ax.legend(fontsize=9, loc="upper left", framealpha=0.9)
    ax.yaxis.grid(True, linestyle="--", alpha=0.4, zorder=0)
    ax.set_axisbelow(True)

    # Signal label
    signal_text = f"{curr_dev:+.1f}pp vs avg | {trend} | {storage['signal']}"
    signal_color = RED if "BULLISH" in storage.get("signal","") else (GREEN if "BEARISH" in storage.get("signal","") else AMBER)
    ax.text(0.99, 0.97, signal_text, transform=ax.transAxes,
            ha="right", va="top", fontsize=9, color=signal_color, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.3", facecolor=LGREY, edgecolor=signal_color, alpha=0.9))

    fig.text(0.01, -0.02, "Source: GIE AGSI+ | 5yr avg: GIE historical data",
             fontsize=7.5, color="grey")

    return save(fig, "3_storage_gauge.png")


# ── Chart 4: Monitor Metrics Table ────────────────────────────────────────────

def chart_monitor_table(model_output: dict) -> str:
    """
    Renders the 8 daily monitor metrics as a clean formatted table image.
    This is the 'dashboard' visual — goes on page 1 of the report.
    """
    metrics = model_output["metrics"]

    fig, ax = plt.subplots(figsize=(13, 5.5))
    ax.axis("off")

    col_headers = ["#", "Metric", "Value", "Unit", "Signal", "Causal Link (summary)"]
    col_widths  = [0.03, 0.17, 0.07, 0.11, 0.14, 0.48]

    # Header row
    header_y = 0.93
    x_pos = 0.0
    for header, width in zip(col_headers, col_widths):
        ax.text(x_pos + width/2, header_y, header,
                transform=ax.transAxes, ha="center", va="center",
                fontsize=9, fontweight="bold", color=WHITE,
                bbox=dict(boxstyle="square,pad=0.0", facecolor=NAVY, edgecolor=NAVY))
        x_pos += width

    # Data rows
    signal_colors = {
        "BULLISH": GREEN, "BEARISH": RED, "BULLISH GAS": GREEN,
        "BEARISH GAS": RED, "HIGH": RED, "LOW": GREEN,
        "NEUTRAL": AMBER, "MODERATE": AMBER, "NORMAL": AMBER,
        "TIGHT": RED, "AMPLE": GREEN, "COAL MARGINAL": RED,
        "GAS MARGINAL": GREEN, "INJECTING": GREEN, "WITHDRAWING": RED,
        "FLAT": AMBER,
    }

    row_height = 0.115
    for i, m in enumerate(metrics):
        y = header_y - (i + 1) * row_height - 0.01
        bg = LGREY if i % 2 == 0 else WHITE

        # Full row background
        ax.add_patch(mpatches.FancyBboxPatch(
            (0, y - row_height*0.45), 1, row_height*0.9,
            transform=ax.transAxes, boxstyle="square,pad=0",
            facecolor=bg, edgecolor="none", zorder=1
        ))

        # Causal link — truncate to fit
        causal = m["causal_link"]
        causal_short = causal[:95] + "…" if len(causal) > 95 else causal

        row_data = [
            str(m["rank"]),
            m["name"],
            str(m["value"]),
            m["unit"],
            m["signal"],
            causal_short,
        ]

        x_pos = 0.0
        for j, (cell, width) in enumerate(zip(row_data, col_widths)):
            color = DGREY
            fw    = "normal"
            ha    = "center"
            if j == 4:   # signal column — left align to avoid bleeding into causal
                color = signal_colors.get(m["signal"], AMBER)
                fw    = "bold"
                ha    = "right"
                x_pos_text = x_pos + width - 0.005
            elif j == 5:  # causal link — left align from start of column
                ha    = "left"
                x_pos_text = x_pos + 0.005
            elif j == 0:
                color = NAVY
                fw    = "bold"
                x_pos_text = x_pos + width/2
            else:
                x_pos_text = x_pos + width/2

            ax.text(x_pos_text, y, cell,
                    transform=ax.transAxes, ha=ha, va="center",
                    fontsize=8, color=color, fontweight=fw, zorder=2)
            x_pos += width

    ax.set_title(f"Daily Monitor — EU Cross-Commodity Risk Pack  |  {model_output['run_date']}",
                 fontsize=12, fontweight="bold", color=NAVY, pad=10)

    fig.text(0.01, 0.01, "Sources: GIE AGSI+ | ENTSOG | ENTSO-E | Yahoo Finance (TTF/EUA proxy)",
             fontsize=7.5, color="grey")

    return save(fig, "4_monitor_table.png")


# ── Master Chart Runner ────────────────────────────────────────────────────────

def generate_all_charts(model_output: dict, verbose: bool = True) -> dict:
    """
    Generates all 4 charts and returns their file paths.

    Args:
        model_output : output from model.run_model()
        verbose      : print progress

    Returns:
        dict mapping chart name to file path
    """
    if verbose:
        print("\n── GENERATING CHARTS ──────────────────────────────────")

    paths = {}

    if verbose: print("\n[1/4] SRMC waterfall...")
    paths["srmc_waterfall"]    = chart_srmc_waterfall(model_output)

    if verbose: print("[2/4] Spread comparison...")
    paths["spread_comparison"] = chart_spread_comparison(model_output)

    if verbose: print("[3/4] Storage gauge...")
    paths["storage_gauge"]     = chart_storage_gauge(model_output)

    if verbose: print("[4/4] Monitor table...")
    paths["monitor_table"]     = chart_monitor_table(model_output)

    if verbose:
        print("\n── CHARTS COMPLETE ────────────────────────────────────")
        print(f"  All saved to: {CHART_DIR}/\n")

    return paths


# ── Standalone test ────────────────────────────────────────────────────────────

if __name__ == "__main__":
    # Use representative test data
    test_model_output = {
        "run_date" : datetime.date.today().isoformat(),
        "inputs"   : {
            "ttf": 34.5, "eua": 67.2, "coal_eur_mwh": 15.26,
            "da_de": 82.5, "da_fr": 79.0, "da_nl": 84.2,
        },
        "srmc"     : {"gas_srmc": 82.57, "coal_srmc": 64.16, "switch_price": 25.29},
        "spreads"  : {"css_de": -0.07, "cds_de": 18.34, "spread_diff": -18.41},
        "storage"  : {
            "full_pct": 71.2, "volume_twh": 806.5, "net_change": 4.2,
            "trend": "INJECTING", "deviation_pp": 19.2,
            "signal": "BEARISH GAS", "avg_5yr_pct": 52.0,
        },
        "flows"    : {"total_entry_gwh": 6050},
        "metrics"  : [
            {"rank":1, "name":"TTF Front-Month",         "value":34.5,  "unit":"EUR/MWh",             "signal":"NEUTRAL",      "causal_link":"Primary gas cost input into SRMC; directly sets gas plant marginal cost and therefore the floor for power prices when gas is merit-order setter."},
            {"rank":2, "name":"EUA Carbon Price",        "value":67.2,  "unit":"EUR/tCO2",             "signal":"NEUTRAL",      "causal_link":"Carbon cost adds EUR/MWh to SRMC of both gas and coal plant. At current levels: +13.6 EUR/MWh to gas SRMC, +22.9 EUR/MWh to coal SRMC."},
            {"rank":3, "name":"Gas SRMC (CCGT)",         "value":82.57, "unit":"EUR/MWh",              "signal":"MODERATE",     "causal_link":"Theoretical minimum power price when gas sets the merit order. DA price below SRMC gas signals gas is NOT marginal."},
            {"rank":4, "name":"Clean Spark Spread (DE)", "value":-0.07, "unit":"EUR/MWh",              "signal":"BEARISH",      "causal_link":"Gas plant profitability signal. Negative CSS means gas plants lose money at current prices, reducing gas burn and weighing on TTF."},
            {"rank":5, "name":"Fuel Switching Signal",   "value":25.29, "unit":"EUR/MWh (TTF thresh)", "signal":"COAL MARGINAL","causal_link":"Current TTF (34.5) > switching price (25.29). Coal is marginal — suppresses gas demand from power sector."},
            {"rank":6, "name":"EU Storage vs 5yr Avg",  "value":19.2,  "unit":"pp vs 5yr avg",        "signal":"BEARISH GAS",  "causal_link":"Storage 19.2pp above 5yr avg — supply buffer ample, downward TTF pressure. Analogue to US EIA storage deviation metric."},
            {"rank":7, "name":"DE Day-Ahead Power",      "value":82.5,  "unit":"EUR/MWh",              "signal":"MODERATE",     "causal_link":"German DA price benchmark. CSS=-0.07 vs CDS=18.34 confirms coal is setting price today, not gas."},
            {"rank":8, "name":"Total EU Gas Entry Flows","value":6050,  "unit":"GWh/day",              "signal":"NORMAL",       "causal_link":"Aggregate supply indicator. Normal flows maintaining injection pace; no near-term tightness signal."},
        ],
    }

    paths = generate_all_charts(test_model_output, verbose=True)
    print("\nChart paths:")
    for k, v in paths.items():
        print(f"  {k}: {v}")
