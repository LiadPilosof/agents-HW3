"""Slide templates for the Hebrew deck.

Unlike the original build_slide, nothing here creates or saves a Presentation per slide:
the caller owns one Presentation and add_slide adds one slide to it.
"""

import re

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

NAVY = RGBColor(0x0A, 0x25, 0x40)
TEAL = RGBColor(0x00, 0x7A, 0x6C)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
GREY = RGBColor(0x5B, 0x67, 0x75)
PANEL = RGBColor(0xEE, 0xF2, 0xF6)

HEBREW_FONT = "Arial"
CODE_FONT = "Courier New"
COVER_PT, TITLE_PT, BODY_PT, TEXT_PT, CODE_PT, TABLE_PT, SOURCE_PT, FOOTER_PT = 40, 30, 24, 20, 16, 16, 14, 12

LEFT, WIDTH, TOP = 0.6, 12.13, 1.4  # content area, in inches
# The only names for the levels, from 1 to 4. outline_checks makes the agent use them too.
LEVEL_NAMES = {
    "building_blocks": "אבני בניין", "orchestration": "תזמור",
    "agent": "סוכן", "harness": "מסגרת עבודה לסוכן",
}
RESULT_LABELS = {
    "expected_result": "תוצאה צפויה", "limitation": "מגבלה", "use_case": "מתי להשתמש",
    "saved": "מה נחסך", "developer_owns": "באחריות המפתח",
}
OUTPUT_LABELS = {"measured": "פלט שנמדד", "illustrative": "פלט להמחשה"}
ORIGIN_LABELS = {"source": "קוד מהמקור", "adapted": "קוד מותאם", "new": "קוד חדש"}


def new_presentation():
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    return prs


def is_hebrew(text):
    return bool(re.search("[א-ת]", text))


# In a Hebrew line, a symbol that opens an English word jumps to its other side: @tool is shown as tool@.
# An invisible left-to-right mark before the symbol keeps it in place.
LTR_MARK = "\u200e"
LOOSE_SYMBOL = re.compile(rf"(?<![\w.{LTR_MARK}])(?=[@/][A-Za-z])")


def _write(frame, lines, size, *, code=False, rtl=True, bold=False, color=NAVY, align=None, space=0, bullets=False):
    """Write one paragraph per line. Code is always LTR monospace."""
    rtl = rtl and not code
    font = CODE_FONT if code else HEBREW_FONT
    frame.word_wrap = True
    for i, line in enumerate(lines):
        para = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        para.alignment = align or (PP_ALIGN.RIGHT if rtl else PP_ALIGN.LEFT)
        if i and space:
            para.space_before = Pt(space)
        props = para._p.get_or_add_pPr()
        props.set("rtl", "1" if rtl else "0")
        if bullets:
            props.set("marL", str(Inches(0.35)))
            props.set("indent", str(-Inches(0.35)))
            props.append(props.makeelement(qn("a:buChar"), {"char": "•"}))
        run = para.add_run()
        run.text = LOOSE_SYMBOL.sub(LTR_MARK, line) if rtl else line
        run.font.size, run.font.bold, run.font.name = Pt(size), bold, font
        run.font.color.rgb = color
        # font.name only sets the Latin face; Hebrew glyphs use the complex-script one.
        run_props = run._r.get_or_add_rPr()
        run_props.set("lang", "he-IL" if rtl else "en-US")
        run_props.find(qn("a:latin")).addnext(run_props.makeelement(qn("a:cs"), {"typeface": font}))


def _fill(shape, color):
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    if hasattr(shape, "line"):
        shape.line.fill.background()


def _textbox(slide, name, left, top, width, height, lines, size, *, fill=None, anchor=MSO_ANCHOR.TOP, **style):
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    box.name = name
    if fill is not None:
        _fill(box, fill)
    box.text_frame.vertical_anchor = anchor
    _write(box.text_frame, lines, size, **style)
    return box


def _shape(slide, name, kind, left, top, width, height, color):
    shape = slide.shapes.add_shape(kind, Inches(left), Inches(top), Inches(width), Inches(height))
    shape.name = name
    shape.shadow.inherit = False
    _fill(shape, color)
    return shape


