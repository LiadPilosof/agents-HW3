import copy
import json
import re

import pytest

import deck_tools
import outline_checks as oc
from sample_outline import sample_outline

WORKSPACE = deck_tools.WORKSPACE
BRIEF, SOURCES, CATALOG = (
    json.loads((WORKSPACE / name).read_text(encoding="utf-8"))
    for name in ("brief.json", "sources.json", "data/catalog.json")
)


def failures(outline):
    return [(c["check"], c["slide_id"]) for c in oc.check_outline(outline, BRIEF, SOURCES, CATALOG) if not c["ok"]]


def by_id(outline, name):
    return next(s for s in outline["slides"] if s["id"] == name)


def code(outline, name="l1-example"):
    return by_id(outline, name)["content"]


def test_brief_is_valid_and_bad_briefs_are_not():
    assert oc.check_brief(BRIEF, SOURCES) == []
    assert oc.check_brief({**BRIEF, "slide_count": 12}, SOURCES)
    assert oc.check_brief({**BRIEF, "allowed_sources": ["blog"]}, SOURCES)


def test_valid_outline_passes_every_check():
    report = oc.check_outline(sample_outline(), BRIEF, SOURCES, CATALOG)
    assert [c for c in report if not c["ok"]] == []
    assert {c["check"] for c in report} == {
        "schema", "slide_count", "unique_ids", "coverage", "notes", "sources", "final_text", "limits",
        "code", "measured_output",
    }


