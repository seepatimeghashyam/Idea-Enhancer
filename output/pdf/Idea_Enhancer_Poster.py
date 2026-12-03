from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.graphics import renderPDF
from reportlab.lib import colors
from reportlab.lib.pagesizes import A1
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph


OUT = Path(__file__).resolve().parent
PDF = OUT / "Idea_Enhancer_Project_Poster.pdf"
PAGE_W, PAGE_H = A1
W_MM, H_MM = PAGE_W / mm, PAGE_H / mm

NAVY = colors.HexColor("#345D7D")
NAVY_2 = colors.HexColor("#E0DED3")
INK = colors.HexColor("#3E392F")
MUTED = colors.HexColor("#716A5F")
PAPER = colors.HexColor("#ECEAE0")
WHITE = colors.HexColor("#F8F6EF")
GOLD = colors.HexColor("#E4A51A")
GOLD_DARK = colors.HexColor("#925916")
GOLD_SOFT = colors.HexColor("#FFF1C6")
TEAL = colors.HexColor("#345D7D")
TEAL_SOFT = colors.HexColor("#E6EBEF")
BLUE = colors.HexColor("#345D7D")
BLUE_SOFT = colors.HexColor("#E6EBEF")
LINE = colors.HexColor("#B8C3CA")
PALE = colors.HexColor("#F8F6EF")


def paragraph(c: canvas.Canvas, text: str, x_mm: float, top_mm: float, width_mm: float,
              size: float = 12.5, leading: float = 18, color=INK,
              font: str = "Helvetica") -> float:
    style = ParagraphStyle(
        name="poster",
        fontName=font,
        fontSize=size,
        leading=leading,
        textColor=color,
        spaceAfter=0,
        spaceBefore=0,
        splitLongWords=1,
        allowWidows=0,
        allowOrphans=0,
    )
    p = Paragraph(escape(text).replace("\n", "<br/>"), style)
    w, h = p.wrap(width_mm * mm, PAGE_H)
    p.drawOn(c, x_mm * mm, PAGE_H - top_mm * mm - h)
    return h / mm


def paragraph_markup(c: canvas.Canvas, markup: str, x_mm: float, top_mm: float, width_mm: float,
                     size: float = 12.5, leading: float = 18, color=INK,
                     font: str = "Helvetica") -> float:
    style = ParagraphStyle(
        name="poster_markup",
        fontName=font,
        fontSize=size,
        leading=leading,
        textColor=color,
        spaceAfter=0,
        spaceBefore=0,
        splitLongWords=1,
        allowWidows=0,
        allowOrphans=0,
    )
    p = Paragraph(markup, style)
    w, h = p.wrap(width_mm * mm, PAGE_H)
    p.drawOn(c, x_mm * mm, PAGE_H - top_mm * mm - h)
    return h / mm


def draw_panel(c: canvas.Canvas, x: float, top: float, width: float, height: float,
               title: str, number: str, accent=GOLD) -> tuple[float, float]:
    y = PAGE_H - (top + height) * mm
    c.setFillColor(WHITE)
    c.setStrokeColor(LINE)
    c.setLineWidth(0.8)
    c.roundRect(x * mm, y, width * mm, height * mm, 4.5 * mm, fill=1, stroke=1)
    band_h = 13.5
    c.setFillColor(accent)
    c.roundRect(x * mm, PAGE_H - (top + band_h) * mm, width * mm, band_h * mm, 4.5 * mm, fill=1, stroke=0)
    c.rect(x * mm, PAGE_H - (top + band_h) * mm, width * mm, 4.5 * mm, fill=1, stroke=0)
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 10.5)
    c.drawString((x + 5) * mm, PAGE_H - (top + 9.5) * mm, number)
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 17)
    c.drawString((x + 17) * mm, PAGE_H - (top + 9.5) * mm, title.upper())
    return x + 6.5, top + band_h + 4.5


