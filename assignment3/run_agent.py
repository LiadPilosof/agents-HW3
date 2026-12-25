"""The full process: brief -> agent writes the outline -> validation -> build_deck -> limited repair.

    python run_agent.py        # needs OPENAI_API_KEY in .env, and makes paid model calls

The agent does the writing. This file owns the limits, and takes the final status from the reports
that build_deck saved, never from what the agent says about its own work.
"""

import json
import os
import re
import shutil
import sys
import time
from datetime import datetime

from deepagents import FilesystemPermission, create_deep_agent
from deepagents.backends import FilesystemBackend
from dotenv import load_dotenv
from langchain.agents.middleware import ModelCallLimitMiddleware, ToolCallLimitMiddleware
from langchain_core.callbacks import BaseCallbackHandler
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver

import deck_tools

MAX_MODEL_CALLS = 40
MAX_VALIDATIONS = 6  # for validate_outline, and the same again for replace_slides
MAX_REMINDERS = 2  # times the code sends an unfinished agent back to work
MAX_SECONDS = 15 * 60
SKILL_PATH = "/skills/four-levels-he-deck/SKILL.md"

SYSTEM_PROMPT = (
    "You create lesson decks. Read the skill that fits the task before you start and follow it. "
    "Do the work yourself, without delegating to sub-agents."
)
TASK = "Create the presentation described in /brief.json."


class ModelCallCounter(BaseCallbackHandler):
    """Counts every model call, including any made by a sub-agent, and stops the run past the limit."""

    raise_error = True

    def __init__(self):
        self.calls = 0

    def on_chat_model_start(self, *args, **kwargs):
        if self.calls >= MAX_MODEL_CALLS:
            raise RuntimeError(f"model call limit reached ({MAX_MODEL_CALLS})")
        self.calls += 1


class Trace:
    """Appends short, redacted events to trace.jsonl while the agent runs."""

    def __init__(self, path):
        self.path, self.started, self.events = path, time.monotonic(), []

    def add(self, event, **fields):
        entry = {"seconds": round(time.monotonic() - self.started, 1), "event": event, **fields}
        line = re.sub(r"(sk-|lsv2_)[\w-]+", "[redacted]", json.dumps(entry, ensure_ascii=False))
        self.events.append(json.loads(line))
        with self.path.open("a", encoding="utf-8") as file:
            file.write(line + "\n")

    def message(self, message):
        for call in getattr(message, "tool_calls", None) or []:
            args = {k: v if len(str(v)) <= 200 else f"{str(v)[:200]}... ({len(str(v))} characters)"
                    for k, v in call["args"].items()}
            self.add("tool_call", tool=call["name"], args=args)
        if message.type == "tool":
            self.add("tool_result", tool=message.name, **_summary(message))
        elif message.type == "ai" and message.text:
            self.add("agent_message", text=message.text[:1000])


def _summary(message):
    text = str(message.content)
    if message.name in ("validate_outline", "replace_slides", "build_deck"):
        try:
            result = json.loads(text)
        except ValueError:
            return {"result": text[:300]}
        result["failed_checks"] = [c for c in result["checks"] if not c["ok"]]
        result["checks_passed"] = len(result.pop("checks")) - len(result["failed_checks"])
        return result
    return {"characters": len(text), "result": text[:120]}


def _rounds(folder):
    """One entry per saved version: what failed, and which slides changed since the version before."""
    rounds, previous = [], None
    for version in sorted(folder.glob("deck_v*"), key=lambda p: (p.stat().st_ctime_ns, p.name)):
        outline = json.loads((version / "outline.json").read_text(encoding="utf-8"))
        report = json.loads((version / "report.json").read_text(encoding="utf-8"))
        slides = {str(s.get("id")): s for s in outline.get("slides", []) if isinstance(s, dict)}
        changed = [] if previous is None else [
            i for i in [*slides, *(p for p in previous if p not in slides)] if slides.get(i) != previous.get(i)]
        rounds.append({
            "version": version.name, "status": report["status"], "path": report["path"],
            "slide_count": report["slide_count"], "failed_checks": [c for c in report["checks"] if not c["ok"]],
            "slides_changed_since_previous": changed,
        })
        previous = slides
    return rounds


def _reminder(rounds):
    """What to tell an agent that stopped, or None if the deck passed or no builds are left."""
    if not rounds:
        return "No deck was built yet. Finish the outline according to the skill and call build_deck."
    if rounds[-1]["status"] == "passed" or len(rounds) >= deck_tools.MAX_BUILDS:
        return None
    problems = json.dumps(rounds[-1]["failed_checks"][:30], ensure_ascii=False)
    return f"The last build failed. Fix these problems according to the skill and build the next version: {problems}"


