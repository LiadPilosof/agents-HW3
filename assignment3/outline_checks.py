"""Schema and deterministic checks for outline.json. No model is involved.

The field contract the agent reads is in the skill's references/outline_schema.md.
"""

import ast
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import tokenize
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError

from deck_kit import LEVEL_NAMES

LEVELS = ["building_blocks", "orchestration", "agent", "harness"]
LEVEL_ROLES = ["mechanism", "example", "result"]
LOCAL_LEVELS = {"building_blocks", "orchestration"}  # their examples must run without a model
ROLE_KIND = {
    "title": "title", "goals": "explain", "architecture": "diagram",
    "mechanism": "explain", "example": "code", "result": "result",
    "comparison": "table", "choice": "explain", "skill": "explain",
    "process": "diagram", "checks": "explain", "summary": "explain", "sources": "sources",
}
REQUIRED_ROLES = ["title", "goals", "architecture", "comparison", "process", "sources"]
EXAMPLE_API = {
    "building_blocks": "@tool", "orchestration": "StateGraph",
    "agent": "create_agent", "harness": "create_deep_agent",
}

EXAMPLE_MODEL = "gpt-5.4-mini"
REQUIRED_TERMS = {
    "building_blocks": ["ChatOpenAI", "AIMessage", "ToolMessage", "@tool"],
    "orchestration": ["StateGraph", "add_conditional_edges", "reducer"],
    "agent": ["create_agent", "checkpointer", "middleware"],
    "harness": ["write_todos", "task", "Skill", "FilesystemBackend"],
}

MIN_SLIDES, MAX_SLIDES = 20, 24
NOTES_WORDS = (20, 60)
TITLE_CHARS = 45
LINE_WORDS = 14
BULLETS = (3, 5)
CODE_LINES, OUTPUT_LINES, CODE_CHARS = 14, 2, 80
TABLE_COLUMNS, TABLE_ROWS, CELL_WORDS = 5, 5, 6
BOXES, LABEL_WORDS, DETAIL_WORDS = (3, 6), 4, 8

