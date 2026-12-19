import datetime
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

GREEN = colors.HexColor("#14532d")
SOFT = colors.HexColor("#ecf5ee")
LINE = colors.HexColor("#c9d3cc")


def fmt(n):
    return "—" if n is None else f"{n:g}"



def _school_logo_flow():
    """The school's own logo at the top of each report card, if the school has uploaded one."""
    from schoolsetup.models import SchoolProfile
    prof = SchoolProfile.objects.filter().first()
    if prof is None or not prof.logo:
        return []
    try:
        return [Image(prof.logo.path, width=24 * mm, height=24 * mm, kind="proportional"), Spacer(1, 3 * mm)]
    except Exception:
        return []


def build_pdf(cards, school):
    """cards: list of report-card dicts (see reports.views.build_card). school: name, address, phone, scale."""
    ss = getSampleStyleSheet()
    title = ParagraphStyle("t", parent=ss["Title"], fontSize=20, textColor=GREEN, spaceAfter=2)
    sub = ParagraphStyle("s", parent=ss["Normal"], alignment=1, textColor=colors.HexColor("#555555"), fontSize=9)
    h = ParagraphStyle("h", parent=ss["Heading2"], alignment=1, fontSize=13, spaceBefore=8, spaceAfter=8)
    cellp = ParagraphStyle("c", parent=ss["Normal"], fontSize=9, leading=11)
    small = ParagraphStyle("sm", parent=ss["Normal"], fontSize=8, textColor=colors.HexColor("#555555"), leading=10)

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=15 * mm, bottomMargin=15 * mm,
                            title="Report card", author=school["name"])
    story = []
    key = ", ".join(f"{g} = {fmt(float(m))}+" for g, m, _ in school["scale"])
    for i, c in enumerate(cards):
        story += _school_logo_flow() + [Paragraph(escape(school["name"]), title)]
        contact = " · ".join(x for x in (school.get("address"), school.get("phone")) if x)
        if contact:
            story.append(Paragraph(escape(contact), sub))
        story += [Paragraph(f"TERM REPORT CARD — {escape(c['term_name'])} {escape(c['year_name'])}", h)]

        info = [
            ["Name", c["student_name"], "Admission no.", c["admission_no"]],
            ["Class", c["class_name"], "Position", f"{c['position']} of {c['class_size']}" if c["class_size"] > 1 else "—"],
            ["Average", f"{c['average']:g}", "Grade", c["overall_grade"] or "—"],
        ]
        t = Table([[Paragraph(f"<b>{escape(a)}</b>", cellp), Paragraph(escape(str(b)), cellp),
                    Paragraph(f"<b>{escape(x)}</b>", cellp), Paragraph(escape(str(y)), cellp)] for a, b, x, y in info],
                  colWidths=[24 * mm, 62 * mm, 30 * mm, 58 * mm])
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), SOFT), ("GRID", (0, 0), (-1, -1), 0.4, LINE),
                               ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
        story += [t, Spacer(1, 8 * mm)]

        data = [[Paragraph(f"<b>{x}</b>", cellp) for x in ("Subject", "Score", "Grade", "Remark", "Teacher's comment")]]
        for r in c["rows"]:
            data.append([Paragraph(escape(r["subject"]), cellp), Paragraph(fmt(r["score"]), cellp), Paragraph(f"<b>{escape(r['grade'] or '—')}</b>", cellp),
                         Paragraph(escape(r["remark"] or ""), cellp), Paragraph(escape(r["comment"] or ""), cellp)])
        rt = Table(data, colWidths=[44 * mm, 16 * mm, 16 * mm, 32 * mm, 66 * mm], repeatRows=1)
        rt.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), SOFT), ("GRID", (0, 0), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
        story += [rt, Spacer(1, 3 * mm), Paragraph("Grading: " + escape(key), small), Spacer(1, 10 * mm)]

        line = "_" * 62
        story += [Paragraph(f"<b>Class teacher's remark:</b> {line}", cellp), Spacer(1, 6 * mm),
                  Paragraph(f"<b>Headmaster's remark:</b> {line}", cellp), Spacer(1, 12 * mm)]
        sig = Table([[Paragraph(f"Class teacher: <b>{escape(c['class_teacher'] or '')}</b>", cellp), Paragraph(f"Headmaster: <b>{escape(c['headmaster'] or '')}</b>", cellp)],
                     [Paragraph("Signature: ____________________", cellp), Paragraph("Signature: ____________________", cellp)]],
                    colWidths=[87 * mm, 87 * mm])
        sig.setStyle(TableStyle([("TOPPADDING", (0, 0), (-1, -1), 6)]))
        story += [sig, Spacer(1, 8 * mm), Paragraph(f"Printed on {datetime.date.today():%d %B %Y}", small)]
        if i < len(cards) - 1:
            story.append(PageBreak())
    doc.build(story)
    return buf.getvalue()