def run(model, model_name, run_id=None):
    """Run the agent once and return the report that is also saved as run_report.json."""
    workspace = deck_tools.WORKSPACE
    run_id = run_id or f"run-{datetime.now():%Y%m%d-%H%M%S}"
    folder = workspace / "output" / run_id
    folder.mkdir(parents=True)
    drafts = workspace / "drafts"
    if drafts.exists():  # left behind by an interrupted run
        drafts.rename(folder / "earlier_drafts")

    agent = create_deep_agent(
        model=model,
        tools=[deck_tools.validate_outline, deck_tools.replace_slides, deck_tools.make_build_deck(run_id)],
        system_prompt=SYSTEM_PROMPT,
        skills=["/skills/"],
        backend=FilesystemBackend(root_dir=workspace, virtual_mode=True),
        # The agent may write only its drafts: not the brief, the sources or the skill. It also cannot
        # read earlier results, so the outline has to come from the brief.
        permissions=[
            FilesystemPermission(operations=["write"], paths=["/drafts/**"]),
            FilesystemPermission(operations=["write"], paths=["/**"], mode="deny"),
            FilesystemPermission(operations=["read"], paths=["/output/**", "/outline.json"], mode="deny"),
        ],
        middleware=[
            ModelCallLimitMiddleware(thread_limit=MAX_MODEL_CALLS),
            ToolCallLimitMiddleware(tool_name="validate_outline", thread_limit=MAX_VALIDATIONS),
            ToolCallLimitMiddleware(tool_name="replace_slides", thread_limit=MAX_VALIDATIONS),
        ],
        checkpointer=InMemorySaver(),
    )
    trace, counter, stopped = Trace(folder / "trace.jsonl"), ModelCallCounter(), None
    tokens = {"input_tokens": 0, "output_tokens": 0, "cached_input_tokens": 0}
    trace.add("start", task=TASK, model=model_name)
    config = {"callbacks": [counter], "recursion_limit": 500, "configurable": {"thread_id": run_id}}
    request, reminders = TASK, 0
    try:
        while request and not stopped:
            stream = agent.stream({"messages": [{"role": "user", "content": request}]}, config, stream_mode="updates")
            for update in stream:
                for node in update.values():
                    messages = (node or {}).get("messages", [])
                    for message in messages if isinstance(messages, list) else []:
                        trace.message(message)
                        usage = getattr(message, "usage_metadata", None) or {}
                        cached = (usage.get("input_token_details") or {}).get("cache_read") or 0
                        usage = {**usage, "cached_input_tokens": cached}
                        tokens = {k: tokens[k] + usage.get(k, 0) for k in tokens}
                if time.monotonic() - trace.started > MAX_SECONDS:
                    stopped = f"time limit reached ({MAX_SECONDS} seconds)"
                    break
            request = _reminder(_rounds(folder)) if reminders < MAX_REMINDERS else None
            if request and not stopped:
                reminders += 1
                trace.add("reminder", text=request)
    except Exception as error:  # an API or limit error ends the run, but its report must still be saved
        stopped = f"{type(error).__name__}: {error}"[:500]

    if drafts.exists():
        drafts.rename(folder / "drafts")
    rounds = _rounds(folder)
    last = rounds[-1] if rounds else None
    remaining = last["failed_checks"] if last else [
        {"check": "build", "ok": False, "slide_id": None, "detail": "the agent did not build a deck"}]
    skill_read = any(e["event"] == "tool_call" and e["tool"] == "read_file" and e["args"].get("file_path") == SKILL_PATH
                     for e in trace.events)
    report = {
        "run_id": run_id, "status": "passed" if last and last["status"] == "passed" else "failed",
        "path": last and last["path"], "slide_count": last["slide_count"] if last else 0,
        "remaining_problems": remaining, "stopped_early": stopped, "skill_read": skill_read, "model": model_name,
        "limits": {"model_calls": MAX_MODEL_CALLS, "validations": MAX_VALIDATIONS, "builds": deck_tools.MAX_BUILDS, "reminders": MAX_REMINDERS,
                   "seconds": MAX_SECONDS},
        "model_calls": counter.calls, "evaluator_calls": 0, "reminders": reminders, **tokens,
        "seconds": round(time.monotonic() - trace.started, 1),
        "validations": [{k: e.get(k) for k in ("status", "failed_checks")} for e in trace.events
                        if e["event"] == "tool_result" and e["tool"] in ("validate_outline", "replace_slides") and "status" in e],
        "rounds": rounds,
    }
    if report["status"] == "passed":
        shutil.copy(folder / last["version"] / "outline.json", workspace / "outline.json")
    trace.add("end", status=report["status"], stopped_early=stopped)
    text = re.sub(r"(sk-|lsv2_)[\w-]+", "[redacted]", json.dumps(report, ensure_ascii=False, indent=2))
    (folder / "run_report.json").write_text(text + "\n", encoding="utf-8")
    return report


def run_from_env():
    load_dotenv(deck_tools.WORKSPACE.parent / ".env")
    name = os.getenv("MODEL_NAME", "gpt-5.4-mini")
    model = ChatOpenAI(model=name, reasoning_effort="medium", use_responses_api=True, timeout=300, max_retries=2)
    return run(model, name)


if __name__ == "__main__":
    result = run_from_env()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(result["status"] != "passed")
