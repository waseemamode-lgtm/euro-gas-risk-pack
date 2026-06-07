"""
llm_narrative.py
----------------
Feeds model outputs into the Anthropic API and auto-drafts
the desk note narrative for the European Cross-Commodity Risk Pack.

The LLM receives:
  - All 8 monitor metrics with values and signals
  - SRMC, spread, and fuel switching outputs
  - Storage deviation reading
  - Today's date and market regime

It returns three structured paragraphs:
  1. Market Snapshot    — what the numbers say right now
  2. Transmission Logic — how gas → carbon → power is playing out today
  3. Risk & Watch       — what could change the picture

Setup required on your Mac:
  export ANTHROPIC_API_KEY="your-key-here"
  (get your key from console.anthropic.com)
"""

import os
import json
import datetime
import anthropic
from config import OUTPUT_DIR


# ── Prompt Builder ─────────────────────────────────────────────────────────────

def build_prompt(model_output: dict) -> str:
    """
    Constructs the structured prompt sent to Claude.
    All quantitative context is injected here — the LLM only writes narrative.
    """

    inp      = model_output["inputs"]
    srmc     = model_output["srmc"]
    spreads  = model_output["spreads"]
    storage  = model_output["storage"]
    metrics  = model_output["metrics"]
    run_date = model_output["run_date"]

    # Format metrics block for the prompt
    metrics_block = "\n".join([
        f"  [{m['rank']}] {m['name']}: {m['value']} {m['unit']} | Signal: {m['signal']}"
        for m in metrics
    ])

    # Determine market regime summary
    if inp["ttf"] > srmc["switch_price"]:
        regime = "COAL MARGINAL — TTF above switching price, coal setting power prices, gas demand from power sector suppressed"
    else:
        regime = "GAS MARGINAL — TTF below switching price, gas setting power prices, power sector gas demand supported"

    css_read = (
        "loss-making (gas plants not covering variable costs)"
        if spreads["css_de"] < 0
        else f"profitable at +{spreads['css_de']:.2f} EUR/MWh"
    )

    storage_read = storage.get("interpretation", f"{storage.get('deviation_pp', 0):+.1f}pp vs 5yr average")

    prompt = f"""You are a senior European energy markets analyst writing a daily desk note for a commodity trading desk.

Today's date: {run_date}

QUANTITATIVE MODEL OUTPUTS:
─────────────────────────────────────────────────────
Market inputs:
  TTF front-month:         {inp['ttf']} EUR/MWh
  EUA carbon price:        {inp['eua']} EUR/tCO2
  Coal (API2 ref):         {inp['coal_eur_mwh']} EUR/MWh thermal
  DE day-ahead power:      {inp['da_de']} EUR/MWh
  FR day-ahead power:      {inp['da_fr']} EUR/MWh
  NL day-ahead power:      {inp['da_nl']} EUR/MWh

Model outputs:
  SRMC gas (CCGT):         {srmc['gas_srmc']} EUR/MWh
  SRMC coal (hard):        {srmc['coal_srmc']} EUR/MWh
  Fuel switching price:    {srmc['switch_price']} EUR/MWh TTF
  Clean Spark Spread (DE): {spreads['css_de']} EUR/MWh — {css_read}
  Clean Dark Spread (DE):  {spreads['cds_de']} EUR/MWh
  CSS minus CDS:           {spreads['spread_diff']} EUR/MWh

Current regime: {regime}

Storage:
  EU fullness:             {storage.get('full_pct', 'N/A')}%
  vs 5yr seasonal avg:     {storage.get('deviation_pp', 'N/A'):+.1f}pp
  Day trend:               {storage.get('trend', 'N/A')}
  Reading:                 {storage_read}

8 Monitor Metrics:
{metrics_block}
─────────────────────────────────────────────────────

TASK:
Write exactly THREE paragraphs for the desk note. No headings, no bullet points — flowing analytical prose only.

Paragraph 1 — MARKET SNAPSHOT (4-5 sentences):
  State where TTF, EUA, and DA power prices are sitting today and what the SRMC model shows. 
  Lead with the most important fact. Be direct and precise — use the exact numbers above.

Paragraph 2 — TRANSMISSION LOGIC (4-5 sentences):
  Explain how gas, carbon, and power prices are interacting right now using the SRMC framework.
  Cover: which fuel is marginal, what the clean spreads tell us about gas burn, and how 
  storage deviation is influencing the prompt gas price outlook.

Paragraph 3 — RISK & WATCH (3-4 sentences):
  Identify the two most important variables to watch that could shift the current regime.
  Be specific — name the price levels or thresholds that matter (e.g. TTF crossing the 
  switching price, storage trajectory, LNG supply events).

STYLE RULES:
  - Write like a senior analyst, not a journalist. Precise, clipped, no filler phrases.
  - Never use: "it is worth noting", "importantly", "it should be noted", "in conclusion".
  - Every sentence must earn its place — if it doesn't add information, cut it.
  - Do not repeat numbers already stated earlier in the same paragraph.
  - Paragraphs should be separated by a blank line.
  - Output ONLY the three paragraphs. No title, no preamble, no sign-off.
"""

    return prompt


