"""
report_builder.py
-----------------
Builds the final Word (.docx) desk note for the European Cross-Commodity Risk Pack.

Document structure:
  Header     : firm-style header with date and classification
  Section 1  : Monitor Metrics Table (chart image)
  Section 2  : SRMC & Spread Analysis (chart images)
  Section 3  : Storage Context (chart image)
  Section 4  : Analyst Narrative (3 paragraphs from LLM)
  Section 5  : Methodology & Data Sources
  Footer     : page number + disclaimer
"""

import os
import datetime
from docx import Document
from docx.shared import Inches, Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from config import OUTPUT_DIR, REPORT_NAME


# ── Colour constants (RGB) ────────────────────────────────────────────────────
NAVY  = RGBColor(0x0A, 0x23, 0x42)
TEAL  = RGBColor(0x1B, 0x6C, 0xA8)
AMBER = RGBColor(0xE8, 0xA0, 0x20)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LGREY = RGBColor(0xF2, 0xF4, 0xF6)
DGREY = RGBColor(0x4A, 0x4A, 0x4A)
RED   = RGBColor(0xC0, 0x39, 0x2B)
GREEN = RGBColor(0x1A, 0x7A, 0x4A)


# ── Helpers ───────────────────────────────────────────────────────────────────

def set_cell_bg(cell, hex_colour: str):
    """Set table cell background colour."""
    tc   = cell._tc
    tcPr = tc.get_or_add_tcPr()
    shd  = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_colour)
    tcPr.append(shd)


def add_run(para, text: str, bold=False, italic=False,
            size_pt=10, colour=None, font="Calibri"):
    run = para.add_run(text)
    run.bold   = bold
    run.italic = italic
    run.font.name = font
    run.font.size = Pt(size_pt)
    if colour:
        run.font.color.rgb = colour
    return run


def add_paragraph(doc, text="", bold=False, italic=False,
                  size_pt=10, colour=None, alignment=WD_ALIGN_PARAGRAPH.LEFT,
                  space_before=0, space_after=6):
    para = doc.add_paragraph()
    para.alignment = alignment
    para.paragraph_format.space_before = Pt(space_before)
    para.paragraph_format.space_after  = Pt(space_after)
    if text:
        add_run(para, text, bold=bold, italic=italic,
                size_pt=size_pt, colour=colour)
    return para


def add_section_heading(doc, text: str):
    """Navy bold section heading with bottom border."""
    para = doc.add_paragraph()
    para.paragraph_format.space_before = Pt(10)
    para.paragraph_format.space_after  = Pt(4)
    run = para.add_run(text.upper())
    run.bold = True
    run.font.name = "Calibri"
    run.font.size = Pt(9.5)
    run.font.color.rgb = NAVY

    # Bottom border
    pPr  = para._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bot  = OxmlElement("w:bottom")
    bot.set(qn("w:val"),   "single")
    bot.set(qn("w:sz"),    "6")
    bot.set(qn("w:space"), "1")
    bot.set(qn("w:color"), "0A2342")
    pBdr.append(bot)
    pPr.append(pBdr)
    return para


def set_col_width(table, col_idx: int, width_cm: float):
    for row in table.rows:
        row.cells[col_idx].width = Cm(width_cm)


# ── Header ────────────────────────────────────────────────────────────────────

def build_header(doc, run_date: str):
    """Two-line firm-style header."""
    section = doc.sections[0]
    header  = section.header

    # Clear default header content
    for para in header.paragraphs:
        para.clear()

    # Title line
    htable = header.add_table(1, 2, width=Inches(8.5))
    htable.alignment = WD_TABLE_ALIGNMENT.CENTER

    left_cell  = htable.cell(0, 0)
    right_cell = htable.cell(0, 1)

    lp = left_cell.paragraphs[0]
    lp.alignment = WD_ALIGN_PARAGRAPH.LEFT
    lr = lp.add_run("EU CROSS-COMMODITY RISK PACK")
    lr.bold = True
    lr.font.name = "Calibri"
    lr.font.size = Pt(11)
    lr.font.color.rgb = NAVY

    rp = right_cell.paragraphs[0]
    rp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    rr = rp.add_run(
        datetime.datetime.strptime(run_date, "%Y-%m-%d").strftime("%d %B %Y")
        + "  |  FOR INTERNAL USE ONLY"
    )
    rr.font.name  = "Calibri"
    rr.font.size  = Pt(8.5)
    rr.font.color.rgb = DGREY
    rr.italic = True

    # Remove table borders from header
    for row in htable.rows:
        for cell in row.cells:
            for border in ("top","bottom","left","right","insideH","insideV"):
                tc   = cell._tc
                tcPr = tc.get_or_add_tcPr()
                tcBd = OxmlElement("w:tcBorders")
                b    = OxmlElement(f"w:{border}")
                b.set(qn("w:val"), "none")
                tcBd.append(b)
                tcPr.append(tcBd)


