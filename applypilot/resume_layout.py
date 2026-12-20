"""One-page resume layout shared by the PDF and editable Word outputs."""
import os
import re
from pathlib import Path
from xml.sax.saxutils import escape

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Pt
from pypdf import PdfReader
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph

FONT_SIZE = 12
LEADING = 14
MARGIN = 40
WIDTH = letter[0] - MARGIN * 2
# Leave additional room for Word's layout differences.
HEIGHT = letter[1] - MARGIN * 2 - 6


def fonts():
    """Require actual Times New Roman by default; no silent substitution."""
    env = os.environ
    pairs = []
    if env.get("APPLYPILOT_TNR_REGULAR") or env.get("APPLYPILOT_TNR_BOLD"):
        pairs.append((env.get("APPLYPILOT_TNR_REGULAR", ""), env.get("APPLYPILOT_TNR_BOLD", "")))
    for root in (Path("/System/Library/Fonts/Supplemental"),
                 Path("/Library/Fonts"), Path("/Library/Fonts/Microsoft"),
                 Path.home()/ "Library/Fonts",
                 Path("/usr/share/fonts/truetype/msttcorefonts"),
                 Path("/usr/local/share/fonts"),
                 Path(env.get("WINDIR", "C:/Windows"))/"Fonts"):
        for regular, bold in (("Times New Roman.ttf", "Times New Roman Bold.ttf"),
                              ("times.ttf", "timesbd.ttf"),
                              ("Times_New_Roman.ttf", "Times_New_Roman_Bold.ttf")):
            pairs.append((root/regular, root/bold))
    for regular, bold in pairs:
        if not (regular and bold and Path(regular).is_file() and Path(bold).is_file()):
            continue
        try:
            fs = [TTFont("ApplyPilotRegular", str(regular)), TTFont("ApplyPilotBold", str(bold))]
            if not all("timesnewroman" in re.sub(r"[^a-z]", "", str(f.face.familyName).lower()) for f in fs):
                continue
            for f in fs: pdfmetrics.registerFont(f)
            return "Times New Roman"
        except Exception:
            continue
    if env.get("APPLYPILOT_ALLOW_SERIF_FALLBACK") == "1":
        for root in (Path("/usr/share/fonts/truetype/liberation"), Path("/usr/share/fonts/truetype/liberation2")):
            if (root/"LiberationSerif-Regular.ttf").is_file():
                pdfmetrics.registerFont(TTFont("ApplyPilotRegular", str(root/"LiberationSerif-Regular.ttf")))
                pdfmetrics.registerFont(TTFont("ApplyPilotBold", str(root/"LiberationSerif-Bold.ttf")))
                return "Liberation Serif (preview fallback)"
    raise ValueError("Times New Roman regular and bold fonts were not found. Install them or set APPLYPILOT_TNR_REGULAR and APPLYPILOT_TNR_BOLD to the actual font files.")


def contact_lines(contact):
    identity = " | ".join(contact[k] for k in ("email", "phone", "city") if contact.get(k))
    links = " | ".join(re.sub(r"^https?://(?:www\.)?", "", contact[k]).rstrip("/")
                       for k in ("linkedin", "github", "website") if contact.get(k))
    return [line for line in (identity, links) if line]


def rows(profile, skills, facts):
    result = [("name", profile.name)]
    result.extend(("contact", line) for line in contact_lines(profile.contact))
    for title, lines in [("Education", profile.education), ("Technical Skills", [", ".join(skills)] if skills else [])]:
        if lines:
            result.append(("heading", title))
            result.extend(("body", line) for line in lines)
    for fact in facts:
        result.append(("heading", fact.title))
        result.extend(("bullet", bullet) for bullet in fact.bullets)
    return result


def style(kind):
    return ParagraphStyle(kind, fontName="ApplyPilotBold" if kind in ("name", "heading") else "ApplyPilotRegular",
                          fontSize=FONT_SIZE, leading=LEADING, alignment=1 if kind in ("name", "contact") else 0,
                          leftIndent=10 if kind == "bullet" else 0,
                          firstLineIndent=-10 if kind == "bullet" else 0,
                          spaceBefore=4 if kind == "heading" else 0,
                          spaceAfter=2 if kind == "bullet" else 0)