# ── API Call ──────────────────────────────────────────────────────────────────

def generate_narrative(model_output: dict, verbose: bool = True) -> str:
    """
    Calls the Anthropic API with the model output and returns the drafted narrative.

    Args:
        model_output : output from model.run_model()
        verbose      : print progress

    Returns:
        Three-paragraph narrative string ready for the Word report
    """

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("  [WARNING] ANTHROPIC_API_KEY not set in environment.")
        print("  [FALLBACK] Using placeholder narrative — set your key to get live draft.")
        return _fallback_narrative(model_output)

    if verbose:
        print("\n── LLM NARRATIVE GENERATION ───────────────────────────")
        print("  Calling Anthropic API (claude-sonnet-4-20250514)...")

    try:
        client = anthropic.Anthropic(api_key=api_key)
        prompt = build_prompt(model_output)

        message = client.messages.create(
            model      = "claude-sonnet-4-20250514",
            max_tokens = 1000,
            messages   = [{"role": "user", "content": prompt}]
        )

        narrative = message.content[0].text.strip()

        if verbose:
            print("  Narrative generated successfully.")
            print(f"  Tokens used: {message.usage.input_tokens} in / {message.usage.output_tokens} out")

        return narrative

    except Exception as e:
        print(f"  [WARNING] API call failed: {e}")
        print("  [FALLBACK] Using placeholder narrative.")
        return _fallback_narrative(model_output)


# ── Fallback Narrative ────────────────────────────────────────────────────────

def _fallback_narrative(model_output: dict) -> str:
    """
    Generates a structured placeholder narrative using model values directly.
    Used when the API key is not set or the API call fails.
    This is NOT AI-generated — it is a template populated with live numbers.
    """

    inp     = model_output["inputs"]
    srmc    = model_output["srmc"]
    spreads = model_output["spreads"]
    storage = model_output["storage"]

    ttf          = inp["ttf"]
    eua          = inp["eua"]
    da_de        = inp["da_de"]
    srmc_gas     = srmc["gas_srmc"]
    srmc_coal    = srmc["coal_srmc"]
    switch_price = srmc["switch_price"]
    css          = spreads["css_de"]
    cds          = spreads["cds_de"]
    dev          = storage.get("deviation_pp", 0)
    full_pct     = storage.get("full_pct", 0)
    trend        = storage.get("trend", "FLAT")

    regime = "coal" if ttf > switch_price else "gas"
    css_desc = "loss-making" if css < 0 else f"profitable at +{css:.2f} EUR/MWh"

    p1 = (
        f"TTF front-month is trading at {ttf} EUR/MWh against an EUA price of {eua} EUR/tCO\u2082, "
        f"with German day-ahead power clearing at {da_de} EUR/MWh. "
        f"The SRMC model places gas generation cost at {srmc_gas} EUR/MWh and coal at {srmc_coal} EUR/MWh, "
        f"putting the fuel switching price at {switch_price} EUR/MWh TTF. "
        f"With TTF {'above' if ttf > switch_price else 'below'} the switching threshold, "
        f"{regime} plant is marginal across NW European markets today."
    )

    p2 = (
        f"The cross-commodity transmission mechanism is functioning as expected: "
        f"the Clean Spark Spread for Germany stands at {css:.2f} EUR/MWh, leaving gas-fired CCGTs {css_desc}, "
        f"while the Clean Dark Spread of {cds:.2f} EUR/MWh confirms coal plant remains firmly in the money. "
        f"This spread configuration suppresses gas demand from the power sector, "
        f"removing a key marginal buyer from the TTF prompt market. "
        f"EU storage is {full_pct}% full, running {dev:+.1f}pp {'ahead of' if dev > 0 else 'behind'} "
        f"the five-year seasonal average and currently {trend.lower()}, "
        f"providing a comfortable supply buffer that limits the upside for prompt TTF prices."
    )

    p3 = (
        f"The primary upside risk to TTF is a sharp move lower in EUA prices: "
        f"a sustained drop below ~55 EUR/tCO\u2082 would meaningfully compress the coal SRMC advantage "
        f"and potentially restore gas to the marginal position below the current {switch_price} EUR/MWh switching price. "
        f"On the supply side, any reduction in Norwegian pipeline nominations or slower-than-expected "
        f"LNG send-out rates would tighten the injection-season balance and provide prompt price support. "
        f"Watch the TTF/{switch_price} EUR/MWh switching level as the key regime threshold."
    )

    return f"{p1}\n\n{p2}\n\n{p3}"