# Each case breaks one thing in a valid outline and names the exact failure it must cause.
CASES = {
    "missing field": (lambda o: by_id(o, "goals").pop("notes"), ("schema", "goals")),
    "unknown field": (lambda o: by_id(o, "goals").update(color="red"), ("schema", "goals")),
    "empty field": (lambda o: code(o).update(input=" "), ("schema", "l1-example")),
    "no sources": (lambda o: by_id(o, "goals").update(source_ids=[]), ("schema", "goals")),
    "wrong count": (lambda o: o["slides"].remove(by_id(o, "choice")), ("slide_count", None)),
    "missing topic": (
        lambda o: by_id(o, "l2-mechanism")["content"].update(bullets=["שורה"] * 3), ("coverage", None)),
    "input not in code": (lambda o: code(o).update(input="AG999"), ("code", "l1-example")),
    "repeated id": (lambda o: by_id(o, "choice").update(id="goals"), ("unique_ids", "goals")),
    "missing level": (
        lambda o: o.update(slides=[s for s in o["slides"] if s["level"] != "agent"]), ("coverage", None)),
    "levels out of order": (lambda o: o["slides"].insert(3, o["slides"].pop(14)), ("coverage", None)),
    "wrong kind for role": (lambda o: by_id(o, "process").update(role="goals"), ("coverage", "process")),
    "other level name on the cover": (
        lambda o: by_id(o, "title")["content"].update(subtitle="אבני בניין, גרף, סוכן ומסגרת עבודה לסוכן"),
        ("coverage", "title")),
    "level left out of the cover": (
        lambda o: by_id(o, "title")["content"].update(subtitle="אבני בניין, תזמור ומסגרת עבודה לסוכן"),
        ("coverage", "title")),
    "other level name in the diagram": (
        lambda o: by_id(o, "architecture")["content"]["boxes"][3].update(label="מסגרת עומק"), ("coverage", "architecture")),
    "other level name in a title": (
        lambda o: by_id(o, "l4-mechanism").update(title="רמה 4: מסגרת עומק"), ("coverage", "l4-mechanism")),
    "short comparison": (lambda o: by_id(o, "comparison")["content"]["rows"].pop(), ("coverage", "comparison")),
    "short notes": (lambda o: by_id(o, "goals").update(notes="קצר מדי"), ("notes", "goals")),
    "notes are only links": (lambda o: by_id(o, "goals").update(notes="https://x.io " * 25), ("notes", "goals")),
    "unknown source": (lambda o: by_id(o, "goals").update(source_ids=["blog"]), ("sources", "goals")),
    "source not in brief": (lambda o: by_id(o, "goals").update(source_ids=["docs-git-tag"]), ("sources", "goals")),
    "source not listed": (lambda o: by_id(o, "goals").update(source_ids=["lab2"]), ("sources", None)),
    "placeholder": (lambda o: by_id(o, "goals")["content"]["bullets"].append("TODO"), ("final_text", "goals")),
    "markdown": (lambda o: by_id(o, "goals").update(title="**כותרת**"), ("final_text", "goals")),
    "long title": (lambda o: by_id(o, "goals").update(title="א" * 46), ("limits", "goals")),
    "too many bullets": (lambda o: by_id(o, "goals")["content"].update(bullets=["שורה"] * 6), ("limits", "goals")),
    "long bullet": (lambda o: by_id(o, "goals")["content"].update(bullets=["מילה " * 15] * 3), ("limits", "goals")),
    "long code": (lambda o: code(o).update(code=code(o)["code"] + "\n#" * 9), ("limits", "l1-example")),
    "wide code": (lambda o: code(o).update(code=code(o)["code"] + "  #" + "x" * 80), ("limits", "l1-example")),
    "input over one line": (lambda o: code(o).update(input="a\nb"), ("limits", "l1-example")),
    "uneven table": (lambda o: by_id(o, "comparison")["content"]["rows"].append(["א"]), ("limits", "comparison")),
    "bad syntax": (lambda o: code(o).update(code="@tool\ndef get_course(:"), ("code", "l1-example")),
    "later dependency": (lambda o: code(o).update(depends_on=["l2-example"]), ("code", "l1-example")),
    "depends on itself": (lambda o: code(o).update(depends_on=["l1-example"]), ("code", "l1-example")),
    "wrong api": (lambda o: code(o, "l3-example").update(code="get_course"), ("code", "l3-example")),
    "tool defined twice": (
        lambda o: code(o, "l2-example").update(code=code(o)["code"] + "\nStateGraph"), ("code", "l2-example")),
    "other model": (
        lambda o: code(o, "l3-example").update(code='create_agent("gpt-4o-mini", tools=[get_course])'),
        ("code", "l3-example")),
    "skills without backend": (
        lambda o: code(o, "l4-example").update(code='create_deep_agent(tools=[get_course], skills=["/skills/"])'),
        ("code", "l4-example")),
    "state as a country": (
        lambda o: by_id(o, "goals").update(notes=by_id(o, "goals")["notes"] + " שהמדינה מצטברת"), ("final_text", "goals")),
    "loop saved too early": (
        lambda o: by_id(o, "l2-result")["content"].update(saved="נחסכת לולאת הכלים"), ("final_text", "l2-result")),
    "memory saved": (
        lambda o: by_id(o, "l3-result")["content"].update(saved="הגרף, לולאת הכלים והזיכרון הבסיסי"),
        ("final_text", "l3-result")),
    "memory saved in the comparison": (
        lambda o: by_id(o, "comparison")["content"].update(columns=["רמה", "מה נחסך"], rows=[["3", "לולאה וזיכרון"]] * 4),
        ("final_text", "comparison")),
    "more control higher up": (
        lambda o: by_id(o, "summary")["content"]["bullets"].append("רמה 2 מוסיפה מצב וניתוב, עם יותר שליטה."),
        ("final_text", "summary")),
    "routing with one target": (
        lambda o: code(o, "l2-example").update(code=code(o, "l2-example")["code"].replace('"explain", "open"', 'END, "open"')),
        ("code", "l2-example")),
    "routing that ignores state": (
        lambda o: code(o, "l2-example").update(
            code=code(o, "l2-example")["code"].replace(' if course["prerequisites"] else "open"', "")),
        ("code", "l2-example")),
    "state without fields": (
        lambda o: code(o, "l2-example").update(
            code=code(o, "l2-example")["code"].replace("StateGraph(State)", "StateGraph(dict)")),
        ("code", "l2-example")),
    "thread without memory": (
        lambda o: code(o, "l4-example").update(code=code(o, "l4-example")["code"] + "\nthread_id = 1"), ("code", "l4-example")),
    "crammed lines": (lambda o: code(o).update(code=code(o)["code"] + "; print()"), ("code", "l1-example")),
    "dodges measuring": (lambda o: code(o).update(output_kind="illustrative"), ("code", "l1-example")),
    "wrong output": (lambda o: code(o).update(expected_output="5"), ("measured_output", "l1-example")),
    "crash": (lambda o: code(o).update(code=code(o)["code"] + "\n1 / 0"), ("measured_output", "l1-example")),
    "unsafe import": (
        lambda o: code(o).update(code="import os\n" + code(o)["code"]), ("measured_output", "l1-example")),
}


@pytest.mark.parametrize("name", CASES)
def test_broken_outline_is_caught(name):
    change, expected = CASES[name]
    outline = copy.deepcopy(sample_outline())
    change(outline)
    assert expected in failures(outline)


def test_correct_claims_about_control_are_allowed():
    for text in ("רמה 1 נותנת יותר שליטה.", "רמה 2 נותנת יותר שליטה מאשר רמה 3.", "ברמה נמוכה יש יותר שליטה.",
                 "רמה 4 נוחה יותר, עם פחות שליטה."):
        assert not oc._claims_more_control(text), text
    assert oc._claims_more_control("רמה 3 נותנת יותר שליטה מאשר רמה 2.")


