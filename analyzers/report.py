
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

from analyzers.summary import MODULES, norm_sev, count_by_module, count_by_severity

TITLES = {
    "syntax": "Syntax Errors",
    "logic": "Logical Errors",
    "security": "Security Analysis",
    "performance": "Performance Analysis",
}


def _p(text, style):
    return Paragraph(escape(str(text)), style)


def build_pdf(filename, language, analyzed_at, results):
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=18 * mm, bottomMargin=18 * mm,
                            title="AI Bug Detection Report")
    styles = getSampleStyleSheet()
    body, h1, h2 = styles["BodyText"], styles["Title"], styles["Heading2"]
    story = []

    story.append(Paragraph("AI Bug Detection Report", h1))
    story.append(_p("File: %s" % filename, body))
    story.append(_p("Language: %s" % language, body))
    if analyzed_at:
        story.append(_p("Analyzed at: %s UTC" % analyzed_at.strftime("%d %b %Y, %H:%M"), body))
    story.append(Spacer(1, 8))

    counts = count_by_module(results)
    sev = count_by_severity(results)
    story.append(Paragraph("Summary", h2))
    rows = [["Module", "Issues"]] + [[TITLES[m], str(counts[m])] for m in MODULES]
    rows.append(["High / Medium / Low", "%d / %d / %d" % (sev["High"], sev["Medium"], sev["Low"])])
    t = Table(rows, colWidths=[90 * mm, 40 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2c3e50")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(t)

    for m in MODULES:
        story.append(Paragraph(TITLES[m], h2))
        data = results.get(m) or {}
        if not data.get("supported"):
            story.append(_p("Not available for this language (or not analyzed yet).", body))
        elif data.get("skipped"):
            story.append(_p("Skipped because of syntax errors.", body))
        elif not data.get("issues"):
            story.append(_p("No issues found.", body))
        else:
            rows = [["Line", "Severity", "Description"]]
            for i in data["issues"]:
                rows.append([str(i.get("line") or "-"),
                             norm_sev(i.get("severity", "high")),
                             _p(i.get("message", ""), body)])
            tb = Table(rows, colWidths=[16 * mm, 24 * mm, 130 * mm], repeatRows=1)
            tb.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#ecf0f1")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]))
            story.append(tb)

    fixes = results.get("fixes") or {}
    story.append(Paragraph("Suggested Fixes", h2))
    if fixes.get("rule_based"):
        for f in fixes["rule_based"]:
            story.append(_p("Line %s (%s): %s" % (f.get("line"), f.get("module"), f.get("problem")), body))
            story.append(_p("Fix: %s" % f.get("fix"), body))
            story.append(Spacer(1, 4))
    else:
        story.append(_p("No fixes needed.", body))

    if fixes.get("ai_review"):
        story.append(Paragraph("AI Review", h2))
        for line in fixes["ai_review"].split("\n"):
            safe = escape(line).replace("  ", "&nbsp;&nbsp;")
            story.append(Paragraph(safe if safe.strip() else "&nbsp;", body))

    doc.build(story)
    buf.seek(0)
    return buf
