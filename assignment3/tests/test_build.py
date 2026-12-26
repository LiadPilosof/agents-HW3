import json
import shutil

import pytest
from pptx import Presentation
from pptx.util import Inches, Pt

import deck_checks
import deck_kit
import deck_tools
import outline_checks as oc
from sample_outline import sample_outline

REAL_WORKSPACE = deck_tools.WORKSPACE
SOURCES = json.loads((REAL_WORKSPACE / "sources.json").read_text(encoding="utf-8"))


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    for name in ("brief.json", "sources.json", "data/catalog.json"):
        (tmp_path / name).parent.mkdir(exist_ok=True)
        shutil.copy(REAL_WORKSPACE / name, tmp_path / name)
    monkeypatch.setattr(deck_tools, "WORKSPACE", tmp_path)
    write(tmp_path, sample_outline())
    return tmp_path


def write(folder, outline):
    (folder / "outline.json").write_text(json.dumps(outline), encoding="utf-8")


def build(tool, name="deck_v1.pptx", spec="/outline.json"):
    return tool.invoke({"spec_path": spec, "output_name": name})


def failed(checks):
    return {(c["check"], c["slide_id"]) for c in checks if not c["ok"]}


def test_one_call_builds_the_whole_deck_with_its_spec_and_report(workspace):
    result = build(deck_tools.make_build_deck("run1"))
    assert (result["status"], result["slide_count"], result["rounds_left"]) == ("passed", 22, 2)
    folder = workspace / "output/run1/deck_v1"
    assert sorted(p.name for p in folder.iterdir()) == ["deck_v1.pptx", "outline.json", "report.json"]
    assert json.loads((folder / "outline.json").read_text(encoding="utf-8")) == sample_outline()
    assert result["path"] == "/output/run1/deck_v1/deck_v1.pptx"
    assert len(Presentation(folder / "deck_v1.pptx").slides) == 22


def test_a_version_is_never_overwritten_and_builds_are_limited(workspace):
    tool = deck_tools.make_build_deck("run1")
    build(tool)
    before = (workspace / "output/run1/deck_v1/deck_v1.pptx").read_bytes()
    assert build(tool)["status"] == "error"
    assert (workspace / "output/run1/deck_v1/deck_v1.pptx").read_bytes() == before
    assert build(tool, "deck_v2.pptx")["rounds_left"] == 0
    blocked = build(tool, "deck_v3.pptx")
    assert blocked["status"] == "error" and failed(blocked["checks"]) == {("build_limit", None)}
    assert not (workspace / "output/run1/deck_v3").exists()


@pytest.mark.parametrize("name", ["../x.pptx", "/tmp/x.pptx", "a/b.pptx", "..", "x.txt", ""])
def test_output_outside_the_folder_is_refused(workspace, name):
    result = build(deck_tools.make_build_deck("run1"), name)
    assert result["status"] == "error" and result["path"] is None
    assert not (workspace / "output").exists()


def test_invalid_spec_is_reported_and_no_deck_is_built(workspace):
    outline = sample_outline()
    outline["slides"] = [s for s in outline["slides"] if s["level"] != "agent"]
    write(workspace, outline)
    result = build(deck_tools.make_build_deck("run1"))
    assert (result["status"], result["path"]) == ("failed", None)
    assert ("coverage", None) in failed(result["checks"])
    assert not list(workspace.rglob("*.pptx"))
    assert build(deck_tools.make_build_deck("run2"), spec="/nope.json")["status"] == "error"


def fullest_outline():
    """Every field at its limit, with words of ordinary length."""
    outline = sample_outline()
    words = lambda n: " ".join(["פונקציה"] * n)
    for slide in outline["slides"]:
        content = slide["content"]
        slide["title"] = ("כותרת ארוכה " * 5)[: oc.TITLE_CHARS].strip()
        if slide["kind"] == "explain":
            content["bullets"] = [words(oc.LINE_WORDS)] * oc.BULLETS[1]
        elif slide["kind"] == "result":
            slide["content"] = {k: words(oc.LINE_WORDS) for k in content}
        elif slide["kind"] == "table":
            content["columns"] = [words(oc.CELL_WORDS)] * oc.TABLE_COLUMNS
            content["rows"] = [[words(oc.CELL_WORDS)] * oc.TABLE_COLUMNS] * oc.TABLE_ROWS
        elif slide["kind"] == "diagram":
            count = 4 if slide["id"] == "architecture" else oc.BOXES[1]
            content["boxes"] = [{"label": words(oc.LABEL_WORDS), "detail": words(oc.DETAIL_WORDS)}] * count
        elif slide["kind"] == "sources":
            content["ids"] = [s["id"] for s in SOURCES][:13]
        elif slide["kind"] == "code" and content["output_kind"] == "illustrative":
            content["code"] = "\n".join(["x" * oc.CODE_CHARS] * oc.CODE_LINES)
            content["input"] = "y" * oc.CODE_CHARS
            content["expected_output"] = "\n".join(["z" * oc.CODE_CHARS] * oc.OUTPUT_LINES)
    return outline