def _table(slide, name, rows, row_height, *, rtl):
    shape = slide.shapes.add_table(
        len(rows), len(rows[0]), Inches(LEFT), Inches(TOP), Inches(WIDTH), Inches(row_height * len(rows)))
    shape.name = name
    shape.table._tbl.tblPr.set("rtl", "1" if rtl else "0")  # first column on the right
    return shape.table


def _cover(slide, content):
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = NAVY
    _shape(slide, "Rule", MSO_SHAPE.RECTANGLE, 10.5, 4.15, 2.2, 0.06, RGBColor(0x00, 0xC2, 0xA8))
    _textbox(slide, "Subtitle", LEFT, 4.4, WIDTH, 1.0, [content["subtitle"]], BODY_PT, color=WHITE)


def _explain(slide, content):
    _textbox(slide, "Body", LEFT, TOP + 0.1, WIDTH, 5.3, content["bullets"], BODY_PT, space=14, bullets=True)


def _code(slide, content):
    _textbox(slide, "Code", LEFT, TOP, WIDTH, 3.95, content["code"].splitlines(), CODE_PT, code=True, fill=PANEL)
    rows = [
        ("Input", 5.42, 0.42, "קלט", content["input"]),
        ("Output", 5.91, 0.72, OUTPUT_LABELS[content["output_kind"]], content["expected_output"]),
    ]
    for name, top, height, label, text in rows:
        _textbox(slide, name, LEFT, top, 10.93, height, text.splitlines(), CODE_PT, code=not is_hebrew(text), fill=PANEL)
        _textbox(slide, f"{name}Label", 11.53, top, 1.35, height, [label], FOOTER_PT + 2, bold=True, color=TEAL)


def _result(slide, content):
    for i, (field, label) in enumerate(RESULT_LABELS.items()):
        top = TOP + 0.05 + i * 1.06
        _textbox(slide, field, LEFT, top, 9.7, 0.96, [content[field]], TEXT_PT, fill=PANEL, anchor=MSO_ANCHOR.MIDDLE)
        _textbox(slide, f"{field}Label", 10.38, top, 2.35, 0.96, [label], TEXT_PT, bold=True, color=WHITE,
                 fill=TEAL if field != "limitation" else NAVY, anchor=MSO_ANCHOR.MIDDLE)


def _comparison(slide, content):
    rows = [content["columns"], *content["rows"]]
    table = _table(slide, "Table", rows, 0.75, rtl=True)
    for r, row in enumerate(rows):
        for c, text in enumerate(row):
            cell = table.cell(r, c)
            _write(cell.text_frame, [text], TABLE_PT, bold=r == 0 or c == 0, color=WHITE if r == 0 else NAVY)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = NAVY if r == 0 else PANEL if r % 2 else WHITE


