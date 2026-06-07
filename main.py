"""
main.py
-------
Master orchestrator for the European Cross-Commodity Risk Pack.

Runs the full pipeline in sequence:
  1. Fetch all live market data      (data_pipeline.py)
  2. Run the quantitative model      (model.py)
  3. Generate charts                 (charts.py)
  4. Draft narrative via LLM         (llm_narrative.py)
  5. Build the Word report           (report_builder.py)

HOW TO RUN ON YOUR MAC:
  1. Open Terminal
  2. Navigate to this folder:
       cd /path/to/euro_gas_risk_pack
  3. (First time only) Install libraries:
       pip install requests pandas yfinance anthropic matplotlib python-docx
  4. Set your Anthropic API key (for live narrative):
       export ANTHROPIC_API_KEY="your-key-from-console.anthropic.com"
  5. Run:
       python main.py

OUTPUT:
  outputs/charts/          — 4 chart PNG files
  outputs/narrative_*.txt  — drafted narrative text
  outputs/EU_Cross_Commodity_Risk_Pack_YYYY-MM-DD.docx  — final Word report
"""

import datetime
import sys
import os

def main():
    print("\n" + "=" * 60)
    print("  EU CROSS-COMMODITY RISK PACK")
    print(f"  {datetime.date.today().strftime('%A, %d %B %Y')}")
    print("=" * 60)

    # ── Step 1: Data Pipeline ─────────────────────────────────────
    print("\n[STEP 1/5] Running data pipeline...")
    from data_pipeline import fetch_all_data
    data = fetch_all_data(verbose=True)

    # ── Step 2: Model ─────────────────────────────────────────────
    print("[STEP 2/5] Running quantitative model...")
    from model import run_model
    model_output = run_model(data, verbose=True)

    # ── Step 3: Charts ────────────────────────────────────────────
    print("[STEP 3/5] Generating charts...")
    from charts import generate_all_charts
    chart_paths = generate_all_charts(model_output, verbose=True)

    # ── Step 4: LLM Narrative ─────────────────────────────────────
    print("[STEP 4/5] Drafting narrative...")
    from llm_narrative import generate_narrative, save_narrative
    narrative = generate_narrative(model_output, verbose=True)
    save_narrative(narrative, model_output["run_date"])

    # ── Step 5: Word Report ───────────────────────────────────────
    print("[STEP 5/5] Building Word report...")
    from report_builder import build_report
    report_path = build_report(model_output, chart_paths, narrative)

    # ── Done ──────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("  PIPELINE COMPLETE")
    print("=" * 60)
    print(f"\n  Report:  {report_path}")
    print(f"  Charts:  outputs/charts/")
    print(f"  Narrative: outputs/narrative_{model_output['run_date']}.txt")
    print("\n  Upload the outputs/ folder to GitHub and attach the")
    print("  .docx report to your submission email.")
    print("=" * 60 + "\n")

    return report_path


if __name__ == "__main__":
    main()
