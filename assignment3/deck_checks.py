"""Checks on a saved PPTX. They reopen the file and never trust what the builder meant to write."""

from pptx import Presentation
from pptx.oxml.ns import qn

import deck_kit

# Smallest allowed size per shape, in points. Shapes that are not listed must reach MIN_PT.
MIN_PT = 16
SMALL_SHAPES = {"Sources": 14, "Level": 14, "InputLabel": 14, "OutputLabel": 14, "Footer": 12, "Number": 12}
EMU_PER_PT = 12700


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, (list, dict)):
        for item in value.values() if isinstance(value, dict) else value:
            yield from _strings(item)


def _frames(slide):
    """Yield (shape, text frame, usable width in points) for every shape and table cell with text."""
    for shape in slide.shapes:
        if shape.has_text_frame and shape.text_frame.text:
            yield shape, shape.text_frame, (shape.width / EMU_PER_PT) - 14.4
        elif getattr(shape, "has_table", False) and shape.has_table:
            for row in shape.table.rows:
                for cell, column in zip(row.cells, shape.table.columns):
                    yield shape, cell.text_frame, (column.width / EMU_PER_PT) - 14.4


def _is_code(shape, frame):
    return shape.name == "Code" or shape.name in ("Input", "Output") and not deck_kit.is_hebrew(frame.text)


def _content(slide, spec):
    text = "\n".join(frame.text for _, frame, _ in _frames(slide)).replace(deck_kit.LTR_MARK, "")
    content = spec["content"]
    if spec["kind"] == "code":
        expected = [content["code"].rstrip("\n"), content["input"], content["expected_output"].rstrip("\n")]
    else:
        expected = list(_strings(content))
    return [f"not on the slide: {t[:50]}" for t in expected if "\n".join(t.splitlines()) not in text]


def _bounds(slide, prs):
    return [f"{s.name} is outside the slide" for s in slide.shapes
            if s.left < 0 or s.top < 0 or s.left + s.width > prs.slide_width or s.top + s.height > prs.slide_height]


def _direction(slide):
    problems = []
    for shape, frame, _ in _frames(slide):
        ltr = _is_code(shape, frame) or shape.name in ("Sources", "Number")
        for para in frame.paragraphs:
            props = para._p.pPr
            if props is None or (props.get("rtl"), props.get("algn")) != (("0", "l") if ltr else ("1", "r")):
                problems.append(f"{shape.name} should be {'LTR, left' if ltr else 'RTL, right'} aligned")
                break
            if not ltr and deck_kit.LOOSE_SYMBOL.search(para.text):
                problems.append(f"{shape.name} has an @ or / that will be shown on the wrong side of its word")
                break
    return problems


def _fonts(slide):
    problems = []
    for shape, frame, _ in _frames(slide):
        font = deck_kit.CODE_FONT if _is_code(shape, frame) else deck_kit.HEBREW_FONT
        smallest = SMALL_SHAPES.get(shape.name, MIN_PT)
        for run in (r for p in frame.paragraphs for r in p.runs):
            script = run._r.get_or_add_rPr().find(qn("a:cs"))
            if run.font.name != font or script is None or script.get("typeface") != font:
                problems.append(f"{shape.name} should use {font}")
            if run.font.size is None or run.font.size.pt < smallest:
                problems.append(f"{shape.name} text is smaller than {smallest} pt")
    return sorted(set(problems))


def _text_height(frame, width):
    """Estimated (height in points, widest unbreakable piece fits) using average character widths."""
    height, fits = 0, True
    for para in frame.paragraphs:
        if not para.runs:
            continue
        font = para.runs[0].font
        size = font.size.pt if font.size else 18  # 18 is PowerPoint's default; layout_fonts reports it
        code = font.name == deck_kit.CODE_FONT
        char = size * (0.6 if code else 0.55 if font.bold else 0.5)
        room = (width - int(para._p.get_or_add_pPr().get("marL", 0)) / EMU_PER_PT) / char
        lines, used = 1, 0
        for word in [para.text] if code else para.text.split():
            fits = fits and len(word) <= room
            if used and used + 1 + len(word) > room:
                lines, used = lines + 1, len(word)
            else:
                used += len(word) + bool(used)
        height += lines * size * 1.15 + (para.space_before.pt if para.space_before else 0)
    return height, fits


def _text_fit(slide, prs):
    problems = []
    for shape in slide.shapes:
        if shape.has_text_frame and shape.text_frame.text:
            height, fits = _text_height(shape.text_frame, shape.width / EMU_PER_PT - 14.4)
            if not fits or height + 7.2 > shape.height / EMU_PER_PT:
                problems.append(f"{shape.name} text does not fit its box, shorten it")
        elif getattr(shape, "has_table", False) and shape.has_table:
            # PowerPoint stretches rows to fit their text, so add up the stretched heights.
            total, wide = 0, False
            for row in shape.table.rows:
                sizes = [_text_height(c.text_frame, w.width / EMU_PER_PT - 14.4) for c, w in zip(row.cells, shape.table.columns)]
                margin = (row.cells[0].margin_top + row.cells[0].margin_bottom) / EMU_PER_PT
                total += max(row.height / EMU_PER_PT, max(h for h, _ in sizes) + margin)
                wide = wide or not all(fits for _, fits in sizes)
            if wide or shape.top / EMU_PER_PT + total > (prs.slide_height / EMU_PER_PT) - 36:
                problems.append(f"{shape.name} text does not fit, shorten the cells")
    return problems


def check_deck(path, outline, sources):
    """Reopen a saved deck and compare it with its outline. Same report format as check_outline."""
    try:
        prs = Presentation(path)
    except Exception as error:  # a damaged file can fail in many ways; all of them mean "does not open"
        return 0, [{"check": "file_opens", "ok": False, "slide_id": None, "detail": f"{type(error).__name__}: {error}"}]
    slides, specs = list(prs.slides), outline["slides"]
    count_ok = len(slides) == len(specs)
    report = [
        {"check": "file_opens", "ok": True, "slide_id": None, "detail": ""},
        {"check": "file_slide_count", "ok": count_ok, "slide_id": None,
         "detail": "" if count_ok else f"file has {len(slides)} slides, outline has {len(specs)}"},
    ]
    if not count_ok:
        return len(slides), report
    urls = {s["id"]: s["url"] for s in sources}
    checks = {
        "file_titles": lambda s, spec: [] if s.shapes.title.text_frame.text.replace(deck_kit.LTR_MARK, "") == spec["title"] else ["title differs from the outline"],
        "file_notes": lambda s, spec: [] if s.has_notes_slide and s.notes_slide.notes_text_frame.text == spec["notes"]
                      else ["notes differ from the outline"],
        "file_content": _content,
        "file_links": lambda s, spec: [f"no link to {i}" for i in spec["content"].get("ids", [])
                                       if urls[i] not in {r.target_ref for r in s.part.rels.values() if r.is_external}],
        "layout_bounds": lambda s, spec: _bounds(s, prs),
        "layout_direction": lambda s, spec: _direction(s),
        "layout_fonts": lambda s, spec: _fonts(s),
        "layout_text_fit": lambda s, spec: _text_fit(s, prs),
    }
    for name, check in checks.items():
        problems = [(spec["id"], d) for slide, spec in zip(slides, specs) for d in check(slide, spec)]
        report += [{"check": name, "ok": False, "slide_id": i, "detail": d} for i, d in problems] or [
            {"check": name, "ok": True, "slide_id": None, "detail": ""}]
    return len(slides), report