def blocks(rows_):
    for kind, value in rows_:
        s = style(kind)
        p = Paragraph(escape(("• " if kind == "bullet" else "") + value), s)
        _, h = p.wrap(WIDTH, HEIGHT)
        yield p, h, s


def height(rows_):
    return sum(h + s.spaceBefore + s.spaceAfter for _, h, s in blocks(rows_))


def select(profile, job, facts):
    """Preserve whole verified bullets, select by ranked fact order and available space."""
    query = job["title"] + " " + job["description"]
    def skill_score(skill):
        pattern = r"(?<!\w)" + re.escape(skill) + r"(?!\w)"
        direct = bool(re.search(pattern, query, re.I))
        evidence = sum(bool(re.search(pattern, " ".join([f.title, *f.tags, *f.bullets]), re.I)) for f in facts)
        return (-int(direct), -evidence)
    skills = sorted(profile.skills, key=skill_score)
    chosen = [f.model_copy(update={"bullets": [f.bullets[0]]}) for f in facts]
    while height(rows(profile, skills, chosen)) > HEIGHT:
        if len(skills) > 6:
            skills.pop()
        elif len(chosen) > 1:
            chosen.pop()
        else:
            raise ValueError("Core resume content exceeds one page at 12 pt. Shorten the verified profile text and retry.")
    for i, fact in enumerate(facts[:len(chosen)]):
        for bullet in fact.bullets[1:]:
            proposal = chosen.copy()
            proposal[i] = chosen[i].model_copy(update={"bullets": [*chosen[i].bullets, bullet]})
            if height(rows(profile, skills, proposal)) <= HEIGHT:
                chosen = proposal
    return skills, chosen


def render(folder, profile, job, facts):
    font_name = fonts()
    skills, chosen = select(profile, job, facts)
    content = rows(profile, skills, chosen)
    pdf = canvas.Canvas(str(folder/"resume.pdf"), pagesize=letter, initialFontName="ApplyPilotRegular", initialFontSize=FONT_SIZE)
    pdf.setTitle(profile.name + " — Resume")
    y = letter[1] - MARGIN
    for p, h, s in blocks(content):
        y -= s.spaceBefore + h
        p.drawOn(pdf, MARGIN, y)
        y -= s.spaceAfter
    if y < MARGIN:
        raise ValueError("Resume failed one-page layout check.")
    pdf.showPage()
    pdf.save()
    if len(PdfReader(folder/"resume.pdf").pages) != 1:
        raise ValueError("Resume failed one-page PDF check.")

    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Pt(letter[0]), Pt(letter[1])
    sec.top_margin = sec.bottom_margin = sec.left_margin = sec.right_margin = Pt(MARGIN)
    normal = doc.styles["Normal"]
    normal.font.name, normal.font.size = "Times New Roman", Pt(FONT_SIZE)
    for kind, value in content:
        s = style(kind)
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER if kind in ("name", "contact") else WD_ALIGN_PARAGRAPH.LEFT
        fmt = p.paragraph_format
        fmt.line_spacing = Pt(LEADING)
        fmt.space_before, fmt.space_after = Pt(s.spaceBefore), Pt(s.spaceAfter)
        fmt.keep_with_next = kind == "heading"
        fmt.keep_together = True
        fmt.widow_control = False
        if kind == "bullet":
            fmt.left_indent, fmt.first_line_indent = Pt(10), Pt(-10)
        r = p.add_run(("• " if kind == "bullet" else "") + value)
        r.font.name, r.font.size = "Times New Roman", Pt(FONT_SIZE)
        r.font.bold = kind in ("name", "heading")
        for attr in ("ascii", "hAnsi", "eastAsia", "cs"):
            r._element.get_or_add_rPr().rFonts.set(qn("w:" + attr), "Times New Roman")
    doc.save(folder/"resume.docx")
    return skills, chosen, font_name