def bullet(c: canvas.Canvas, text: str, x: float, top: float, width: float,
           size: float = 12.2, leading: float = 17.6, accent=TEAL) -> float:
    y = PAGE_H - (top + 2.3) * mm
    c.setFillColor(accent)
    c.circle(x * mm + 1.2 * mm, y, 1.05 * mm, fill=1, stroke=0)
    h = paragraph(c, text, x + 5, top, width - 5, size=size, leading=leading)
    return h + 3.3


def draw_qr(c: canvas.Canvas, value: str, x: float, top: float, size: float) -> None:
    widget = QrCodeWidget(value, barLevel="M")
    x0, y0, x1, y1 = widget.getBounds()
    dw, dh = x1 - x0, y1 - y0
    drawing = Drawing(size * mm, size * mm, transform=[size * mm / dw, 0, 0, size * mm / dh, 0, 0])
    drawing.add(widget)
    renderPDF.draw(drawing, c, x * mm, PAGE_H - (top + size) * mm)


def rounded_label(c: canvas.Canvas, text: str, x: float, top: float, fill, fg,
                  font_size: float = 9.5, pad_x: float = 4.4, h: float = 8.3) -> float:
    width = stringWidth(text, "Helvetica-Bold", font_size) / mm + pad_x * 2
    y = PAGE_H - (top + h) * mm
    c.setFillColor(fill)
    c.roundRect(x * mm, y, width * mm, h * mm, h * mm / 2, fill=1, stroke=0)
    c.setFillColor(fg)
    c.setFont("Helvetica-Bold", font_size)
    c.drawCentredString((x + width / 2) * mm, y + (h - font_size / 2.8) * mm, text)
    return width


def draw_header(c: canvas.Canvas) -> None:
    margin = 14
    top = 14
    height = 145
    y = PAGE_H - (top + height) * mm
    c.setFillColor(colors.HexColor("#DEDDD2"))
    c.roundRect(margin * mm, y, (W_MM - 2 * margin) * mm, height * mm, 7 * mm, fill=1, stroke=0)
    c.setFillColor(GOLD)
    c.roundRect(margin * mm, PAGE_H - (top + 3.1) * mm, (W_MM - 2 * margin) * mm, 3.1 * mm, 1.4 * mm, fill=1, stroke=0)

    # Compact project mark, replacing a raster logo so the poster prints sharply.
    cx, cy = 43 * mm, PAGE_H - 49 * mm
    c.setFillColor(NAVY_2)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1.4)
    c.circle(cx, cy, 19 * mm, fill=1, stroke=1)
    c.setStrokeColor(colors.HexColor("#8EA4B3"))
    c.setLineWidth(1.1)
    c.arc(cx - 10 * mm, cy - 10 * mm, cx + 10 * mm, cy + 10 * mm, 25, 310)
    c.setFillColor(GOLD)
    c.setFont("Helvetica-Bold", 20)
    c.drawCentredString(cx, cy - 6.5 * mm, "IE")
    c.setFillColor(MUTED)
    c.setFont("Helvetica-Bold", 7.5)
    c.drawCentredString(cx, cy - 12.1 * mm, "IDEA ENHANCER")

    text_x = 71 * mm
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 17)
    c.drawString(text_x, PAGE_H - 29 * mm, "RV COLLEGE OF ENGINEERING")
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 11.5)
    c.drawString(text_x, PAGE_H - 37 * mm, "BENGALURU - 560059  |  DEPARTMENT OF COMPUTER SCIENCE & ENGINEERING")

    # Project title and one-line summary.
    title = "IDEA ENHANCER"
    c.setFillColor(GOLD_DARK)
    c.setFont("Helvetica-Bold", 52)
    c.drawCentredString(PAGE_W / 2, PAGE_H - 65 * mm, title)
    c.setFillColor(GOLD_DARK)
    c.setFont("Helvetica-Bold", 17)
    c.drawCentredString(PAGE_W / 2, PAGE_H - 76 * mm, "EVIDENCE-LED PROJECT DISCOVERY & IDEA REFINEMENT")
    c.setStrokeColor(colors.HexColor("#A9B5B8"))
    c.setLineWidth(0.7)
    c.line(25 * mm, PAGE_H - 84 * mm, (W_MM - 25) * mm, PAGE_H - 84 * mm)

    # Explicit editable student identity slots per the project owner's request.
    c.setFillColor(MUTED)
    c.setFont("Helvetica-Bold", 10)
    c.drawString(27 * mm, PAGE_H - 94 * mm, "PROJECT TEAM - COMPLETE NAMES AND USNs")
    c.setFillColor(INK)
    c.setFont("Helvetica", 10.5)
    x_name = 27 * mm
    x_usn = 91 * mm
    for idx, top_mm in enumerate((101, 110, 119), start=1):
        baseline = PAGE_H - top_mm * mm
        c.setFillColor(MUTED)
        c.setFont("Helvetica-Bold", 9)
        c.drawString(x_name, baseline, f"{idx}.")
        c.setStrokeColor(colors.HexColor("#A9B5B8"))
        c.setLineWidth(0.65)
        c.line(x_name + 7 * mm, baseline - 1.4 * mm, x_name + 57 * mm, baseline - 1.4 * mm)
        c.drawString(x_usn, baseline, "USN")
        c.line(x_usn + 9 * mm, baseline - 1.4 * mm, x_usn + 48 * mm, baseline - 1.4 * mm)
    mentor_x = 335 * mm
    mentor_top = 101
    c.setFillColor(GOLD_DARK)
    c.setFont("Helvetica-Bold", 10)
    c.drawString(mentor_x, PAGE_H - mentor_top * mm, "PROJECT MENTOR")
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(mentor_x, PAGE_H - (mentor_top + 10) * mm, "Dr. Sindhu D V")
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 9.5)
    c.drawString(mentor_x, PAGE_H - (mentor_top + 17) * mm, "Department of Computer Science & Engineering")


