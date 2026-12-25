"""Small local example: two slides about one catalog tool. No model, no API key."""

import json
from pathlib import Path

from langchain_core.tools import tool

import deck_kit

ROOT = Path(__file__).resolve().parent
WORKSPACE = ROOT / "workspace"
CATALOG = json.loads((WORKSPACE / "data" / "catalog.json").read_text(encoding="utf-8"))

EXAMPLE_CODE = '''\
@tool
def get_course(course_id: str) -> dict:
    """Return one course from the local catalog."""
    for course in CATALOG:
        if course["id"] == course_id:
            return course
    return {"error": f"unknown course: {course_id}"}

course = get_course.invoke({"course_id": "AG201"})
print(course["credits"], course["prerequisites"])'''


def run_example() -> str:
    """Execute exactly the code shown on the slide and return what it printed."""
    printed = []
    scope = {"tool": tool, "CATALOG": CATALOG, "print": lambda *a: printed.append(" ".join(map(str, a)))}
    exec(compile(EXAMPLE_CODE, "<slide>", "exec"), scope)
    return "\n".join(printed)


def smoke_outline() -> dict:
    common = {"level": "building_blocks", "source_ids": ["lab1"]}
    return {"slides": [
        {
            **common, "id": "explain", "title": "כלי (tool) הוא פונקציה שהמודל יכול לבקש", "kind": "explain",
            "content": {"bullets": [
                "ה־docstring הוא התיאור שהמודל קורא",
                "ה־type hints מגדירים את סכימת הארגומנטים",
                "המודל מבקש פעולה; הקוד שלנו מפעיל אותה",
            ]},
            "notes": "המודל אינו מריץ קוד בעצמו. הוא מחזיר בקשה עם שם הכלי והארגומנטים, והתוכנית שלנו מפעילה את הפונקציה ומחזירה לו את התוצאה.",
        },
        {
            **common, "id": "code", "title": "קריאת קורס מהקטלוג המקומי", "kind": "code",
            "content": {
                "code": EXAMPLE_CODE, "input": '{"course_id": "AG201"}', "expected_output": run_example(),
                "output_kind": "measured", "depends_on": [], "origin": "new",
            },
            "notes": "כאן מפעילים את הכלי ישירות, בלי מודל, ולכן הפלט נמדד בריצה מקומית. בשלב הבא נחבר את אותו כלי למודל ונראה מי מחליט מתי להפעיל אותו.",
        },
    ]}


def build_smoke_deck(path: Path) -> Path:
    prs = deck_kit.new_presentation()
    for slide in smoke_outline()["slides"]:
        deck_kit.add_slide(prs, slide, sources=[])
    path.parent.mkdir(parents=True, exist_ok=True)
    prs.save(path)
    return path


if __name__ == "__main__":
    print(build_smoke_deck(WORKSPACE / "output" / "smoke" / "smoke.pptx"))
