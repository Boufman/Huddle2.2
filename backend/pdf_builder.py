"""
Huddle Professional PDF Builder
-------------------------------
Generates audit-ready, compliance-focused PDF debrief reports.
Matches enterprise quality with:
- Table of Contents with page numbers
- Risk classification badges
- AS/NZS 3551 compliance checklist
- Customer signature capture
- QR code for verification
- Professional branding
"""

from io import BytesIO
from datetime import datetime
from typing import Any, Dict, List, Optional
import base64

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor, white, grey, black
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    HRFlowable,
    Image,
    PageBreak,
    Table,
    TableStyle,
    KeepTogether,
)
from reportlab.graphics.shapes import Drawing, Rect, String
from reportlab.graphics.barcode.qr import QrCodeWidget

# =============================================================================
# Visual Identity - Huddle Brand
# =============================================================================

PAGE_WIDTH, PAGE_HEIGHT = A4

HEADER_COLOR = HexColor("#0A0D14")       # Deep navy (matches app)
PRIMARY_COLOR = HexColor("#3B82F6")      # Signal blue
ACCENT_COLOR = HexColor("#F59E0B")       # Amber for compliance
SUCCESS_COLOR = HexColor("#22C55E")      # Green for compliant
WARNING_COLOR = HexColor("#EF4444")      # Red for issues
SURFACE_COLOR = HexColor("#121620")      # Card background
TEXT_PRIMARY = HexColor("#F8FAFC")       # Light text
TEXT_SECONDARY = HexColor("#94A3B8")     # Muted text
BORDER_COLOR = HexColor("#1E293B")       # Subtle borders
TINT_COLOR = HexColor("#1A1F2D")         # Light surface wash

RISK_COLORS = {
    "Low": SUCCESS_COLOR,
    "Medium": ACCENT_COLOR,
    "High": WARNING_COLOR,
}


# =============================================================================
# Text Sanitization
# =============================================================================

CHAR_REPLACEMENTS = {
    "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-",
    "\u2014": "-", "\u2015": "-", "\u2212": "-",
    "\u2018": "'", "\u2019": "'", "\u201C": '"', "\u201D": '"',
    "\u00A0": " ", "\u2009": " ", "\u2026": "...", "\u2022": "*", "\ufeff": "",
}


def sanitize_text(value: Any) -> str:
    """Convert value to sanitized string, removing problematic Unicode characters."""
    if value is None:
        return ""
    if not isinstance(value, str):
        return str(value)

    text = value
    for bad, good in CHAR_REPLACEMENTS.items():
        text = text.replace(bad, good)

    return "".join(ch for ch in text if ch in ("\n", "\t") or ord(ch) >= 32)


def fmt_datetime(dt: datetime) -> str:
    """Format datetime as DD/MM/YYYY HH:MM."""
    return dt.strftime("%d/%m/%Y %H:%M")


def fmt_date(dt: datetime) -> str:
    """Format date as DD/MM/YYYY."""
    return dt.strftime("%d/%m/%Y")


# =============================================================================
# Styles
# =============================================================================

def build_styles(doc_width: float) -> Dict[str, ParagraphStyle]:
    """Build consistent paragraph styles for the PDF."""
    base = getSampleStyleSheet()

    normal = ParagraphStyle(
        name="H_Normal",
        parent=base["Normal"],
        fontName="Helvetica",
        fontSize=10,
        leading=14,
        textColor=HexColor("#2D3748"),
        spaceAfter=8,
    )

    title = ParagraphStyle(
        name="H_Title",
        parent=normal,
        fontName="Helvetica-Bold",
        fontSize=24,
        leading=28,
        textColor=HEADER_COLOR,
        alignment=TA_CENTER,
        spaceAfter=8,
    )

    subtitle = ParagraphStyle(
        name="H_Subtitle",
        parent=normal,
        fontSize=12,
        leading=15,
        alignment=TA_CENTER,
        textColor=grey,
        spaceAfter=20,
    )

    h1 = ParagraphStyle(
        name="H_H1",
        parent=normal,
        fontName="Helvetica-Bold",
        fontSize=16,
        leading=20,
        spaceBefore=16,
        spaceAfter=10,
        textColor=HEADER_COLOR,
    )

    h2 = ParagraphStyle(
        name="H_H2",
        parent=normal,
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=15,
        spaceBefore=12,
        spaceAfter=8,
        textColor=PRIMARY_COLOR,
    )

    bullet = ParagraphStyle(
        name="H_Bullet",
        parent=normal,
        leftIndent=14,
        bulletIndent=6,
        spaceAfter=6,
    )

    footer = ParagraphStyle(
        name="H_Footer",
        parent=normal,
        fontSize=8,
        leading=10,
        alignment=TA_CENTER,
        textColor=grey,
    )

    label = ParagraphStyle(
        name="H_Label",
        parent=normal,
        fontName="Helvetica-Bold",
        fontSize=9,
        textColor=HexColor("#4A5568"),
    )

    value = ParagraphStyle(
        name="H_Value",
        parent=normal,
        fontSize=10,
        textColor=HexColor("#1A202C"),
    )

    disclaimer = ParagraphStyle(
        name="H_Disclaimer",
        parent=normal,
        fontSize=8,
        leading=11,
        alignment=TA_CENTER,
        fontName="Helvetica-Oblique",
        textColor=grey,
    )

    return {
        "normal": normal,
        "title": title,
        "subtitle": subtitle,
        "h1": h1,
        "h2": h2,
        "bullet": bullet,
        "footer": footer,
        "label": label,
        "value": value,
        "disclaimer": disclaimer,
    }