def draw_left(c: canvas.Canvas, x: float, top: float, width: float) -> None:
    gap = 6
    px, py = draw_panel(c, x, top, width, 82, "Introduction", "01", GOLD)
    paragraph(c,
        "Engineering students need to understand what related projects, research papers, and software already exist before committing time to a new idea. Idea Enhancer brings local project records and live research discovery into one evidence-first workflow, helping students explore overlap and identify directions to investigate further.",
        px, py, width - 13, size=12.4, leading=17.5)

    top += 82 + gap
    px, py = draw_panel(c, x, top, width, 82, "Problem Definition", "02", GOLD)
    paragraph(c,
        "Relevant prior work is spread across institutional archives, academic indexes, and code repositories. Keyword-only searches can miss related wording, while AI-generated claims without traceable sources can mislead. Students need a unified search that exposes its evidence and clearly states what it cannot prove.",
        px, py, width - 13, size=12.4, leading=17.5)

    top += 82 + gap
    px, py = draw_panel(c, x, top, width, 125, "Objectives", "03", GOLD)
    objectives = [
        "Search a curated local collection of engineering projects, papers, and repositories.",
        "Discover current papers and open-source projects through online providers when selected.",
        "Combine lexical and semantic ranks with Reciprocal Rank Fusion (RRF).",
        "Present source links and evidence, then use Gemini to suggest evidence-grounded refinements.",
    ]
    cursor = py
    for item in objectives:
        cursor += bullet(c, item, px, cursor, width - 13, size=11.8, leading=16.7)

    top += 125 + gap
    px, py = draw_panel(c, x, top, width, 282, "Methodology", "04", GOLD)
    steps = [
        ("01", "Describe the idea", "Student submits a problem statement and selects Hybrid, Offline, or Live mode.", BLUE),
        ("02", "Retrieve candidates", "BM25 finds lexical matches; BGE embeddings support semantic retrieval on the local or live candidate pool.", TEAL),
        ("03", "Fuse ranked lists", "RRF combines rank positions into one ordered list. The score is used for ordering, not shown as a similarity percentage.", GOLD_DARK),
        ("04", "Inspect evidence", "Result cards retain source, rank signals, and links. Provider availability is reported separately.", BLUE),
        ("05", "Refine with Gemini", "Optional enhancement uses retrieved evidence for overlap analysis and separates general advice from evidence-backed claims.", TEAL),
    ]
    card_x = px + 3
    card_w = width - 21
    step_h = 43
    cursor = py + 1
    for index, (num, heading, desc, accent) in enumerate(steps):
        y = PAGE_H - (cursor + step_h) * mm
        c.setFillColor(PALE)
        c.setStrokeColor(LINE)
        c.setLineWidth(0.6)
        c.roundRect(card_x * mm, y, card_w * mm, step_h * mm, 3 * mm, fill=1, stroke=1)
        c.setFillColor(accent)
        c.circle((card_x + 9) * mm, PAGE_H - (cursor + 13) * mm, 5.8 * mm, fill=1, stroke=0)
        c.setFillColor(WHITE)
        c.setFont("Helvetica-Bold", 10)
        c.drawCentredString((card_x + 9) * mm, PAGE_H - (cursor + 14.1) * mm, num)
        c.setFillColor(INK)
        c.setFont("Helvetica-Bold", 12.4)
        c.drawString((card_x + 20) * mm, PAGE_H - (cursor + 11) * mm, heading)
        paragraph(c, desc, card_x + 20, cursor + 15, card_w - 26, size=10.6, leading=14.2, color=MUTED)
        if index < len(steps) - 1:
            c.setStrokeColor(colors.HexColor("#91A3B0"))
            c.setLineWidth(1.4)
            c.line((card_x + 9) * mm, PAGE_H - (cursor + step_h + 0.5) * mm,
                   (card_x + 9) * mm, PAGE_H - (cursor + step_h + 3.2) * mm)
        cursor += step_h + 4.8

    top += 282 + gap
    px, py = draw_panel(c, x, top, width, 43, "Responsible Use", "05", GOLD)
    paragraph(c,
        "Search results are research leads, not proof of originality, similarity, or project completion. Verify claims using the linked sources.",
        px, py, width - 13, size=10.8, leading=14.5, color=MUTED)