# ── Save Narrative ─────────────────────────────────────────────────────────────

def save_narrative(narrative: str, run_date: str) -> str:
    """Saves the narrative to a text file for audit trail."""
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    path = os.path.join(OUTPUT_DIR, f"narrative_{run_date}.txt")
    with open(path, "w") as f:
        f.write(narrative)
    print(f"  Narrative saved: {path}")
    return path


# ── Standalone test ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    test_model_output = {
        "run_date" : datetime.date.today().isoformat(),
        "inputs"   : {
            "ttf": 34.5, "eua": 67.2, "coal_eur_mwh": 15.26,
            "da_de": 82.5, "da_fr": 79.0, "da_nl": 84.2,
        },
        "srmc"     : {"gas_srmc": 82.57, "coal_srmc": 64.16, "switch_price": 25.29},
        "spreads"  : {"css_de": -0.07, "cds_de": 18.34, "spread_diff": -18.41},
        "storage"  : {
            "full_pct": 71.2, "trend": "INJECTING",
            "deviation_pp": 19.2, "signal": "BEARISH GAS",
            "interpretation": "Storage 19.2pp above 5yr avg — supply buffer ample, downward TTF pressure"
        },
        "metrics"  : [
            {"rank":1,"name":"TTF Front-Month","value":34.5,"unit":"EUR/MWh","signal":"NEUTRAL","causal_link":"Primary gas cost input into SRMC."},
            {"rank":2,"name":"EUA Carbon Price","value":67.2,"unit":"EUR/tCO2","signal":"NEUTRAL","causal_link":"Carbon cost on both fuels."},
            {"rank":3,"name":"Gas SRMC (CCGT)","value":82.57,"unit":"EUR/MWh","signal":"MODERATE","causal_link":"Gas plant marginal cost."},
            {"rank":4,"name":"Clean Spark Spread (DE)","value":-0.07,"unit":"EUR/MWh","signal":"BEARISH","causal_link":"Gas profitability."},
            {"rank":5,"name":"Fuel Switching Signal","value":25.29,"unit":"EUR/MWh TTF thresh","signal":"COAL MARGINAL","causal_link":"Regime indicator."},
            {"rank":6,"name":"EU Storage vs 5yr Avg","value":19.2,"unit":"pp vs 5yr avg","signal":"BEARISH GAS","causal_link":"Storage surplus."},
            {"rank":7,"name":"DE Day-Ahead Power","value":82.5,"unit":"EUR/MWh","signal":"MODERATE","causal_link":"Benchmark power price."},
            {"rank":8,"name":"Total EU Gas Entry Flows","value":6050,"unit":"GWh/day","signal":"NORMAL","causal_link":"Supply flow indicator."},
        ],
    }

    narrative = generate_narrative(test_model_output, verbose=True)
    print("\n── NARRATIVE OUTPUT ────────────────────────────────────\n")
    print(narrative)
    save_narrative(narrative, test_model_output["run_date"])