def save(path, outline):
    prs = deck_kit.new_presentation()
    for slide in outline["slides"]:
        deck_kit.add_slide(prs, slide, SOURCES)
    prs.save(path)
    return path


def test_slides_filled_to_every_limit_still_fit(tmp_path):
    _, report = deck_checks.check_deck(save(tmp_path / "x.pptx", fullest_outline()), fullest_outline(), SOURCES)
    assert [c for c in report if not c["ok"]] == []


def test_symbols_before_english_words_keep_their_side(tmp_path):
    outline = sample_outline()
    line = "העיטור @tool קורא את /data/catalog.json לפי ו/או LTR/RTL"
    outline["slides"][1].update(title="העיטור @tool", content={"bullets": [line] * 3})
    path = save(tmp_path / "x.pptx", outline)
    assert failed(deck_checks.check_deck(path, outline, SOURCES)[1]) == set()
    written = shape(Presentation(path), 1, "Body").text_frame.paragraphs[0].text
    assert written == line.replace("@", "\u200e@").replace(" /data", " \u200e/data")


def test_levels_are_stacked_without_arrows_and_the_process_keeps_them(tmp_path):
    outline = sample_outline()
    slides = dict(zip([s["id"] for s in outline["slides"]], Presentation(save(tmp_path / "x.pptx", outline)).slides))
    names = lambda slide_id: [s.name for s in slides[slide_id].shapes]
    assert "Arrow" not in names("architecture") and "Arrow" in names("process")
    tops = [s.top for s in slides["architecture"].shapes if s.name == "Label"]
    assert len(tops) == 4 and tops == sorted(tops)  # level 1 at the top


# Each case damages a finished file; the check has to notice from the file alone.
def shape(prs, slide, name):
    return next(s for s in prs.slides[slide].shapes if s.name == name)


DAMAGE = {
    "title changed": (lambda p: setattr(p.slides[1].shapes.title.text_frame, "text", "אחר"), ("file_titles", "goals")),
    "notes lost": (lambda p: setattr(p.slides[1].notes_slide.notes_text_frame, "text", ""), ("file_notes", "goals")),
    "content lost": (lambda p: shape(p, 1, "Body")._element.getparent().remove(shape(p, 1, "Body")._element),
                     ("file_content", "goals")),
    "outside slide": (lambda p: setattr(shape(p, 1, "Body"), "left", Inches(5)), ("layout_bounds", "goals")),
    "hebrew ltr": (lambda p: shape(p, 1, "Body").text_frame.paragraphs[0]._p.pPr.set("rtl", "0"),
                   ("layout_direction", "goals")),
    "symbol on the wrong side": (
        lambda p: setattr(shape(p, 1, "Body").text_frame.paragraphs[0].runs[0], "text", "העיטור @tool"),
        ("layout_direction", "goals")),
    "code rtl": (lambda p: shape(p, 4, "Code").text_frame.paragraphs[0]._p.pPr.set("rtl", "1"),
                 ("layout_direction", "l1-example")),
    "code font": (lambda p: setattr(shape(p, 4, "Code").text_frame.paragraphs[0].runs[0].font, "name", "Arial"),
                  ("layout_fonts", "l1-example")),
    "small font": (lambda p: setattr(shape(p, 1, "Body").text_frame.paragraphs[0].runs[0].font, "size", Pt(9)),
                   ("layout_fonts", "goals")),
    "text overflow": (lambda p: setattr(shape(p, 1, "Body"), "height", Inches(0.5)), ("layout_text_fit", "goals")),
}


@pytest.mark.parametrize("name", DAMAGE)
def test_damaged_file_is_caught(tmp_path, name):
    change, expected = DAMAGE[name]
    path = save(tmp_path / "x.pptx", sample_outline())
    prs = Presentation(path)
    change(prs)
    prs.save(path)
    assert expected in failed(deck_checks.check_deck(path, sample_outline(), SOURCES)[1])


def test_missing_slide_and_unreadable_file_are_caught(tmp_path):
    path = save(tmp_path / "x.pptx", sample_outline())
    shorter = sample_outline()
    shorter["slides"].pop()
    assert failed(deck_checks.check_deck(path, shorter, SOURCES)[1]) == {("file_slide_count", None)}
    path.write_bytes(b"not a deck")
    assert failed(deck_checks.check_deck(path, sample_outline(), SOURCES)[1]) == {("file_opens", None)}
