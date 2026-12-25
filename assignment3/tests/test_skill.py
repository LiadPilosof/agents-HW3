import contextlib
import io
import json
import re
from pathlib import Path

from deepagents.backends import FilesystemBackend
from deepagents.middleware.skills import SkillsMiddleware

WORKSPACE = Path(__file__).resolve().parents[1] / "workspace"
SKILL_DIR = WORKSPACE / "skills" / "four-levels-he-deck"
READ_LIMIT = 100  # read_file returns 100 lines by default; longer files could be read only in part


def test_skill_is_discovered_through_the_agents_backend():
    backend = FilesystemBackend(root_dir=WORKSPACE, virtual_mode=True)
    middleware = SkillsMiddleware(backend=backend, sources=["/skills/"])
    [skill] = middleware.before_agent({"messages": []}, None, {})["skills_metadata"]
    assert skill["name"] == "four-levels-he-deck"
    assert skill["path"] == "/skills/four-levels-he-deck/SKILL.md"
    assert backend.read(skill["path"]).error is None


def test_files_the_agent_reads_fit_in_one_read():
    inputs = ["brief.json", "sources.json", "references/level_notes.md", "data/catalog.json"]
    for path in [*SKILL_DIR.rglob("*.md"), *(WORKSPACE / name for name in inputs)]:
        assert len(path.read_text(encoding="utf-8").splitlines()) <= READ_LIMIT, path.name


def test_skill_has_no_placeholders():
    for path in SKILL_DIR.rglob("*.md"):
        assert "TODO" not in path.read_text(encoding="utf-8")


def test_every_support_file_named_in_the_skill_exists():
    text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    paths = set(re.findall(r"`(/[\w/.-]+\.(?:md|json))`", text))
    made_later = {"/drafts/outline_1.json", "/drafts/outline_2.json"}  # the agent writes them during the run
    assert "/skills/four-levels-he-deck/references/outline_schema.md" in paths
    for path in paths - made_later:
        assert (WORKSPACE / path.lstrip("/")).exists(), path


def test_example_slide_follows_the_rules_it_teaches():
    text = (SKILL_DIR / "references" / "outline_schema.md").read_text(encoding="utf-8")
    slide = json.loads(re.search(r"```json\n(.*?)```", text, re.S).group(1))
    content = slide["content"]
    assert len(slide["title"]) <= 45
    assert 20 <= len(slide["notes"].split()) <= 60
    lines = content["code"].splitlines()
    assert len(lines) <= 14 and max(map(len, lines)) <= 80
    known = {s["id"] for s in json.loads((WORKSPACE / "sources.json").read_text(encoding="utf-8"))}
    assert set(slide["source_ids"]) <= known

    catalog = json.loads((WORKSPACE / "data" / "catalog.json").read_text(encoding="utf-8"))
    printed = io.StringIO()
    with contextlib.redirect_stdout(printed):
        exec(compile(content["code"], "<example>", "exec"), {"CATALOG": catalog})
    assert printed.getvalue().strip() == content["expected_output"]