def test_graph_example_the_skill_asks_for_fits_the_limits():
    outline = sample_outline()
    code(outline, "l2-example").update(expected_output="4", code="""\
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
class State(TypedDict):
    course_id: str
    course: dict
def fetch(state):
    return {'course': get_course.invoke({'course_id': state['course_id']})}
def route(state):
    return 'fetch' if state['course_id'].startswith('AG') else 'end'
g = StateGraph(State)
g.add_node('fetch', fetch)
g.add_conditional_edges(START, route, {'fetch': 'fetch', 'end': END})
g.add_edge('fetch', END)
print(g.compile().invoke({'course_id': 'AG201'})['course']['credits'])""")
    assert failures(outline) == []


def test_unsafe_calls_are_refused_before_running():
    for code in ("open('x')", "().__class__", "__import__('os')", "from os import path"):
        assert "not allowed" in oc.run_example([code], CATALOG)[1]


def test_example_that_never_ends_is_stopped(monkeypatch):
    monkeypatch.setattr(oc, "EXAMPLE_TIMEOUT_SECONDS", 1)
    assert "did not finish" in oc.run_example(["while True: pass"], CATALOG)[1]


def test_example_cannot_see_api_keys(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "secret")
    # json.codecs.sys reaches the real modules, past the import list
    printed, error = oc.run_example(["import json\nprint(json.codecs.sys.modules['os'].environ.get('OPENAI_API_KEY'))"], CATALOG)
    assert (printed, error) == ("None", None)


def test_tool_reports_pass_fail_and_unreadable_files(tmp_path, monkeypatch):
    for name in ("brief.json", "sources.json", "data/catalog.json"):
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text((WORKSPACE / name).read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(deck_tools, "WORKSPACE", tmp_path)
    outline = sample_outline()

    def status(path="/outline.json"):
        return deck_tools.validate_outline.invoke({"spec_path": path})["status"]

    assert status() == "error"  # not written yet
    (tmp_path / "outline.json").write_text("{", encoding="utf-8")
    assert status() == "error"
    (tmp_path / "outline.json").write_text(json.dumps(outline), encoding="utf-8")
    assert status() == "passed"
    outline["slides"].pop()
    (tmp_path / "outline.json").write_text(json.dumps(outline), encoding="utf-8")
    assert status() == "failed"
    assert status("/../outline.json") == "error"


def test_replace_slides_changes_only_the_named_slides_of_a_draft(tmp_path, monkeypatch):
    for name in ("brief.json", "sources.json", "data/catalog.json"):
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text((WORKSPACE / name).read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(deck_tools, "WORKSPACE", tmp_path)
    (tmp_path / "drafts").mkdir()
    draft, good = tmp_path / "drafts/a.json", sample_outline()
    broken = copy.deepcopy(good)
    by_id(broken, "goals")["title"] = "TODO"
    draft.write_text(json.dumps(broken), encoding="utf-8")

    def replace(slides, path="/drafts/a.json"):
        return deck_tools.replace_slides.invoke({"spec_path": path, "slides": slides})["status"]

    before = draft.read_bytes()
    assert replace([{**by_id(good, "goals"), "id": "nope"}]) == "error"
    assert replace([{}]) == "error"
    assert replace([], "/brief.json") == replace([], "/drafts/../brief.json") == "error"
    assert draft.read_bytes() == before
    assert replace([by_id(good, "goals")]) == "passed"
    assert json.loads(draft.read_text(encoding="utf-8")) == good


def test_paths_cannot_leave_the_workspace(tmp_path, monkeypatch):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "link").symlink_to(tmp_path)
    monkeypatch.setattr(deck_tools, "WORKSPACE", workspace)
    assert deck_tools.resolve_in_workspace("/a/b.json") == workspace.resolve() / "a" / "b.json"
    for path in ("../x", "/a/../../x", "/link/x"):
        with pytest.raises(ValueError):
            deck_tools.resolve_in_workspace(path)


def test_limits_in_the_skill_match_the_checks():
    skill = (WORKSPACE / "skills/four-levels-he-deck/SKILL.md").read_text(encoding="utf-8")
    rows = dict(re.findall(r"^\| (?:`?)([^`|]+?)(?:`?) \| (.+?) \|$", skill, re.M))
    numbers = lambda name: [int(n) for n in re.findall(r"\d+", rows[name])]
    assert numbers("כותרת") == [oc.TITLE_CHARS]
    assert numbers("bullets") == [*oc.BULLETS, oc.LINE_WORDS]
    assert numbers("code")[:2] == [oc.CODE_LINES, oc.CODE_CHARS]
    assert numbers("input") == [oc.CODE_CHARS]
    assert numbers("expected_output") == [oc.OUTPUT_LINES, oc.CODE_CHARS]
    assert numbers("table") == [oc.TABLE_COLUMNS, oc.TABLE_ROWS, oc.CELL_WORDS]
    assert numbers("diagram") == [*oc.BOXES, oc.LABEL_WORDS, oc.DETAIL_WORDS]