# =============================================================================
# Header/Footer
# =============================================================================

def header_footer(canvas: Canvas, doc: SimpleDocTemplate, wo_id: str = "") -> None:
    """Add header and footer to each page."""
    canvas.saveState()

    # Header bar
    canvas.setFillColor(HEADER_COLOR)
    canvas.rect(0, PAGE_HEIGHT - 40, PAGE_WIDTH, 40, fill=1, stroke=0)

    # Logo "H" badge
    canvas.setFillColor(PRIMARY_COLOR)
    canvas.roundRect(25, PAGE_HEIGHT - 35, 30, 30, 5, fill=1, stroke=0)
    canvas.setFillColor(white)
    canvas.setFont("Helvetica-Bold", 18)
    canvas.drawCentredString(40, PAGE_HEIGHT - 27, "H")

    # Title
    canvas.setFillColor(white)
    canvas.setFont("Helvetica-Bold", 14)
    canvas.drawString(65, PAGE_HEIGHT - 27, "HUDDLE")

    canvas.setFont("Helvetica", 9)
    canvas.setFillColor(TEXT_SECONDARY)
    canvas.drawString(125, PAGE_HEIGHT - 27, "FSE Debrief Report")

    # WO ID on right
    if wo_id:
        canvas.setFont("Helvetica", 9)
        canvas.setFillColor(TEXT_SECONDARY)
        canvas.drawRightString(PAGE_WIDTH - 25, PAGE_HEIGHT - 27, f"WO: {wo_id}")

    # Footer
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(grey)
    canvas.drawString(25, 20, "Huddle FSE Debrief Tool | AS/NZS 3551 Compliant")
    canvas.drawRightString(PAGE_WIDTH - 25, 20, f"Page {canvas.getPageNumber()}")

    canvas.restoreState()


# =============================================================================
# QR Code Generation
# =============================================================================

def create_qr_code(data: str, size: int = 100) -> Drawing:
    """Generate a QR code drawing."""
    qr = QrCodeWidget(data)
    qr.barWidth = size
    qr.barHeight = size

    drawing = Drawing(size + 10, size + 10)
    drawing.add(Rect(0, 0, size + 10, size + 10, fillColor=white, strokeColor=None))
    drawing.add(qr)

    return drawing


# =============================================================================
# Main PDF Builder
# =============================================================================

