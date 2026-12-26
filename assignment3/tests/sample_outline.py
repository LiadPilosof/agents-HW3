"""Filler outline for testing the checks. It is not the submitted deck: the agent writes that one."""

from deck_kit import LEVEL_NAMES

NOTES = "זוהי הערת מרצה לבדיקה בלבד והיא מסבירה בקצרה את הקוד ואת המגבלה שלו וגם את הקשר " \
        "אל השקופית הקודמת כדי שיהיו כאן מספיק מילים בעברית"
CODE = {
    "building_blocks": '''\
from langchain_core.tools import tool

@tool
def get_course(course_id: str) -> dict:
    """Return one course from the local catalog."""
    return next(c for c in CATALOG if c["id"] == course_id)

print(get_course.invoke({"course_id": "AG201"})["credits"])''',
    "orchestration": '''\
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
State = TypedDict("State", {"course_id": str, "answer": str})
def route(state):
    course = get_course.invoke({"course_id": state["course_id"]})
    return "blocked" if course["prerequisites"] else "open"
def explain(state):
    return {"answer": "blocked"}
builder = StateGraph(State)
builder.add_node("explain", explain)
builder.add_conditional_edges(START, route, {"blocked": "explain", "open": END})
builder.add_edge("explain", END)
print(builder.compile().invoke({"course_id": "AG201"})["answer"])''',
    "agent": 'from langchain.agents import create_agent\n\nagent = create_agent("openai:gpt-5.4-mini", tools=[get_course])',
    "harness": 'from deepagents import create_deep_agent\n\nagent = create_deep_agent("openai:gpt-5.4-mini", tools=[get_course])',
}
OUTPUT = {"building_blocks": "4", "orchestration": "blocked"}

AGENT_CALL = '\n\nagent.invoke({"messages": [("user", "AG201")]})'
CODE["agent"] += AGENT_CALL
CODE["harness"] += AGENT_CALL
TERMS = {
    "building_blocks": "ChatOpenAI AIMessage ToolMessage @tool", "orchestration": "add_conditional_edges reducer",
    "agent": "checkpointer Middleware", "harness": "write_todos task Skill FilesystemBackend",
}


def slide(id, role, kind, content, level="general"):
    return {"id": id, "title": "כותרת לבדיקה", "level": level, "role": role, "kind": kind,
            "content": content, "notes": NOTES, "source_ids": ["lab1"]}


def sample_outline():
    bullets = {"bullets": ["שורה ראשונה", "שורה שנייה", "שורה שלישית"]}
    boxes = {"boxes": [{"label": f"שלב {i}", "detail": "הסבר קצר"} for i in range(3)]}
    slides = [
        slide("title", "title", "title", {"subtitle": ", ".join(LEVEL_NAMES.values())}),
        slide("goals", "goals", "explain", bullets),
        slide("architecture", "architecture", "diagram", {
            "boxes": [{"label": name, "detail": "הסבר קצר"} for name in LEVEL_NAMES.values()]}),
    ]
    for number, level in enumerate(CODE, 1):
        slides += [
            slide(f"l{number}-mechanism", "mechanism", "explain", {"bullets": [TERMS[level], *bullets["bullets"][1:]]}, level),
            slide(f"l{number}-example", "example", "code", {
                "code": CODE[level], "input": "AG201", "expected_output": OUTPUT.get(level, "תשובת המודל"),
                "output_kind": "measured" if level in OUTPUT else "illustrative",
                "depends_on": [] if number == 1 else ["l1-example"], "origin": "new",
            }, level),
            slide(f"l{number}-result", "result", "result", {
                name: "טקסט קצר" for name in ("expected_result", "limitation", "use_case", "saved", "developer_owns")
            }, level),
        ]
        slides[-3]["title"] = f"רמה {number}: {LEVEL_NAMES[level]}"
    slides += [
        slide("comparison", "comparison", "table", {"columns": ["רמה", "שליטה"], "rows": [["שם", "מידה"]] * 4}),
        slide("choice", "choice", "explain", bullets),
        slide("skill", "skill", "explain", bullets),
        slide("process", "process", "diagram", boxes),
        slide("checks", "checks", "explain", bullets),
        slide("summary", "summary", "explain", bullets),
        slide("sources", "sources", "sources", {"ids": ["lab1"]}),
    ]
    return {"title": "בדיקה", "language": "he", "slides": slides}
