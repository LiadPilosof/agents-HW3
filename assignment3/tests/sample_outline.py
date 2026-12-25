"""Filler outline for testing the checks. It is not the submitted deck: the agent writes that one."""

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

class State(TypedDict):
    course_id: str
    credits: int

def load(state):
    return {"credits": get_course.invoke({"course_id": state["course_id"]})["credits"]}

builder = StateGraph(State).add_node("load", load)
builder.add_edge(START, "load").add_edge("load", END)
print(builder.compile().invoke({"course_id": "AG201"}))'''.replace(
        'return {"credits": get_course.invoke({"course_id": state["course_id"]})["credits"]}',
        'course = get_course.invoke({"course_id": state["course_id"]})\n    return {"credits": course["credits"]}'),
    "agent": 'from langchain.agents import create_agent\n\nagent = create_agent("openai:gpt-5.4-mini", tools=[get_course])',
    "harness": 'from deepagents import create_deep_agent\n\nagent = create_deep_agent("openai:gpt-5.4-mini", tools=[get_course])',
}
OUTPUT = {"building_blocks": "4", "orchestration": "{'course_id': 'AG201', 'credits': 4}"}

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
        slide("title", "title", "title", {"subtitle": "כותרת משנה"}),
        slide("goals", "goals", "explain", bullets),
        slide("architecture", "architecture", "diagram", boxes),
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