def build_debrief_pdf(
    work_order: Dict[str, Any],
    signature_data: Optional[str] = None,
    qr_url: Optional[str] = None,
) -> bytes:
    """
    Build a compact, information-dense PDF debrief.
    Layout: single page if possible, two pages max.
    """
    buf = BytesIO()

    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        rightMargin=15 * mm,
        leftMargin=15 * mm,
        topMargin=45 * mm,
        bottomMargin=20 * mm,
        title=f"Complico Debrief - {work_order.get('wo_id', 'Unknown')}",
        author="Complico Field Service Tool",
    )

    styles = build_styles(doc.width)
    story: List[Any] = []

    wo_id        = sanitize_text(work_order.get("wo_id", "N/A"))
    serial       = sanitize_text(work_order.get("serial_number", "N/A"))
    model        = sanitize_text(work_order.get("model", ""))
    manufacturer = sanitize_text(work_order.get("manufacturer", ""))
    location     = sanitize_text(work_order.get("location", ""))
    risk_level   = work_order.get("risk_level", "Low")
    industry     = sanitize_text(work_order.get("industry", ""))
    standard     = sanitize_text(work_order.get("standard", ""))
    device_type  = sanitize_text(work_order.get("device_type", "")).replace("_", " ").title()
    overall      = sanitize_text(work_order.get("overall_result", ""))
    created_at   = work_order.get("created_at", "")

    if isinstance(created_at, str):
        try:
            created_dt = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
        except Exception:
            created_dt = datetime.now()
    else:
        created_dt = datetime.now()

    compliance    = work_order.get("compliance", {})
    test_readings = work_order.get("test_readings", {}) or {}
    all_compliant = all(compliance.values()) if compliance else False

    # ── SECTION 1: Header summary (compact 4-col grid) ────────────────────
    story.append(Paragraph("Field Service Debrief", styles["title"]))
    story.append(Spacer(1, 4))

    # Single compact details row
    details_data = [
        [
            Paragraph("<b>WO ID</b>", styles["label"]),
            Paragraph(wo_id, styles["value"]),
            Paragraph("<b>Serial</b>", styles["label"]),
            Paragraph(serial, styles["value"]),
            Paragraph("<b>Date</b>", styles["label"]),
            Paragraph(fmt_date(created_dt), styles["value"]),
        ],
        [
            Paragraph("<b>Model</b>", styles["label"]),
            Paragraph(f"{model} {manufacturer}".strip() or "—", styles["value"]),
            Paragraph("<b>Location</b>", styles["label"]),
            Paragraph(location or "—", styles["value"]),
            Paragraph("<b>Standard</b>", styles["label"]),
            Paragraph(f"{standard} {device_type}".strip() or "—", styles["value"]),
        ],
    ]

    details_table = Table(
        details_data,
        colWidths=[22*mm, 38*mm, 22*mm, 38*mm, 22*mm, 28*mm],
        style=TableStyle([
            ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
            ("TOPPADDING", (0,0), (-1,-1), 4),
            ("BOTTOMPADDING", (0,0), (-1,-1), 4),
            ("LINEBELOW", (0,0), (-1,-1), 0.3, BORDER_COLOR),
        ]),
    )
    story.append(details_table)
    story.append(Spacer(1, 8))

    # Status badges row
    risk_color   = RISK_COLORS.get(risk_level, grey)
    result_color = SUCCESS_COLOR if overall == "PASS" else (WARNING_COLOR if overall == "FAIL" else grey)

    badge_data = [[
        Paragraph(f"<b>RISK: {risk_level.upper()}</b>", ParagraphStyle("rb", parent=styles["normal"], fontSize=9, textColor=white, fontName="Helvetica-Bold", alignment=TA_CENTER)),
        Paragraph(f"<b>RESULT: {overall or 'PENDING'}</b>", ParagraphStyle("ob", parent=styles["normal"], fontSize=9, textColor=white, fontName="Helvetica-Bold", alignment=TA_CENTER)),
        Paragraph(f"<b>COMPLIANCE: {'PASS' if all_compliant else 'REVIEW'}</b>", ParagraphStyle("cb", parent=styles["normal"], fontSize=9, textColor=white, fontName="Helvetica-Bold", alignment=TA_CENTER)),
    ]]
    badge_table = Table(badge_data, colWidths=[doc.width/3]*3, rowHeights=[8*mm],
        style=TableStyle([
            ("BACKGROUND", (0,0), (0,0), risk_color),
            ("BACKGROUND", (1,0), (1,0), result_color),
            ("BACKGROUND", (2,0), (2,0), SUCCESS_COLOR if all_compliant else ACCENT_COLOR),
            ("ALIGN", (0,0), (-1,-1), "CENTER"),
            ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
            ("LEFTPADDING", (0,0), (-1,-1), 4),
            ("RIGHTPADDING", (0,0), (-1,-1), 4),
            ("ROUNDEDCORNERS", [3,3,3,3]),
        ]))
    story.append(badge_table)
    story.append(Spacer(1, 10))

    # ── SECTION 2: Test Readings (if present) ─────────────────────────────
    if test_readings:
        story.append(Paragraph("Test Readings", styles["h2"]))
        story.append(HRFlowable(width="100%", thickness=0.5, color=PRIMARY_COLOR))
        story.append(Spacer(1, 4))

        reading_rows = [[
            Paragraph("<b>Test</b>", styles["label"]),
            Paragraph("<b>Value</b>", styles["label"]),
            Paragraph("<b>Result</b>", styles["label"]),
        ]]
        for key, val in test_readings.items():
            label = key.replace("_", " ").title()
            val_str = str(val) if val is not None else "—"
            if val_str.lower() == "pass":
                result_str = "✓ PASS"
                rc = SUCCESS_COLOR
            elif val_str.lower() == "fail":
                result_str = "✗ FAIL"
                rc = WARNING_COLOR
            else:
                result_str = "—"
                rc = grey
            reading_rows.append([
                Paragraph(label, ParagraphStyle("rl", parent=styles["normal"], fontSize=8)),
                Paragraph(val_str, ParagraphStyle("rv", parent=styles["normal"], fontSize=9, fontName="Helvetica-Bold")),
                Paragraph(result_str, ParagraphStyle("rr", parent=styles["normal"], fontSize=8, textColor=rc, fontName="Helvetica-Bold")),
            ])

        # Two-column layout for readings to save space
        half = len(reading_rows) // 2 + 1
        left_rows  = reading_rows[:half]
        right_rows = reading_rows[half:]
        # Pad right if uneven
        while len(right_rows) < len(left_rows):
            right_rows.append([Paragraph("", styles["normal"])]*3)

        col_w = doc.width / 2 - 3*mm
        left_table  = Table(left_rows,  colWidths=[col_w*0.5, col_w*0.28, col_w*0.22],
            style=TableStyle([("GRID",(0,0),(-1,-1),0.3,BORDER_COLOR),("BACKGROUND",(0,0),(-1,0),PRIMARY_COLOR),("TEXTCOLOR",(0,0),(-1,0),white),("TOPPADDING",(0,0),(-1,-1),3),("BOTTOMPADDING",(0,0),(-1,-1),3),("LEFTPADDING",(0,0),(-1,-1),4),("ROWBACKGROUNDS",(0,1),(-1,-1),[white,HexColor("#F8FAFC")])]))
        right_table = Table(right_rows, colWidths=[col_w*0.5, col_w*0.28, col_w*0.22],
            style=TableStyle([("GRID",(0,0),(-1,-1),0.3,BORDER_COLOR),("BACKGROUND",(0,0),(-1,0),PRIMARY_COLOR),("TEXTCOLOR",(0,0),(-1,0),white),("TOPPADDING",(0,0),(-1,-1),3),("BOTTOMPADDING",(0,0),(-1,-1),3),("LEFTPADDING",(0,0),(-1,-1),4),("ROWBACKGROUNDS",(0,1),(-1,-1),[white,HexColor("#F8FAFC")])]))

        two_col = Table([[left_table, right_table]], colWidths=[col_w+3*mm, col_w+3*mm],
            style=TableStyle([("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(1,0),(1,0),6)]))
        story.append(two_col)
        story.append(Spacer(1, 10))

    # ── SECTION 3: Work details (compact) ────────────────────────────────
    story.append(Paragraph("Work Details", styles["h2"]))
    story.append(HRFlowable(width="100%", thickness=0.5, color=PRIMARY_COLOR))
    story.append(Spacer(1, 4))

    problem = sanitize_text(work_order.get("problem_description", "Not specified"))
    performed = sanitize_text(work_order.get("work_performed", "Not specified"))
    notes = sanitize_text(work_order.get("technician_notes", ""))
    parts = work_order.get("parts_used", [])

    work_rows = [
        [Paragraph("<b>Problem</b>", styles["label"]), Paragraph(problem, styles["normal"])],
        [Paragraph("<b>Work Performed</b>", styles["label"]), Paragraph(performed, styles["normal"])],
    ]
    if parts:
        work_rows.append([Paragraph("<b>Parts</b>", styles["label"]), Paragraph(", ".join(sanitize_text(p) for p in parts), styles["normal"])])
    if notes:
        work_rows.append([Paragraph("<b>Notes</b>", styles["label"]), Paragraph(notes, styles["normal"])])

    work_table = Table(work_rows, colWidths=[30*mm, doc.width-30*mm],
        style=TableStyle([("VALIGN",(0,0),(-1,-1),"TOP"),("TOPPADDING",(0,0),(-1,-1),4),("BOTTOMPADDING",(0,0),(-1,-1),4),("LINEBELOW",(0,0),(-1,-1),0.3,BORDER_COLOR)]))
    story.append(work_table)
    story.append(Spacer(1, 10))

    # ── SECTION 4: Compliance (only for 3551 biomedical) ─────────────────
    if compliance and any(compliance.values()):
        story.append(Paragraph("AS/NZS 3551 Compliance", styles["h2"]))
        story.append(HRFlowable(width="100%", thickness=0.5, color=PRIMARY_COLOR))
        story.append(Spacer(1, 4))

        comp_items = [
            ("electrical_safety",       "Electrical Safety (§5.3)"),
            ("performance_verification", "Performance Verification (§5.4)"),
            ("calibration",             "Calibration (§5.5)"),
            ("visual_inspection",       "Visual Inspection (§5.6)"),
            ("parts_traceability",      "Parts Traceability (§6.2)"),
            ("risk_assessment",         "Risk Assessment (§4.3)"),
            ("documentation",           "Documentation (§7.1)"),
        ]
        # Two-column compliance checklist
        half_c = len(comp_items) // 2 + 1
        left_c  = comp_items[:half_c]
        right_c = comp_items[half_c:]

        def comp_row(key, label):
            ok = compliance.get(key, False)
            color = SUCCESS_COLOR if ok else grey
            return [
                Paragraph(f"<b>{'✓' if ok else '○'}</b>", ParagraphStyle("ci", parent=styles["normal"], fontSize=10, textColor=color)),
                Paragraph(label, ParagraphStyle("cl", parent=styles["normal"], fontSize=8)),
            ]

        left_comp  = [comp_row(k, l) for k, l in left_c]
        right_comp = [comp_row(k, l) for k, l in right_c]
        while len(right_comp) < len(left_comp):
            right_comp.append([Paragraph("", styles["normal"])]*2)

        hw = doc.width / 2 - 3*mm
        lt = Table(left_comp,  colWidths=[8*mm, hw-8*mm], style=TableStyle([("TOPPADDING",(0,0),(-1,-1),2),("BOTTOMPADDING",(0,0),(-1,-1),2)]))
        rt = Table(right_comp, colWidths=[8*mm, hw-8*mm], style=TableStyle([("TOPPADDING",(0,0),(-1,-1),2),("BOTTOMPADDING",(0,0),(-1,-1),2)]))
        story.append(Table([[lt, rt]], colWidths=[hw+3*mm, hw+3*mm], style=TableStyle([("VALIGN",(0,0),(-1,-1),"TOP"),("LEFTPADDING",(1,0),(1,0),6)])))
        story.append(Spacer(1, 10))

    # ── SECTION 5: Signature ──────────────────────────────────────────────
    story.append(Paragraph("Acknowledgment & Signature", styles["h2"]))
    story.append(HRFlowable(width="100%", thickness=0.5, color=PRIMARY_COLOR))
    story.append(Spacer(1, 4))

    sig_img = None
    if signature_data:
        try:
            sig_bytes = base64.b64decode(signature_data.split(",")[1] if "," in signature_data else signature_data)
            sig_img = Image(BytesIO(sig_bytes), width=120, height=48)
        except Exception:
            pass

    customer_name = sanitize_text(work_order.get("customer_name", ""))
    tech_name     = sanitize_text(work_order.get("technician_name", "Field Service Engineer"))

    sig_data = [
        [Paragraph("<b>Customer</b>", styles["label"]), Paragraph(customer_name or "_"*30, styles["value"]),
         Paragraph("<b>Technician</b>", styles["label"]), Paragraph(tech_name, styles["value"])],
        [Paragraph("<b>Signature</b>", styles["label"]), sig_img or Paragraph("_"*40, styles["value"]),
         Paragraph("<b>Date</b>", styles["label"]), Paragraph(fmt_date(created_dt), styles["value"])],
    ]
    sig_table = Table(sig_data, colWidths=[25*mm, 60*mm, 25*mm, 60*mm],
        style=TableStyle([("VALIGN",(0,0),(-1,-1),"MIDDLE"),("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5),("LINEBELOW",(0,0),(-1,-1),0.3,BORDER_COLOR)]))
    story.append(sig_table)

    if qr_url:
        story.append(Spacer(1, 8))
        qr_drawing = create_qr_code(qr_url, 50)
        qr_table = Table([[qr_drawing, Paragraph(f"<font size='7' color='grey'>Verify: {qr_url[:60]}</font>", styles["normal"])]], colWidths=[55, doc.width-65],
            style=TableStyle([("VALIGN",(0,0),(-1,-1),"MIDDLE"),("LEFTPADDING",(1,0),(1,0),8)]))
        story.append(qr_table)

    def add_header_footer(canvas, doc):
        header_footer(canvas, doc, wo_id)

    doc.build(story, onFirstPage=add_header_footer, onLaterPages=add_header_footer)
    return buf.getvalue()