EXAMPLE_TIMEOUT_SECONDS = 30
ALLOWED_IMPORTS = {"json", "operator", "typing", "typing_extensions", "pydantic", "langchain_core", "langgraph"}
BLOCKED_NAMES = {"open", "exec", "eval", "compile", "input", "globals", "getattr", "setattr", "breakpoint"}

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Code = Annotated[str, StringConstraints(min_length=1)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Brief(Strict):
    title: Text
    audience: Text
    goals: list[Text] = Field(min_length=1)
    scenario: Text
    language: Literal["he"]
    slide_count: int = Field(ge=MIN_SLIDES, le=MAX_SLIDES)
    allowed_sources: list[Text] = Field(min_length=1)


class TitleContent(Strict):
    subtitle: Text


class ExplainContent(Strict):
    bullets: list[Text]


class CodeContent(Strict):
    code: Code
    input: Text
    expected_output: Code
    output_kind: Literal["measured", "illustrative"]
    depends_on: list[Text]
    origin: Literal["source", "adapted", "new"]


class ResultContent(Strict):
    expected_result: Text
    limitation: Text
    use_case: Text
    saved: Text
    developer_owns: Text


class TableContent(Strict):
    columns: list[Text]
    rows: list[list[Text]]


class Box(Strict):
    label: Text
    detail: Text


class DiagramContent(Strict):
    boxes: list[Box]


class SourcesContent(Strict):
    ids: list[Text]


CONTENT = {
    "title": TitleContent, "explain": ExplainContent, "code": CodeContent, "result": ResultContent,
    "table": TableContent, "diagram": DiagramContent, "sources": SourcesContent,
}


class Slide(Strict):
    id: Text
    title: Text
    level: Literal["building_blocks", "orchestration", "agent", "harness", "general"]
    role: Literal[tuple(ROLE_KIND)]
    kind: Literal[tuple(CONTENT)]
    content: dict
    notes: Text
    source_ids: list[Text] = Field(min_length=1)


class Outline(Strict):
    title: Text
    language: Literal["he"]
    slides: list[dict]


# Every check below returns its problems as (slide_id or None, detail) pairs.


def _errors(error: ValidationError, prefix=""):
    return [f"{prefix}{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors()]


def _schema(outline):
    try:
        Outline.model_validate(outline)
    except ValidationError as error:
        return [(None, detail) for detail in _errors(error)]
    problems = []
    for number, slide in enumerate(outline["slides"], 1):
        name = slide["id"] if isinstance(slide.get("id"), str) else f"#{number}"
        try:
            Slide.model_validate(slide)
        except ValidationError as error:
            problems += [(name, detail) for detail in _errors(error)]
            continue
        try:
            CONTENT[slide["kind"]].model_validate(slide["content"])
        except ValidationError as error:
            problems += [(name, detail) for detail in _errors(error, "content.")]
    return problems


def _slide_count(slides, brief):
    if len(slides) != brief["slide_count"]:
        return [(None, f"{len(slides)} slides, the brief asks for {brief['slide_count']}")]
    return []


def _unique_ids(slides):
    ids = [s["id"] for s in slides]
    return [(i, "id is used more than once") for i in sorted(set(ids)) if ids.count(i) > 1]


def _level_names(slides):
    """Each level has one name, on the cover, in the architecture diagram and where the level is introduced."""
    problems, names = [], [LEVEL_NAMES[level] for level in LEVELS]
    for slide in slides:
        if slide["kind"] == "title":
            text = slide["content"]["subtitle"]
            for name in sorted(names, key=len, reverse=True):  # longest first: one name contains another
                if name not in text:
                    problems.append((slide["id"], f"the subtitle must name all four levels, missing: {name}"))
                text = text.replace(name, "")
        elif slide["role"] == "architecture" and slide["kind"] == "diagram":
            if [box["label"] for box in slide["content"]["boxes"]] != names:
                problems.append((slide["id"], f"the box labels must be exactly, in order: {', '.join(names)}"))
        elif slide["role"] == "mechanism" and slide["level"] in LEVELS and LEVEL_NAMES[slide["level"]] not in slide["title"]:
            problems.append((slide["id"], f"the title must include the level's name: {LEVEL_NAMES[slide['level']]}"))
    return problems


def _coverage(slides):
    problems = _level_names(slides)
    for slide in slides:
        if slide["kind"] != ROLE_KIND[slide["role"]]:
            problems.append((slide["id"], f"role {slide['role']} needs kind {ROLE_KIND[slide['role']]}"))
        if (slide["role"] in LEVEL_ROLES) != (slide["level"] in LEVELS):
            problems.append((slide["id"], f"role {slide['role']} does not fit level {slide['level']}"))
    roles = [s["role"] for s in slides]
    problems += [(None, f"missing slide with role {r}") for r in REQUIRED_ROLES if r not in roles]
    for level in LEVELS:
        found = [s["role"] for s in slides if s["level"] == level]
        problems += [(None, f"level {level} is missing its {r} slide") for r in LEVEL_ROLES if r not in found]
        if found:
            shown = " ".join(t for s in slides if s["level"] == level for t in _strings(s["content"])).lower()
            problems += [(None, f"level {level} never mentions {t} on its slides")
                         for t in REQUIRED_TERMS[level] if t.lower() not in shown]
    order = [(LEVELS.index(s["level"]), LEVEL_ROLES.index(s["role"]))
             for s in slides if s["level"] in LEVELS and s["role"] in LEVEL_ROLES]
    if order != sorted(order):
        problems.append((None, "level slides are out of order: levels 1-4, each mechanism, example, result"))
    for slide in slides:
        if slide["role"] == "comparison" and slide["kind"] == "table":
            table = slide["content"]
            if len(table["rows"]) < 4 and len(table["columns"]) < 5:
                problems.append((slide["id"], "the comparison must cover all four levels"))
    return problems


def _notes(slides):
    problems = []
    low, high = NOTES_WORDS
    for slide in slides:
        words = slide["notes"].split()
        if not low <= len(words) <= high:
            problems.append((slide["id"], f"notes have {len(words)} words, expected {low}-{high}"))
        elif sum(bool(re.search("[א-ת]", w)) for w in words) < low / 2:
            problems.append((slide["id"], "notes must explain the slide in Hebrew"))
    return problems


def _sources(slides, brief, sources):
    allowed = {s["id"] for s in sources} & set(brief["allowed_sources"])
    problems = []
    for slide in slides:
        ids = slide["source_ids"] + (slide["content"]["ids"] if slide["kind"] == "sources" else [])
        problems += [(slide["id"], f"source {i} is unknown or not allowed") for i in sorted(set(ids) - allowed)]
    listed = {i for s in slides if s["kind"] == "sources" for i in s["content"]["ids"]}
    cited = {i for s in slides for i in s["source_ids"]}
    problems += [(None, f"source {i} is cited but not listed on the sources slide") for i in sorted(cited - listed)]
    return problems


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _strings(item)


def _claims_more_control(text):
    """Whether the text says level 2, 3 or 4 gives more control, unless it compares it with a higher level."""
    for match in re.finditer("יותר שליטה|שליטה (רבה|גדולה|גבוהה|מלאה) יותר", text):
        before = re.findall(r"רמה (\d)", text[:match.start()])
        after = re.findall(r"רמה (\d)", text[match.end():])
        if before and before[-1] > "1" and not any(level > before[-1] for level in after):
            return True
    return False


def _saved_texts(slide):
    """What a slide says the developer no longer writes: the saved field, or that column of the comparison."""
    content = slide["content"]
    if slide["kind"] == "result":
        return [content["saved"]]
    if slide["kind"] == "table":
        return [cell for row in content["rows"] for column, cell in zip(content["columns"], row) if "נחסך" in column]
    return []


def _final_text(slides):
    problems = []
    for slide in slides:
        everything = [slide["title"], slide["notes"], *_strings(slide["content"])]
        prose = [slide["title"], slide["notes"]]
        if slide["kind"] != "code":
            prose += _strings(slide["content"])
        for text in everything:
            if re.search(r"\b(TODO|TBD|FIXME)\b|lorem ipsum|placeholder", text, re.I) or text.strip() in ("...", "…"):
                problems.append((slide["id"], f"placeholder text: {text[:40]}"))
        for text in prose:
            if re.search("`|\\*\\*|[\u200e\u200f\u202a-\u202e\u2066-\u2069]", text):
                problems.append((slide["id"], f"Markdown or direction characters: {text[:40]}"))
            if re.search("מדינ(ה|ת|ות)", text):
                problems.append((slide["id"], "State means מצב here, not a country"))
            if _claims_more_control(text):
                problems.append((slide["id"], f"direct control shrinks as the level rises, it does not grow: {text[:40]}"))
        if any("זיכרון" in text for text in _saved_texts(slide)):
            problems.append((slide["id"], "memory is not saved at any level: the developer adds a checkpointer and thread_id"))
        # The model-tool loop is wired by the developer until create_agent provides it.
        if slide["kind"] == "result" and slide["level"] in LOCAL_LEVELS and "לולא" in slide["content"]["saved"]:
            problems.append((slide["id"], "saved: the tool loop is not saved at this level, only from create_agent up"))
    return problems


def _too_long(name, text, limit):
    count = len(text.split())
    return [f"{name} has {count} words, limit {limit}"] if count > limit else []


def _limits(slides):
    problems = []
    for slide in slides:
        found, content = [], slide["content"]
        if len(slide["title"]) > TITLE_CHARS:
            found.append(f"title has {len(slide['title'])} characters, limit {TITLE_CHARS}")
        if slide["kind"] == "title":
            found += _too_long("subtitle", content["subtitle"], LINE_WORDS)
        elif slide["kind"] == "explain":
            bullets = content["bullets"]
            if not BULLETS[0] <= len(bullets) <= BULLETS[1]:
                found.append(f"{len(bullets)} bullets, expected {BULLETS[0]}-{BULLETS[1]}")
            for i, bullet in enumerate(bullets, 1):
                found += _too_long(f"bullet {i}", bullet, LINE_WORDS)
        elif slide["kind"] == "result":
            for name, text in content.items():
                found += _too_long(name, text, LINE_WORDS)
        elif slide["kind"] == "code":
            for name, limit in (("code", CODE_LINES), ("input", 1), ("expected_output", OUTPUT_LINES)):
                lines = content[name].splitlines()
                if len(lines) > limit:
                    found.append(f"{name} has {len(lines)} lines, limit {limit}")
                if max(map(len, lines), default=0) > CODE_CHARS:
                    found.append(f"{name} has a line over {CODE_CHARS} characters")
        elif slide["kind"] == "table":
            columns, rows = content["columns"], content["rows"]
            if not 1 <= len(columns) <= TABLE_COLUMNS or not 1 <= len(rows) <= TABLE_ROWS:
                found.append(f"table is {len(rows)}x{len(columns)}, limit {TABLE_ROWS}x{TABLE_COLUMNS}")
            for i, row in enumerate(rows, 1):
                if len(row) != len(columns):
                    found.append(f"row {i} has {len(row)} cells, expected {len(columns)}")
            for cell in [*columns, *(c for row in rows for c in row)]:
                found += _too_long(f"cell '{cell[:20]}'", cell, CELL_WORDS)
        elif slide["kind"] == "diagram":
            boxes = content["boxes"]
            if not BOXES[0] <= len(boxes) <= BOXES[1]:
                found.append(f"{len(boxes)} boxes, expected {BOXES[0]}-{BOXES[1]}")
            for box in boxes:
                found += _too_long(f"label '{box['label'][:20]}'", box["label"], LABEL_WORDS)
                found += _too_long(f"detail '{box['detail'][:20]}'", box["detail"], DETAIL_WORDS)
        problems += [(slide["id"], detail) for detail in found]
    return problems


def _syntax_error(code):
    try:
        ast.parse(code)
    except (SyntaxError, ValueError) as error:
        return f"invalid Python: {error}"
    return None


def _with_dependencies(slide, by_id):
    """Slides whose code runs before this one, in order, followed by the slide itself."""
    chain = []

    def visit(current):
        for name in current["content"]["depends_on"]:
            visit(by_id[name])
        if current not in chain:
            chain.append(current)

    visit(slide)
    return chain


def _routes(code):
    """Whether add_conditional_edges maps to two different targets and something in the code chooses."""
    tree = list(ast.walk(ast.parse(code)))
    for node in tree:
        if isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "add_conditional_edges":
            targets = node.args[2] if len(node.args) > 2 else next(
                (k.value for k in node.keywords if k.arg == "path_map"), None)
            values = targets.values if isinstance(targets, ast.Dict) else getattr(targets, "elts", [])
            if len({ast.dump(v) for v in values}) > 1:
                return any(isinstance(n, (ast.If, ast.IfExp)) for n in tree)
    return False


def _typed_state(code):
    """Whether every StateGraph(...) gets a TypedDict. With a plain dict each node replaces the whole State."""
    tree = list(ast.walk(ast.parse(code)))
    name = lambda node: getattr(node, "id", getattr(node, "attr", ""))
    typed = {n.name for n in tree if isinstance(n, ast.ClassDef) and "TypedDict" in map(name, n.bases)}
    typed |= {name(target) for n in tree if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call)
              and name(n.value.func) == "TypedDict" for target in n.targets}
    for node in tree:
        if isinstance(node, ast.Call) and name(node.func) == "StateGraph":
            schema = node.args[0] if node.args else next(
                (k.value for k in node.keywords if k.arg == "state_schema"), None)
            if name(schema) not in typed:
                return False
    return True


def _code_rules(slide):
    """Mistakes that are valid Python but would teach something wrong or unreadable."""
    code, problems = slide["content"]["code"], []
    first = slide["level"] == "building_blocks" and slide["role"] == "example"
    if "def get_course" in code and not first:
        problems.append("get_course is defined again: use depends_on with the level 1 example instead")
    if first and "def get_course" not in code:
        problems.append("the level 1 example must define get_course")
    others = sorted(set(re.findall(r"\bgpt-[\w.-]+", code)) - {EXAMPLE_MODEL})
    if others:
        problems.append(f"model {others[0]} should be openai:{EXAMPLE_MODEL}")
    if "skills=" in code and "FilesystemBackend(" not in code:
        problems.append("skills= finds no files without backend=FilesystemBackend(...)")
    if "thread_id" in code and "checkpointer" not in code:
        problems.append("thread_id does nothing without a checkpointer")
    if slide["level"] == "orchestration" and slide["role"] == "example" and not _routes(code):
        problems.append("add_conditional_edges must choose by State between two different targets, listed in its path map")
    if slide["level"] == "orchestration" and slide["role"] == "example" and not _typed_state(code):
        problems.append("StateGraph needs a State defined with TypedDict: with dict each node replaces the whole State")
    squeeze = lambda text: "".join(text.split())
    if squeeze(slide["content"]["input"]) not in squeeze(code):
        problems.append("input does not appear in the code")
    if any(token.string == ";" for token in tokenize.generate_tokens(io.StringIO(code).readline)):
        problems.append("one statement per line, without ;")
    return problems


def _code(slides):
    problems, seen = [], {}
    for slide in slides:
        if slide["kind"] == "code":
            content = slide["content"]
            error = _syntax_error(content["code"])
            if error:
                problems.append((slide["id"], error))
            else:
                problems += [(slide["id"], detail) for detail in _code_rules(slide)]
            missing = [d for d in content["depends_on"] if d not in seen]
            problems += [(slide["id"], f"depends_on {d} is not an earlier code slide") for d in missing]
            if not missing:
                seen[slide["id"]] = slide
                if slide["role"] == "example" and slide["level"] in LEVELS:
                    if EXAMPLE_API[slide["level"]] not in content["code"]:
                        problems.append((slide["id"], f"example must use {EXAMPLE_API[slide['level']]}"))
                    if not any("get_course" in s["content"]["code"] for s in _with_dependencies(slide, seen)):
                        problems.append((slide["id"], "example must use the shared get_course tool"))
                    if slide["level"] in LOCAL_LEVELS and content["output_kind"] != "measured":
                        problems.append((slide["id"], "this level's example must run locally: output_kind measured"))
    return problems


def _unsafe(code):
    for node in ast.walk(ast.parse(code)):
        modules = []
        if isinstance(node, ast.Import):
            modules = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            modules = [node.module or "."]
        for module in modules:
            if module.split(".")[0] not in ALLOWED_IMPORTS:
                return f"import {module} is not allowed in a measured example"
        # Only bare names are blocked: compile(...) is not allowed, but graph.compile() is.
        name = node.id if isinstance(node, ast.Name) else None
        attribute = node.attr if isinstance(node, ast.Attribute) else ""
        if name in BLOCKED_NAMES or (name or attribute).startswith("__"):
            return f"{name or attribute} is not allowed in a measured example"
    return None


_RUNNER = """
import contextlib, io, json, sys
job = json.load(sys.stdin)
scope = {"__name__": "example", "CATALOG": job["catalog"]}
for code in job["codes"][:-1]:
    with contextlib.redirect_stdout(io.StringIO()):
        exec(compile(code, "<dependency>", "exec"), scope)
exec(compile(job["codes"][-1], "<slide>", "exec"), scope)
"""


def run_example(codes, catalog):
    """Run code slides in order and return (printed text of the last one, error or None).

    A separate process with no API keys, an empty working folder and a time limit. Together with
    the import list this stops accidents, but it is not a security sandbox.
    """
    for code in codes:
        reason = _unsafe(code)
        if reason:
            return "", reason
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONIOENCODING": "utf-8"}
    with tempfile.TemporaryDirectory() as folder:
        try:
            done = subprocess.run(
                [sys.executable, "-I", "-c", _RUNNER], input=json.dumps({"codes": codes, "catalog": catalog}),
                capture_output=True, encoding="utf-8", cwd=folder, env=env, timeout=EXAMPLE_TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired:
            return "", f"did not finish in {EXAMPLE_TIMEOUT_SECONDS} seconds"
    if done.returncode:
        return done.stdout, (done.stderr.strip().splitlines() or ["failed"])[-1]
    return done.stdout.strip(), None


def _measured_output(slides, catalog):
    by_id = {s["id"]: s for s in slides if s["kind"] == "code"}
    problems = []
    for slide in by_id.values():
        if slide["content"]["output_kind"] == "measured":
            codes = [s["content"]["code"] for s in _with_dependencies(slide, by_id)]
            printed, error = run_example(codes, catalog)
            if error:
                problems.append((slide["id"], f"example failed: {error}"))
            elif printed != slide["content"]["expected_output"].strip():
                problems.append((slide["id"], f"example printed {printed[:200]!r}, not expected_output"))
    return problems


def check_brief(brief, sources):
    try:
        Brief.model_validate(brief)
    except ValidationError as error:
        return _errors(error)
    known = {s["id"] for s in sources}
    return [f"allowed source {i} is not in sources.json" for i in brief["allowed_sources"] if i not in known]


def check_outline(outline, brief, sources, catalog):
    """Return every check as {"check", "ok", "slide_id", "detail"}; failures get one entry per problem."""
    report = []

    def record(name, problems):
        if not problems:
            report.append({"check": name, "ok": True, "slide_id": None, "detail": ""})
        report.extend({"check": name, "ok": False, "slide_id": i, "detail": d} for i, d in problems)
        return not problems

    # The other checks read these fields, so they only make sense on a well-formed outline.
    if not record("schema", _schema(outline)):
        return report
    slides = outline["slides"]
    record("slide_count", _slide_count(slides, brief))
    unique = record("unique_ids", _unique_ids(slides))
    record("coverage", _coverage(slides))
    record("notes", _notes(slides))
    record("sources", _sources(slides, brief, sources))
    record("final_text", _final_text(slides))
    record("limits", _limits(slides))
    # Running examples needs unambiguous ids, valid syntax and resolvable dependencies.
    if record("code", _code(slides)) and unique:
        record("measured_output", _measured_output(slides, catalog))
    return report