# ── Footer ────────────────────────────────────────────────────────────────────

def build_footer(doc):
    section = doc.sections[0]
    footer  = section.footer
    for para in footer.paragraphs:
        para.clear()

    fp = footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER

    # Page number field
    run = fp.add_run()
    run.font.size = Pt(8)
    run.font.color.rgb = DGREY
    run.font.name = "Calibri"
    run.text = "Manaar Energy | EU Gas-Carbon-Power Monitor | "

    fldChar1 = OxmlElement("w:fldChar")
    fldChar1.set(qn("w:fldCharType"), "begin")
    instrText = OxmlElement("w:instrText")
    instrText.text = "PAGE"
    fldChar2 = OxmlElement("w:fldChar")
    fldChar2.set(qn("w:fldCharType"), "end")
    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)

    disc = fp.add_run(
        " | Data sources: GIE AGSI+, ENTSOG, ENTSO-E, Yahoo Finance (proxy). "
        "Not investment advice."
    )
    disc.font.size = Pt(7.5)
    disc.font.color.rgb = DGREY
    disc.font.name  = "Calibri"
    disc.italic = True


# ── Metrics Summary Table ─────────────────────────────────────────────────────

def build_metrics_table(doc, metrics: list, model_output: dict):
    """Formatted 8-metric monitor table embedded directly in the Word doc."""

    add_section_heading(doc, "Daily Monitor Metrics")

    signal_colours = {
        "BULLISH": "1A7A4A", "BEARISH": "C0392B",
        "BULLISH GAS": "1A7A4A", "BEARISH GAS": "C0392B",
        "HIGH": "C0392B", "LOW": "1A7A4A",
        "NEUTRAL": "7D6608", "MODERATE": "7D6608", "NORMAL": "7D6608",
        "TIGHT": "C0392B", "AMPLE": "1A7A4A",
        "COAL MARGINAL": "C0392B", "GAS MARGINAL": "1A7A4A",
        "INJECTING": "1A7A4A", "WITHDRAWING": "C0392B", "FLAT": "7D6608",
    }

    col_names   = ["#", "Metric", "Value", "Unit", "Signal", "Causal Link"]
    col_widths  = [0.6, 3.8, 1.2, 2.5, 2.4, 6.5]

    table = doc.add_table(rows=1, cols=6)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"

    # Header row
    hdr_cells = table.rows[0].cells
    for i, (name, w) in enumerate(zip(col_names, col_widths)):
        cell = hdr_cells[i]
        cell.width = Cm(w)
        set_cell_bg(cell, "0A2342")
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(name)
        r.bold = True
        r.font.name = "Calibri"
        r.font.size = Pt(8.5)
        r.font.color.rgb = WHITE
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    # Data rows
    for i, m in enumerate(metrics):
        row   = table.add_row()
        cells = row.cells
        bg    = "F2F4F6" if i % 2 == 0 else "FFFFFF"

        data = [
            str(m["rank"]),
            m["name"],
            str(m["value"]),
            m["unit"],
            m["signal"],
            m["causal_link"],
        ]

        for j, (text, w) in enumerate(zip(data, col_widths)):
            cell = cells[j]
            cell.width = Cm(w)
            set_cell_bg(cell, bg)
            p = cell.paragraphs[0]

            if j == 4:  # Signal — coloured bold
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                r = p.add_run(text)
                r.bold = True
                r.font.name = "Calibri"
                r.font.size = Pt(8)
                colour_hex = signal_colours.get(text, "7D6608")
                r.font.color.rgb = RGBColor(
                    int(colour_hex[0:2], 16),
                    int(colour_hex[2:4], 16),
                    int(colour_hex[4:6], 16),
                )
            elif j == 0:  # Rank
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                r = p.add_run(text)
                r.bold = True
                r.font.name = "Calibri"
                r.font.size = Pt(8.5)
                r.font.color.rgb = NAVY
            elif j == 2:  # Value
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                r = p.add_run(text)
                r.font.name = "Calibri"
                r.font.size = Pt(8.5)
            else:
                p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                r = p.add_run(text)
                r.font.name = "Calibri"
                r.font.size = Pt(8.5)
                if j == 1:
                    r.bold = True

            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after  = Pt(2)

    doc.add_paragraph()


