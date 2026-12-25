"""Tools the Deep Agent can call. Paths are virtual: "/" is the assignment's workspace folder."""

import json
import re
from pathlib import Path

from langchain_core.tools import tool

import deck_kit
from deck_checks import check_deck
from outline_checks import check_outline

WORKSPACE = Path(__file__).resolve().parent / "workspace"
MAX_BUILDS = 3  # the first build and at most two repair rounds


def resolve_in_workspace(path: str) -> Path:
    """Map an agent path to a real one, or raise if it leaves the workspace.

    FilesystemBackend protects only its own file tools, so custom tools must check for themselves.
    """
    if ".." in Path(path).parts:
        raise ValueError(f"path may not contain '..': {path}")
    real = (WORKSPACE / path.lstrip("/")).resolve()  # also follows symbolic links
    if not real.is_relative_to(WORKSPACE.resolve()):
        raise ValueError(f"path is outside the workspace: {path}")
    return real


def _read_json(path):
    return json.loads(resolve_in_workspace(path).read_text(encoding="utf-8"))


def _failed_read(error):
    reason = "file not found" if isinstance(error, FileNotFoundError) else str(error)
    return [{"check": "read", "ok": False, "slide_id": None, "detail": reason}]


def _check(outline):
    return check_outline(outline, _read_json("/brief.json"), _read_json("/sources.json"), _read_json("/data/catalog.json"))


@tool
def validate_outline(spec_path: str) -> dict:
    """Check an outline JSON file against the schema, the brief and the slide limits, without building a deck.

    Returns {"status": "passed" | "failed" | "error", "checks": [...]}. Fix each check with ok false.
    """
    try:
        outline = _read_json(spec_path)
    except (OSError, ValueError) as error:  # JSONDecodeError is a ValueError
        return {"status": "error", "checks": _failed_read(error)}
    checks = _check(outline)
    return {"status": "passed" if all(c["ok"] for c in checks) else "failed", "checks": checks}


@tool
def replace_slides(spec_path: str, slides: list[dict]) -> dict:
    """Replace whole slides in a draft outline, matched by id, and check the outline again.

    Pass every corrected slide in one call, each as a complete slide object. Returns the same result as
    validate_outline. Nothing is written if a slide id is not in the draft exactly once.
    """
    try:
        path = resolve_in_workspace(spec_path)
        if not path.is_relative_to(resolve_in_workspace("/drafts")):
            raise ValueError("only files in /drafts/ can be changed")
        outline = _read_json(spec_path)
        ids = [s.get("id") for s in outline["slides"]]
        for slide in slides:
            if ids.count(slide.get("id")) != 1:
                raise ValueError(f"slide id must appear exactly once in the draft: {slide.get('id')}")
            outline["slides"][ids.index(slide["id"])] = slide
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        return {"status": "error", "checks": _failed_read(error)}
    path.write_text(json.dumps(outline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return validate_outline.invoke({"spec_path": spec_path})


def build_version(spec_path: str, output_name: str, run_id: str) -> dict:
    """Validate a spec, build one deck from it, save once, then reopen and check the file.

    Each version gets its own folder, /output/<run_id>/<version>/, with the deck, the spec it was
    built from and the report. An existing version is never overwritten.
    """
    result = {"status": "error", "path": None, "slide_count": 0, "checks": []}
    try:
        if not re.fullmatch(r"[A-Za-z0-9_-]+\.pptx", output_name):
            raise ValueError(f"output_name must be a plain file name such as deck_v1.pptx: {output_name}")
        if not re.fullmatch(r"[A-Za-z0-9_-]+", run_id):
            raise ValueError(f"invalid run id: {run_id}")
        folder = resolve_in_workspace(f"/output/{run_id}/{Path(output_name).stem}")
        outline = _read_json(spec_path)
        folder.mkdir(parents=True)
    except FileExistsError:
        result["checks"] = _failed_read(ValueError(f"{output_name} already exists, use the next version name"))
        return result
    except (OSError, ValueError) as error:
        result["checks"] = _failed_read(error)
        return result

    (folder / "outline.json").write_text(json.dumps(outline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    result["checks"] = _check(outline)
    if all(c["ok"] for c in result["checks"]):
        sources = _read_json("/sources.json")
        prs = deck_kit.new_presentation()
        for slide in outline["slides"]:
            deck_kit.add_slide(prs, slide, sources)
        prs.save(folder / output_name)
        result["slide_count"], file_checks = check_deck(folder / output_name, outline, sources)
        result["checks"] += file_checks
        result["path"] = f"/output/{run_id}/{folder.name}/{output_name}"
    result["status"] = "passed" if all(c["ok"] for c in result["checks"]) else "failed"
    (folder / "report.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return result


def make_build_deck(run_id: str):
    """Return the build_deck tool for one agent run. The tool itself enforces the build limit."""
    builds = 0

    @tool
    def build_deck(spec_path: str, output_name: str) -> dict:
        """Build one complete deck from a validated JSON spec.

        output_name is a file name only, such as deck_v1.pptx, and must be new for every build.
        Returns status, path, slide_count, checks and rounds_left. The deck is not built if the spec fails validation.
        """
        nonlocal builds
        if builds >= MAX_BUILDS:
            detail = f"build limit reached ({MAX_BUILDS}), stop and report the remaining problems"
            return {"status": "error", "path": None, "slide_count": 0, "rounds_left": 0,
                    "checks": [{"check": "build_limit", "ok": False, "slide_id": None, "detail": detail}]}
        builds += 1
        return {**build_version(spec_path, output_name, run_id), "rounds_left": MAX_BUILDS - builds}

    return build_deck