def draw_right(c: canvas.Canvas, x: float, top: float, width: float) -> None:
    gap = 6
    px, py = draw_panel(c, x, top, width, 89, "Tools & Technologies", "06", GOLD)
    chips = [
        ("Python 3.12", BLUE_SOFT, BLUE), ("FastAPI", TEAL_SOFT, TEAL),
        ("Vite + JavaScript", BLUE_SOFT, BLUE), ("BM25", GOLD_SOFT, GOLD_DARK),
        ("ChromaDB", TEAL_SOFT, TEAL), ("BGE embeddings", BLUE_SOFT, BLUE),
        ("RRF", GOLD_SOFT, GOLD_DARK), ("Gemini API", TEAL_SOFT, TEAL),
        ("OpenAlex", BLUE_SOFT, BLUE), ("GitHub Search", GOLD_SOFT, GOLD_DARK),
    ]
    chip_x = px
    chip_top = py + 1
    row_h = 13
    for i, (label, fill, fg) in enumerate(chips):
        if i % 2 == 0:
            chip_x = px
            if i:
                chip_top += row_h
        chip_w = rounded_label(c, label, chip_x, chip_top, fill, fg, font_size=10.2, pad_x=5, h=9.2)
        chip_x += chip_w + 7

    top += 89 + gap
    px, py = draw_panel(c, x, top, width, 95, "System Overview", "07", GOLD)
    # Four compact blocks show the user journey without implying an originality score.
    items = [
        ("IDEA", "Describe", BLUE),
        ("SEARCH", "Retrieve", TEAL),
        ("EVIDENCE", "Review", GOLD_DARK),
        ("REFINE", "Enhance", BLUE),
    ]
    box_y = PAGE_H - (py + 31) * mm
    box_w = 54
    start_x = px
    for idx, (label, verb, accent) in enumerate(items):
        bx = start_x + idx * (box_w + 9)
        c.setFillColor(PALE)
        c.setStrokeColor(LINE)
        c.roundRect(bx * mm, box_y, box_w * mm, 25 * mm, 2.5 * mm, fill=1, stroke=1)
        c.setFillColor(accent)
        c.setFont("Helvetica-Bold", 8)
        c.drawCentredString((bx + box_w / 2) * mm, box_y + 17 * mm, label)
        c.setFillColor(INK)
        c.setFont("Helvetica-Bold", 10.5)
        c.drawCentredString((bx + box_w / 2) * mm, box_y + 9 * mm, verb)
        if idx < len(items) - 1:
            c.setStrokeColor(colors.HexColor("#91A3B0"))
            c.setLineWidth(1.3)
            ax = (bx + box_w + 1.8) * mm
            ay = box_y + 12.5 * mm
            c.line(ax, ay, ax + 5 * mm, ay)
            c.line(ax + 3.5 * mm, ay + 1.5 * mm, ax + 5 * mm, ay)
            c.line(ax + 3.5 * mm, ay - 1.5 * mm, ax + 5 * mm, ay)
    paragraph(c,
        "Hybrid mode begins with local evidence and can expand to online research; Offline and Live modes are available separately.",
        px, py + 39, width - 13, size=10.8, leading=14.5, color=MUTED)
    mode_cards = [
        ("HYBRID", "Local first; expands when needed", BLUE_SOFT, BLUE),
        ("OFFLINE", "Local records only", TEAL_SOFT, TEAL),
        ("LIVE", "OpenAlex + GitHub", GOLD_SOFT, GOLD_DARK),
    ]
    mode_w = (width - 26) / 3
    mode_top = py + 61
    for i, (label, detail, fill, fg) in enumerate(mode_cards):
        bx = px + i * (mode_w + 2)
        by = PAGE_H - (mode_top + 15) * mm
        c.setFillColor(fill)
        c.roundRect(bx * mm, by, mode_w * mm, 15 * mm, 2.5 * mm, fill=1, stroke=0)
        c.setFillColor(fg)
        c.setFont("Helvetica-Bold", 7.8)
        c.drawString((bx + 3) * mm, PAGE_H - (mode_top + 5) * mm, label)
        paragraph(c, detail, bx + 3, mode_top + 7, mode_w - 6, size=7.3, leading=8.8, color=INK)

    top += 95 + gap
    px, py = draw_panel(c, x, top, width, 163, "Results & Discussion", "08", GOLD)
    # Report the actual corpus size and source mix, not unmeasured accuracy claims.
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 34)
    c.drawString(px * mm, PAGE_H - (py + 14) * mm, "1,998")
    c.setFillColor(MUTED)
    c.setFont("Helvetica-Bold", 11)
    c.drawString((px + 36) * mm, PAGE_H - (py + 13.5) * mm, "SEARCH-READY LOCAL RECORDS")
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 9.5)
    c.drawString((px + 36) * mm, PAGE_H - (py + 20) * mm, "Canonical project collection documented in the repository")

    bars = [
        ("Institutional projects", 510, BLUE),
        ("Research papers", 755, TEAL),
        ("Open-source repositories", 733, GOLD_DARK),
    ]
    bar_x = px
    label_w = 51
    bar_start = px + label_w
    bar_w = width - 30 - label_w - 15
    cursor = py + 31
    for label, count, accent in bars:
        c.setFillColor(INK)
        c.setFont("Helvetica", 9.3)
        c.drawString(bar_x * mm, PAGE_H - (cursor + 3) * mm, label)
        track_y = PAGE_H - (cursor + 9) * mm
        c.setFillColor(colors.HexColor("#E6E3D9"))
        c.roundRect(bar_start * mm, track_y, bar_w * mm, 4.2 * mm, 2.1 * mm, fill=1, stroke=0)
        c.setFillColor(accent)
        c.roundRect(bar_start * mm, track_y, bar_w * mm * count / 1998, 4.2 * mm, 2.1 * mm, fill=1, stroke=0)
        c.setFillColor(INK)
        c.setFont("Helvetica-Bold", 9.5)
        c.drawRightString((x + width - 7) * mm, PAGE_H - (cursor + 3) * mm, f"{count:,}")
        cursor += 16

    note_top = cursor + 1
    paragraph(c,
        "Local retrieval fuses BM25 and semantic rank signals with RRF. Live discovery queries OpenAlex and GitHub; provider status and source links remain visible. The dataset count describes records, not independently verified relevance.",
        px, note_top, width - 13, size=10.2, leading=14.2, color=MUTED)

    evidence_cards = [
        ("LOCAL", "Historical project records", BLUE),
        ("LIVE", "External papers + repositories", TEAL),
        ("ENHANCE", "Evidence-cited suggestions", GOLD_DARK),
    ]
    ev_top = py + 99
    ev_w = (width - 25) / 3
    for i, (label, detail, accent) in enumerate(evidence_cards):
        bx = px + i * (ev_w + 2)
        by = PAGE_H - (ev_top + 26) * mm
        c.setFillColor(PALE)
        c.setStrokeColor(LINE)
        c.roundRect(bx * mm, by, ev_w * mm, 26 * mm, 2.2 * mm, fill=1, stroke=1)
        c.setFillColor(accent)
        c.setFont("Helvetica-Bold", 8.2)
        c.drawString((bx + 3) * mm, PAGE_H - (ev_top + 7) * mm, label)
        paragraph(c, detail, bx + 3, ev_top + 11, ev_w - 6, size=8.2, leading=10.2, color=MUTED)

    c.setFillColor(GOLD_SOFT)
    c.roundRect(px * mm, PAGE_H - (py + 135) * mm, (width - 13) * mm, 8 * mm, 2 * mm, fill=1, stroke=0)
    c.setFillColor(GOLD_DARK)
    c.setFont("Helvetica-Bold", 8.1)
    c.drawString((px + 3) * mm, PAGE_H - (py + 132.3) * mm,
                 "RELEVANCE BENCHMARKING WITH HUMAN-LABELLED QUERIES IS STILL NEEDED")

    top += 163 + gap
    px, py = draw_panel(c, x, top, width, 82, "Conclusion", "09", GOLD)
    paragraph(c,
        "Idea Enhancer connects prior-work discovery with evidence-grounded idea refinement. It helps students find useful starting points, inspect related work, and consider clearer or more distinctive project directions. Final novelty and feasibility decisions remain with the student and mentor.",
        px, py, width - 13, size=11.8, leading=16.6)
    takeaway_top = py + 38
    takeaways = [
        ("VALUE", "One workflow across local and live sources", BLUE_SOFT, BLUE),
        ("NEXT", "Evaluate ranking with human relevance labels", TEAL_SOFT, TEAL),
    ]
    take_w = (width - 27) / 2
    for i, (label, detail, fill, fg) in enumerate(takeaways):
        bx = px + i * (take_w + 4)
        by = PAGE_H - (takeaway_top + 22) * mm
        c.setFillColor(fill)
        c.roundRect(bx * mm, by, take_w * mm, 22 * mm, 2.5 * mm, fill=1, stroke=0)
        c.setFillColor(fg)
        c.setFont("Helvetica-Bold", 8.2)
        c.drawString((bx + 3) * mm, PAGE_H - (takeaway_top + 7) * mm, label)
        paragraph(c, detail, bx + 3, takeaway_top + 10, take_w - 6, size=8.5, leading=10.5, color=INK)

    top += 82 + gap
    px, py = draw_panel(c, x, top, width, 150, "References & Project Links", "10", GOLD)
    references = [
        "1. Robertson, S. & Zaragoza, H. The Probabilistic Relevance Framework: BM25 and Beyond. Foundations and Trends in Information Retrieval, 3(4), 333-389 (2009). DOI: 10.1561/1500000019.",
        "2. Cormack, G. V., Clarke, C. L. A. & Buettcher, S. Reciprocal Rank Fusion outperforms Condorcet and individual rank learning methods. SIGIR (2009), 758-759. DOI: 10.1145/1571941.1572114.",
        "3. BAAI. bge-small-en-v1.5 model card. Hugging Face: huggingface.co/BAAI/bge-small-en-v1.5.",
        "4. OpenAlex API documentation: docs.openalex.org.",
    ]
    ref_y = py
    for ref in references:
        h = paragraph(c, ref, px, ref_y, width - 21, size=9.2, leading=12.3, color=MUTED)
        ref_y += h + 1.5

    qr_top = top + 72
    qr_size = 34
    qr1_x = x + width / 2 - qr_size - 12
    qr2_x = x + width / 2 + 12
    c.setFillColor(WHITE)
    for qx in (qr1_x, qr2_x):
        c.setStrokeColor(LINE)
        c.roundRect(qx * mm, PAGE_H - (qr_top + qr_size + 2) * mm,
                    (qr_size + 4) * mm, (qr_size + 4) * mm, 2 * mm, fill=1, stroke=1)
    draw_qr(c, "https://github.com/seepatimeghashyam/Idea-Enhancer/tree/final", qr1_x + 2, qr_top + 2, qr_size)
    draw_qr(c, "https://github.com/seepatimeghashyam/Idea-Enhancer/blob/final/docs/ARCHITECTURE.md", qr2_x + 2, qr_top + 2, qr_size)
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 8.5)
    c.drawCentredString((qr1_x + qr_size / 2 + 2) * mm, PAGE_H - (qr_top + qr_size + 9) * mm, "PROJECT REPOSITORY")
    c.drawCentredString((qr2_x + qr_size / 2 + 2) * mm, PAGE_H - (qr_top + qr_size + 9) * mm, "SYSTEM ARCHITECTURE")