# ── Chart Images ──────────────────────────────────────────────────────────────

def insert_chart(doc, path: str, caption: str, width_inches: float = 6.2):
    if os.path.exists(path):
        para = doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = para.add_run()
        run.add_picture(path, width=Inches(width_inches))

        cap = doc.add_paragraph(caption)
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap.paragraph_format.space_after = Pt(10)
        r = cap.runs[0]
        r.font.size   = Pt(8)
        r.font.italic = True
        r.font.color.rgb = DGREY
        r.font.name = "Calibri"
    else:
        add_paragraph(doc, f"[Chart not found: {path}]", italic=True, colour=RED)


# ── Narrative ─────────────────────────────────────────────────────────────────

def build_narrative_section(doc, narrative: str):
    add_section_heading(doc, "Market Analysis")

    paragraphs = [p.strip() for p in narrative.split("\n\n") if p.strip()]
    labels     = ["Market Snapshot", "Transmission Logic", "Risk & Watch"]

    for i, para_text in enumerate(paragraphs):
        if i < len(labels):
            lbl = doc.add_paragraph()
            lbl.paragraph_format.space_before = Pt(6)
            lbl.paragraph_format.space_after  = Pt(1)
            lr = lbl.add_run(labels[i].upper())
            lr.bold = True
            lr.font.name = "Calibri"
            lr.font.size = Pt(8.5)
            lr.font.color.rgb = TEAL

        body = doc.add_paragraph()
        body.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        body.paragraph_format.space_before = Pt(0)
        body.paragraph_format.space_after  = Pt(8)
        br = body.add_run(para_text)
        br.font.name = "Calibri"
        br.font.size = Pt(10)
        br.font.color.rgb = DGREY


# ── Methodology ───────────────────────────────────────────────────────────────

