import json
import shutil

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

import deck_tools
import run_agent
from sample_outline import sample_outline

REAL_WORKSPACE = deck_tools.WORKSPACE
DRAFT = "/drafts/outline_1.json"


class ScriptedModel(BaseChatModel):
    """Plays back a fixed list of tool calls, then says it is done. No network."""

    script: list
    forever: bool = False
    turn: int = 0

    @property
    def _llm_type(self):
        return "scripted"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.turn += 1
        step = self.script[0] if self.forever else self.script[self.turn - 1] if self.turn <= len(self.script) else None
        calls = [{"name": step[0], "args": step[1], "id": f"call{self.turn}"}] if step else []
        message = AIMessage("" if calls else "The deck is ready!", tool_calls=calls)
        return ChatResult(generations=[ChatGeneration(message=message)])


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    shutil.copytree(REAL_WORKSPACE, tmp_path / "w", ignore=shutil.ignore_patterns("output", "outline.json", "drafts"))
    monkeypatch.setattr(deck_tools, "WORKSPACE", tmp_path / "w")
    return tmp_path / "w"


READ_SKILL = ("read_file", {"file_path": run_agent.SKILL_PATH})
VALIDATE = ("validate_outline", {"spec_path": DRAFT})


def write(outline):
    return ("write_file", {"file_path": DRAFT, "content": json.dumps(outline, ensure_ascii=False)})


def build(version):
    return ("build_deck", {"spec_path": DRAFT, "output_name": f"deck_v{version}.pptx"})


def kinds(workspace):
    lines = (workspace / "output/run-test/trace.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line)["event"] for line in lines]


def go(script, **kwargs):
    return run_agent.run(ScriptedModel(script=script, **kwargs), "scripted", "run-test")


def test_full_run_with_one_repair_is_reported_and_traced(workspace):
    broken = sample_outline()
    broken["slides"][1]["title"] = "TODO"
    fix = ("replace_slides", {"spec_path": DRAFT, "slides": [{**broken["slides"][1], "title": "מטרות"}]})
    report = go([READ_SKILL, write(broken), VALIDATE, build(1), fix, build(2)])
    assert (report["status"], report["slide_count"], report["skill_read"]) == ("passed", 22, True)
    assert [r["status"] for r in report["rounds"]] == ["failed", "passed"]
    assert report["rounds"][0]["failed_checks"][0]["slide_id"] == "goals"
    assert report["rounds"][1]["slides_changed_since_previous"] == ["goals"]
    folder = workspace / "output/run-test"
    events = [json.loads(line) for line in (folder / "trace.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [e["tool"] for e in events if e["event"] == "tool_call"] == [
        "read_file", "write_file", "validate_outline", "build_deck", "replace_slides", "build_deck"]
    assert json.loads((folder / "run_report.json").read_text(encoding="utf-8")) == report
    assert json.loads((workspace / "outline.json").read_text(encoding="utf-8"))["slides"][1]["title"] == "מטרות"
    assert (folder / "drafts/outline_1.json").exists() and not (workspace / "drafts").exists()


def test_agent_that_claims_success_without_building_fails(workspace):
    report = go([])
    assert (report["status"], report["path"], report["skill_read"]) == ("failed", None, False)
    assert report["remaining_problems"]
    assert kinds(workspace).count("reminder") == run_agent.MAX_REMINDERS


def test_agent_that_stops_early_is_sent_back_and_can_finish(workspace):
    report = go([READ_SKILL, None, write(sample_outline()), build(1)])
    assert (report["status"], report["reminders"]) == ("passed", 1)


def test_agent_cannot_change_the_brief_or_the_skill(workspace):
    before = {p: p.read_bytes() for p in workspace.rglob("*") if p.is_file()}
    go([READ_SKILL,
        ("edit_file", {"file_path": run_agent.SKILL_PATH, "old_string": "22", "new_string": "3"}),
        ("write_file", {"file_path": "/brief2.json", "content": "{}"}),
        ("read_file", {"file_path": "/brief.json"}),
        ("edit_file", {"file_path": "/brief.json", "old_string": "22", "new_string": "20"})])
    assert {p: p.read_bytes() for p in before} == before
    assert not (workspace / "brief2.json").exists()


def test_endless_agent_is_stopped(workspace, monkeypatch):
    monkeypatch.setattr(run_agent, "MAX_MODEL_CALLS", 5)
    report = go([READ_SKILL], forever=True)
    assert (report["status"], report["model_calls"]) == ("failed", 5)


def test_validation_calls_are_limited(workspace):
    go([write(sample_outline()), *[VALIDATE] * (run_agent.MAX_VALIDATIONS + 2)])
    lines = (workspace / "output/run-test/trace.jsonl").read_text(encoding="utf-8").splitlines()
    results = [e for e in map(json.loads, lines) if e["event"] == "tool_result" and e["tool"] == "validate_outline"]
    assert sum(e.get("status") == "passed" for e in results) == run_agent.MAX_VALIDATIONS


def test_earlier_outline_is_hidden_and_survives_a_failed_run(workspace):
    (workspace / "outline.json").write_text("earlier result", encoding="utf-8")
    go([("read_file", {"file_path": "/outline.json"})])
    trace = (workspace / "output/run-test/trace.jsonl").read_text(encoding="utf-8")
    assert "permission denied" in trace.lower() and "earlier result" not in trace
    assert (workspace / "outline.json").read_text(encoding="utf-8") == "earlier result"


def test_keys_are_redacted_from_the_trace(tmp_path):
    trace = run_agent.Trace(tmp_path / "t.jsonl")
    trace.add("x", text="key sk-proj-abc_123 and lsv2_pt_9")
    assert "abc" not in (tmp_path / "t.jsonl").read_text() and "pt_9" not in (tmp_path / "t.jsonl").read_text()
