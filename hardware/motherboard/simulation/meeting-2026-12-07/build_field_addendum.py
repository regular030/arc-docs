"""Build the separate, evidence-bound 10 mm field presentation addendum.

This does not edit the Google presentation or its exported main PDF. Re-render
and visually inspect the two generated pages before delivering a rebuilt PDF.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A3, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph


HERE = Path(__file__).resolve().parent
SIM = HERE.parent
SOURCE = SIM / "power-field-10mm-current-2026-12-07.json"
FIGURE = SIM / "plots/power-fields-10mm-current-2026-12-07.png"
OUTPUT = HERE / "arc-motherboard-10mm-fields-addendum-2026-12-07.pdf"
RECORD = HERE / "field-addendum-delivery.json"
INK = colors.HexColor("#18212b")
GRAY = colors.HexColor("#536171")
RED = colors.HexColor("#b51f36")
LIGHT = colors.HexColor("#f2f4f6")
W, H = landscape(A3)
M = 54


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def paragraph(c: canvas.Canvas, text: str, x: float, top: float, width: float,
              size: float = 16, leading: float = 23, color=INK,
              bold: bool = False) -> float:
    style = ParagraphStyle(
        "p", fontName="ArialBold" if bold else "Arial", fontSize=size,
        leading=leading, textColor=color, alignment=TA_LEFT, spaceAfter=0,
    )
    p = Paragraph(text, style)
    _, height = p.wrap(width, H)
    p.drawOn(c, x, top - height)
    return top - height


def footer(c: canvas.Canvas, page: int) -> None:
    c.setFillColor(GRAY)
    c.setFont("Arial", 11)
    c.drawString(M, 31, "ARC motherboard | 7 December 2026 | Separate field addendum")
    c.drawRightString(W - M, 31, f"{page} / 2")


def build() -> dict:
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    assert data["status"] == "COMPLETED_CURRENT_10MM_NATIVE_EXPORTS_VERIFIED"
    assert data["solver_completion_verified"] is True
    assert data["frequency_hz"] == 1_000_000
    assert data["native_source_count"] == {"voltage": 3, "current": 18}
    assert data["board_pass"] is False and data["emissions_pass"] is False
    assert data["actual_ripple_or_device_load_claim"] is False
    assert data["observation_geometry"]["all_six_offsets_verified_mm"] == [10.0] * 6
    assert data["field_metrics"]["row_count"] == 42_252
    assert data["actual_sigma"]["status"] == "NOT_VERIFIED"
    assert data["actual_adaptive_convergence"]["status"] == "NOT_VERIFIED"
    native = data["auxiliary_native_evidence"]
    copper = native["copper_input_material"]
    assert copper["status"] == "VERIFIED_FROM_NATIVE_SOLVER_INPUT_TMAT"
    assert copper["input_conductivity_s_per_m"] == 58_000_000
    assert copper["requested_uniform_temperature_c"] == 100
    assert copper["effective_temperature_adjusted_conductivity_verified"] is False
    assert native["source_parameter_readback"]["verified_record_count"] == 4
    assert native["source_parameter_readback"]["complete_all_21_source_readback"] is False
    metrics = data["field_metrics"]
    eg = metrics["global"]["E"]["maximum"]
    hg = metrics["global"]["H"]["maximum"]
    assert abs(eg - 440.4439560879555) < 1e-9
    assert abs(hg - 3.6733027632946076) < 1e-9
    for field in ("E", "H"):
        assert metrics["global"][field]["maximum_coordinate_mm"][2] == -10.0

    pdfmetrics.registerFont(TTFont("Arial", "C:/Windows/Fonts/arial.ttf"))
    pdfmetrics.registerFont(TTFont("ArialBold", "C:/Windows/Fonts/arialbd.ttf"))
    c = canvas.Canvas(str(OUTPUT), pagesize=(W, H), invariant=1)
    c.setTitle("ARC motherboard: completed 10 mm field diagnostic")
    c.setAuthor("ARC")
    c.setSubject("Actual native field samples; artificial 1 MHz AC diagnostic, not board acceptance")

    # Page 1: plain-language interpretation with large measured sample values.
    c.setFillColor(RED)
    c.roundRect(M, H - 57, 180, 24, 4, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont("ArialBold", 12)
    c.drawString(M + 12, H - 49, "ARC / FIELD UPDATE")
    paragraph(c, "The 10 mm field test has finished", M, H - 82, W - 2*M, 36, 43, bold=True)
    paragraph(c, "A map of the calculated fields around the board - not a real-world noise test.",
              M, H - 139, W - 2*M, 19, 27, GRAY)

    gap = 26
    card_w = (W - 2*M - gap) / 2
    card_y, card_h = H - 328, 147
    for x, symbol, value, unit, meaning in (
        (M, "Electric field E", eg, "V/m", "Associated with changing voltage"),
        (M + card_w + gap, "Magnetic field H", hg, "A/m", "Associated with changing current"),
    ):
        c.setFillColor(LIGHT)
        c.roundRect(x, card_y, card_w, card_h, 9, fill=1, stroke=0)
        paragraph(c, symbol, x + 20, card_y + card_h - 16, card_w - 40, 19, 24, bold=True)
        value_text = f"{value:,.2f}" if symbol.startswith("Electric") else f"{value:.4f}"
        c.setFillColor(INK)
        c.setFont("ArialBold", 49)
        c.drawString(x + 20, card_y + 56, value_text)
        value_width = pdfmetrics.stringWidth(value_text, "ArialBold", 49)
        c.setFont("Arial", 22)
        c.drawString(x + 31 + value_width, card_y + 59, unit)
        paragraph(c, f"Highest sampled value, on the bottom observation face.<br/>{meaning}.",
                  x + 20, card_y + 37, card_w - 40, 13, 18, GRAY)

    paragraph(c, f"Top face: E {metrics['top']['E']['maximum']:.2f} V/m and H "
              f"{metrics['top']['H']['maximum']:.4f} A/m. "
              "42,252 finite samples on a box 10 mm beyond all six design bounds.",
              M, H - 350, W - 2*M, 16, 23, GRAY)

    left_top = H - 401
    left_bottom = paragraph(c, "What was driving this test?", M, left_top, card_w, 21, 28, bold=True)
    left_bottom = paragraph(c,
        "The model applies the <b>full 12 V, 3.3 V and 5 V amplitudes at 1 MHz</b>, "
        "with all source phases aligned. Loads include a 5 A Jetson test and "
        "3 A shared equally across 14 sensor connectors. These are deliberately "
        "artificial AC inputs, not measured converter ripple or a proven load budget.",
        M, left_bottom - 12, card_w, 17, 24)

    x2 = M + card_w + gap
    right_bottom = paragraph(c, "What do the colors mean?", x2, left_top, card_w, 21, 28, bold=True)
    right_bottom = paragraph(c,
        "Brighter areas have stronger calculated fields <b>in this test</b>. "
        "E and H have separate logarithmic color scales. The maps help locate "
        "possible coupling regions; they do not identify a failed component or "
        "a universal pass/fail threshold. The earlier 5 mm run used different "
        "copper and scope, so it is not a controlled distance comparison.",
        x2, right_bottom - 12, card_w, 17, 24)

    scope_top = min(left_bottom, right_bottom) - 21
    assert scope_top > 160, "Interpretation text overlaps evidence scope band"
    c.setFillColor(LIGHT)
    c.roundRect(M, 83, W - 2*M, 88, 7, fill=1, stroke=0)
    paragraph(c, "Evidence limits", M + 16, 157, W - 2*M - 32, 15, 20, bold=True)
    paragraph(c,
        "Native input copper conductivity: 58 MS/m. Requested temperature: 100 C; "
        "effective adjusted conductivity and actual adaptive convergence remain unverified. "
        "No fitted AC decouplers or active converter. RMS versus peak convention is not established. "
        "This is not an emissions, heating, actual-ripple or whole-board acceptance result.",
        M + 16, 132, W - 2*M - 32, 12.5, 17, GRAY)
    footer(c, 1)
    c.showPage()

    # Page 2: retain the full scientific figure, labels and its source scope.
    paragraph(c, "Where the calculated fields are strongest", M, H - 39, W - 2*M, 29, 36, bold=True)
    from reportlab.lib.utils import ImageReader
    image = ImageReader(str(FIGURE))
    iw, ih = image.getSize()
    available_w, available_h = W - 2*M, H - 170
    scale = min(available_w / iw, available_h / ih)
    draw_w, draw_h = iw * scale, ih * scale
    c.drawImage(image, (W - draw_w) / 2, 63 + (available_h - draw_h)/2,
                width=draw_w, height=draw_h, mask="auto")
    c.setFillColor(GRAY)
    c.setFont("Arial", 9.5)
    c.drawString(M, 48, "Sources: simulation/power-field-10mm-current-2026-12-07.json and plots/power-fields-10mm-current-2026-12-07.png")
    footer(c, 2)
    c.save()

    record = {
        "schema_version": 1,
        "recorded_on": "2026-12-07",
        "status": "BUILT_REQUIRES_RENDER_AND_VISUAL_REVIEW",
        "file": OUTPUT.name,
        "sha256": sha(OUTPUT),
        "page_count": 2,
        "page_format": "A3 landscape, presentation-friendly typography",
        "source_json": "../" + SOURCE.name,
        "source_json_sha256": sha(SOURCE),
        "source_figure": "../plots/" + FIGURE.name,
        "source_figure_sha256": sha(FIGURE),
        "native_case": data["native_project"] + "/" + data["simulation_name"],
        "sample_count": metrics["row_count"],
        "global_e_v_per_m": eg,
        "global_h_a_per_m": hg,
        "visual_review_verified": False,
        "separate_from_google_main_pdf": True,
        "google_presentation_updated": False,
        "main_google_pdf_changed": False,
        "no_solver_or_cad_change_from_this_document_build": True,
        "no_board_or_emissions_or_actual_ripple_pass": True,
        "source_amplitude_scope": (
            "Three voltage sources and the 5 A Jetson source independently read "
            "back from native tables; the other 17 currents use recorded creation "
            "arguments. No claim that all 21 amplitudes were independently read back."
        ),
        "speaker_script": (
            "The new field calculation has finished. We sampled a box ten millimetres "
            "outside the board. The largest electric-field sample was 440.44 volts per "
            "metre, and the largest magnetic-field sample was 3.6733 amps per metre. "
            "The bright areas tell us where this particular model concentrates the "
            "fields. We deliberately drove full voltage and current amplitudes at one "
            "megahertz, so this is not the actual regulator ripple. These maps help us "
            "understand possible coupling, but do not by themselves prove an emissions "
            "or hardware pass. The main presentation still closes with finalizing Ethernet."
        ),
    }
    RECORD.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    return record


if __name__ == "__main__":
    print(json.dumps(build(), indent=2))