def _diagram(slide, content):
    """Numbered boxes that flow right to left, in one row of three, or in two rows."""
    boxes, gap = content["boxes"], 0.4
    per_row = {3: 3, 4: 2}.get(len(boxes), 3)
    rows = -(-len(boxes) // per_row)
    width = (WIDTH - gap * (per_row - 1)) / per_row
    height = 2.4 if rows == 2 else 3.0
    for i, box in enumerate(boxes):
        row, column = divmod(i, per_row)
        left = LEFT + WIDTH - width - column * (width + gap)
        top = (TOP + 0.1 if rows == 2 else 2.4) + row * (height + 0.3)
        _shape(slide, "Bar", MSO_SHAPE.RECTANGLE, left, top, width, 0.08, TEAL)
        _textbox(slide, "Label", left, top + 0.08, width, 0.9, [f"{i + 1}. {box['label']}"], TEXT_PT, bold=True, fill=PANEL)
        _textbox(slide, "Detail", left, top + 0.98, width, height - 0.98, [box["detail"]], CODE_PT, fill=PANEL)
        if column:
            _shape(slide, "Arrow", MSO_SHAPE.LEFT_ARROW, left + width + 0.07, top + height / 2 - 0.13, 0.26, 0.26, TEAL)


def _layers(slide, content):
    """The levels as a stack, first box at the top. They are layers and not steps, so there are no arrows."""
    boxes, gap, label_width = content["boxes"], 0.1, 4.6
    height = (4.8 - gap * (len(boxes) - 1)) / len(boxes)
    for i, box in enumerate(boxes):
        top = TOP + 0.05 + i * (height + gap)
        _textbox(slide, "Label", LEFT + WIDTH - label_width, top, label_width, height, [f"{i + 1}. {box['label']}"],
                 TEXT_PT, bold=True, color=WHITE, fill=TEAL, anchor=MSO_ANCHOR.MIDDLE)
        _textbox(slide, "Detail", LEFT, top, WIDTH - label_width, height, [box["detail"]], TEXT_PT,
                 fill=PANEL, anchor=MSO_ANCHOR.MIDDLE)
    _textbox(slide, "Caption", LEFT, 6.35, WIDTH, 0.45, ["מלמעלה למטה: כל רמה מתבססת על הקודמת ומוסיפה לה יכולות"],
             CODE_PT, color=GREY)


def _sources(slide, content, sources):
    by_id = {s["id"]: s for s in sources}
    table = _table(slide, "Sources", content["ids"] and [[i, by_id[i]["title"]] for i in content["ids"]], 0.36, rtl=False)
    table.horz_banding = table.first_row = False
    table.columns[0].width, table.columns[1].width = Inches(2.6), Inches(WIDTH - 2.6)
    for r, source_id in enumerate(content["ids"]):
        for c, text in enumerate((source_id, by_id[source_id]["title"])):
            cell = table.cell(r, c)
            _write(cell.text_frame, [text], SOURCE_PT, rtl=False, bold=c == 0)
            cell.margin_top = cell.margin_bottom = Inches(0.03)
            cell.fill.solid()
            cell.fill.fore_color.rgb = PANEL if r % 2 else WHITE
        table.cell(r, 1).text_frame.paragraphs[0].runs[0].hyperlink.address = by_id[source_id]["url"]


def add_slide(prs, spec, sources):
    """Add one slide, described by an outline entry, to an open Presentation."""
    # "Title Only" layout: a real title placeholder shows up in outline view and slide.shapes.title.
    slide = prs.slides.add_slide(prs.slide_layouts[5])
    cover = spec["kind"] == "title"
    holder = slide.shapes.title
    top, height = (2.2, 1.8) if cover else (0.5, 0.7)
    holder.left, holder.top, holder.width, holder.height = Inches(LEFT), Inches(top), Inches(WIDTH), Inches(height)
    holder.text_frame.vertical_anchor = MSO_ANCHOR.BOTTOM if cover else MSO_ANCHOR.MIDDLE
    _write(holder.text_frame, [spec["title"]], COVER_PT if cover else TITLE_PT, bold=True, color=WHITE if cover else NAVY)
    slide.notes_slide.notes_text_frame.text = spec["notes"]

    if cover:
        _cover(slide, spec["content"])
        return slide
    if spec["level"] in LEVEL_NAMES:
        tag = f"רמה {list(LEVEL_NAMES).index(spec['level']) + 1} | {LEVEL_NAMES[spec['level']]}"
        _textbox(slide, "Level", LEFT, 0.18, WIDTH, 0.38, [tag], SOURCE_PT, bold=True, color=TEAL)
    _shape(slide, "Rule", MSO_SHAPE.RECTANGLE, LEFT, 1.22, WIDTH, 0.04, TEAL)
    if spec["kind"] == "sources":
        _sources(slide, spec["content"], sources)
    else:
        templates = {"explain": _explain, "code": _code, "result": _result, "table": _comparison, "diagram": _diagram}
        template = _layers if spec.get("role") == "architecture" else templates[spec["kind"]]
        template(slide, spec["content"])
        footer = "מקורות: " + ", ".join(spec["source_ids"])
        if spec["kind"] == "code":
            footer = f"{ORIGIN_LABELS[spec['content']['origin']]} | {footer}"
        _textbox(slide, "Footer", 1.6, 6.98, WIDTH - 1.0, 0.32, [footer], FOOTER_PT, color=GREY)
    _textbox(slide, "Number", LEFT, 6.98, 0.9, 0.32, [str(len(prs.slides))], FOOTER_PT, rtl=False, color=GREY)
    return slide