def build() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(PDF), pagesize=(PAGE_W, PAGE_H), pageCompression=1)
    c.setTitle("Idea Enhancer - Engineering Project Poster")
    c.setAuthor("Idea Enhancer Student Project Team")
    c.setSubject("Evidence-led engineering project discovery and idea refinement")

    c.setFillColor(PAPER)
    c.rect(0, 0, PAGE_W, PAGE_H, fill=1, stroke=0)
    # Subtle double frame mirrors the academic poster reference.
    c.setStrokeColor(NAVY)
    c.setLineWidth(2.2)
    c.roundRect(7 * mm, 7 * mm, PAGE_W - 14 * mm, PAGE_H - 14 * mm, 4 * mm, fill=0, stroke=1)
    c.setStrokeColor(GOLD)
    c.setLineWidth(0.8)
    c.roundRect(9.5 * mm, 9.5 * mm, PAGE_W - 19 * mm, PAGE_H - 19 * mm, 3 * mm, fill=0, stroke=1)

    draw_header(c)
    margin = 14
    gap = 7
    col_w = (W_MM - 2 * margin - gap) / 2
    body_top = 169
    draw_left(c, margin, body_top, col_w)
    draw_right(c, margin + col_w + gap, body_top, col_w)

    # Footer line and research integrity note.
    c.setStrokeColor(NAVY)
    c.setLineWidth(0.8)
    c.line(18 * mm, 20 * mm, (W_MM - 18) * mm, 20 * mm)
    c.setFillColor(NAVY)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(19 * mm, 13.5 * mm, "IDEA ENHANCER")
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 8.5)
    c.drawCentredString(PAGE_W / 2, 13.5 * mm,
                        "A research discovery assistant - evidence first, originality claims never")
    c.setFillColor(GOLD_DARK)
    c.setFont("Helvetica-Bold", 8.5)
    c.drawRightString((W_MM - 19) * mm, 13.5 * mm, "RVCE  |  CSE")
    c.showPage()
    c.save()
    print(PDF)


if __name__ == "__main__":
    build()