def build_methodology(doc, model_output: dict):
    add_section_heading(doc, "Methodology & Data Sources")

    inp  = model_output["inputs"]
    srmc = model_output["srmc"]

    lines = [
        ("SRMC Formula",
         f"SRMC_gas = TTF/η_gas + EI_gas×EUA = {inp['ttf']}/{0.50} + 0.202×{inp['eua']} = {srmc['gas_srmc']} EUR/MWh"),
        ("",
         f"SRMC_coal = Coal/η_coal + EI_coal×EUA = {inp['coal_eur_mwh']}/{0.37} + 0.341×{inp['eua']} = {srmc['coal_srmc']} EUR/MWh"),
        ("Fuel Switch",
         f"TTF* = η_gas × [Coal/η_coal + EUA×(EI_coal − EI_gas)] = {srmc['switch_price']} EUR/MWh"),
        ("Gas Storage",  "GIE AGSI+ EU aggregate working gas storage (agsi.gie.eu). API key required."),
        ("Pipeline Flows","ENTSOG Transparency Platform (transparency.entsog.eu). Public API."),
        ("Power Prices", "ENTSO-E Transparency Platform (web-api.tp.entsoe.eu). Registration required."),
        ("TTF / EUA",    "Yahoo Finance proxy tickers. For production use, source from ICE or Bloomberg."),
        ("Coal Price",   f"API2 Rotterdam reference: ${model_output['inputs'].get('coal_eur_mwh', 15.26)*1.08:.0f}/t. No free live feed available."),
    ]

    table = doc.add_table(rows=0, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    table.style = "Table Grid"

    for i, (label, value) in enumerate(lines):
        row = table.add_row()
        bg  = "F2F4F6" if i % 2 == 0 else "FFFFFF"

        lc = row.cells[0]
        lc.width = Cm(3.8)
        set_cell_bg(lc, bg)
        lp = lc.paragraphs[0]
        lp.paragraph_format.space_before = Pt(2)
        lp.paragraph_format.space_after  = Pt(2)
        if label:
            lr = lp.add_run(label)
            lr.bold = True
            lr.font.name = "Calibri"
            lr.font.size = Pt(8.5)
            lr.font.color.rgb = NAVY

        vc = row.cells[1]
        vc.width = Cm(13.2)
        set_cell_bg(vc, bg)
        vp = vc.paragraphs[0]
        vp.paragraph_format.space_before = Pt(2)
        vp.paragraph_format.space_after  = Pt(2)
        vr = vp.add_run(value)
        vr.font.name = "Calibri"
        vr.font.size = Pt(8.5)
        vr.font.color.rgb = DGREY


# ── Title Block ───────────────────────────────────────────────────────────────

def build_title(doc, run_date: str):
    """Large title block at top of page 1."""
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.LEFT
    title.paragraph_format.space_before = Pt(4)
    title.paragraph_format.space_after  = Pt(2)
    tr = title.add_run("European Gas · Carbon · Power")
    tr.bold = True
    tr.font.name = "Calibri"
    tr.font.size = Pt(18)
    tr.font.color.rgb = NAVY

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.LEFT
    sub.paragraph_format.space_before = Pt(0)
    sub.paragraph_format.space_after  = Pt(2)
    sr = sub.add_run(
        "Cross-Commodity Risk Pack  |  "
        + datetime.datetime.strptime(run_date, "%Y-%m-%d").strftime("%d %B %Y")
    )
    sr.font.name = "Calibri"
    sr.font.size = Pt(11)
    sr.font.color.rgb = TEAL

    # Divider line
    div = doc.add_paragraph()
    div.paragraph_format.space_before = Pt(2)
    div.paragraph_format.space_after  = Pt(8)
    pPr  = div._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    bot  = OxmlElement("w:bottom")
    bot.set(qn("w:val"),   "single")
    bot.set(qn("w:sz"),    "12")
    bot.set(qn("w:space"), "1")
    bot.set(qn("w:color"), "1B6CA8")
    pBdr.append(bot)
    pPr.append(pBdr)


# ── Master Builder ────────────────────────────────────────────────────────────

def build_report(model_output: dict, chart_paths: dict, narrative: str) -> str:
    """
    Assembles the full Word report.

    Args:
        model_output : output from model.run_model()
        chart_paths  : output from charts.generate_all_charts()
        narrative    : output from llm_narrative.generate_narrative()

    Returns:
        Path to the saved .docx file
    """

    doc      = Document()
    run_date = model_output["run_date"]

    # Page margins
    for section in doc.sections:
        section.top_margin    = Cm(2.0)
        section.bottom_margin = Cm(1.8)
        section.left_margin   = Cm(2.2)
        section.right_margin  = Cm(2.2)

    # Default paragraph style
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(10)

    # ── Build sections ────────────────────────────────────────────
    build_header(doc, run_date)
    build_footer(doc)
    build_title(doc, run_date)

    # Monitor table (text-based in Word — more editable than image)
    build_metrics_table(doc, model_output["metrics"], model_output)

    # Charts
    add_section_heading(doc, "SRMC & Spread Analysis")
    insert_chart(doc,
                 chart_paths.get("srmc_waterfall", ""),
                 "Figure 1: SRMC cost build-up — gas vs coal (EUR/MWh electrical output)")
    insert_chart(doc,
                 chart_paths.get("spread_comparison", ""),
                 "Figure 2: Clean Spark Spread vs Clean Dark Spread — Germany day-ahead")

    add_section_heading(doc, "Storage Context")
    insert_chart(doc,
                 chart_paths.get("storage_gauge", ""),
                 "Figure 3: EU gas storage vs 5-year seasonal average")

    # Narrative
    build_narrative_section(doc, narrative)

    # Methodology
    build_methodology(doc, model_output)

    # Save
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    filename    = f"{REPORT_NAME}_{run_date}.docx"
    output_path = os.path.join(OUTPUT_DIR, filename)
    doc.save(output_path)
    print(f"  Report saved: {output_path}")

    return output_path


# ── Standalone test ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    import datetime
    from charts import generate_all_charts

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
            "interpretation": "Storage 19.2pp above 5yr avg — supply buffer ample, downward TTF pressure"
        },
        "flows"    : {"total_entry_gwh": 6050},
        "metrics"  : [
            {"rank":1,"name":"TTF Front-Month","value":34.5,"unit":"EUR/MWh","signal":"NEUTRAL","causal_link":"Primary gas cost input into SRMC; directly sets gas plant marginal cost and the floor for power prices when gas is merit-order setter."},
            {"rank":2,"name":"EUA Carbon Price","value":67.2,"unit":"EUR/tCO2","signal":"NEUTRAL","causal_link":"Carbon cost adds EUR/MWh to SRMC of both gas and coal plant. At current levels: +13.6 EUR/MWh to gas SRMC, +22.9 EUR/MWh to coal SRMC."},
            {"rank":3,"name":"Gas SRMC (CCGT)","value":82.57,"unit":"EUR/MWh","signal":"MODERATE","causal_link":"Theoretical minimum power price when gas sets the merit order. DA price near SRMC gas confirms gas as price-setter."},
            {"rank":4,"name":"Clean Spark Spread (DE)","value":-0.07,"unit":"EUR/MWh","signal":"BEARISH","causal_link":"Gas plant profitability signal. Negative CSS means gas plants loss-making — reduces gas burn, weighs on TTF."},
            {"rank":5,"name":"Fuel Switching Signal","value":25.29,"unit":"EUR/MWh TTF thresh","signal":"COAL MARGINAL","causal_link":"TTF (34.5) > switch price (25.29). Coal is marginal — suppresses power sector gas demand."},
            {"rank":6,"name":"EU Storage vs 5yr Avg","value":19.2,"unit":"pp vs 5yr avg","signal":"BEARISH GAS","causal_link":"Storage 19.2pp above 5yr avg — ample supply buffer, downward TTF pressure."},
            {"rank":7,"name":"DE Day-Ahead Power","value":82.5,"unit":"EUR/MWh","signal":"MODERATE","causal_link":"German DA benchmark. CSS=-0.07 vs CDS=18.34 confirms coal setting price today, not gas."},
            {"rank":8,"name":"Total EU Gas Entry Flows","value":6050,"unit":"GWh/day","signal":"NORMAL","causal_link":"Aggregate supply indicator. Normal flows sustaining injection pace; no near-term tightness signal."},
        ],
    }

    test_narrative = (
        "TTF front-month is trading at 34.5 EUR/MWh against an EUA price of 67.2 EUR/tCO\u2082, "
        "with German day-ahead power clearing at 82.5 EUR/MWh. The SRMC model places gas generation "
        "cost at 82.57 EUR/MWh and coal at 64.16 EUR/MWh, putting the fuel switching price at "
        "25.29 EUR/MWh TTF. With TTF above the switching threshold, coal plant is marginal across "
        "NW European markets today.\n\n"
        "The cross-commodity transmission mechanism is functioning as expected: the Clean Spark "
        "Spread for Germany stands at -0.07 EUR/MWh, leaving gas-fired CCGTs loss-making, while "
        "the Clean Dark Spread of 18.34 EUR/MWh confirms coal plant remains firmly in the money. "
        "This spread configuration suppresses gas demand from the power sector, removing a key "
        "marginal buyer from the TTF prompt market. EU storage is 71.2% full, running +19.2pp "
        "ahead of the five-year seasonal average and currently injecting, providing a comfortable "
        "supply buffer that limits the upside for prompt TTF prices.\n\n"
        "The primary upside risk to TTF is a sharp move lower in EUA prices: a sustained drop "
        "below ~55 EUR/tCO\u2082 would meaningfully compress the coal SRMC advantage and potentially "
        "restore gas to the marginal position below the current 25.29 EUR/MWh switching price. "
        "On the supply side, any reduction in Norwegian pipeline nominations or slower-than-expected "
        "LNG send-out rates would tighten the injection-season balance and provide prompt price support. "
        "Watch the TTF/25.29 EUR/MWh switching level as the key regime threshold."
    )

    chart_paths = generate_all_charts(test_model_output, verbose=False)
    path = build_report(test_model_output, chart_paths, test_narrative)
    print(f"\nReport built: {path}")
