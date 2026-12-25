import json
import re
import sys
from datetime import date
from pathlib import Path

from pptx import Presentation

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import smoke_example
from deck_checks import check_deck


def test_smoke_deck_passes_the_file_checks_and_shows_measured_output(tmp_path):
    path = smoke_example.build_smoke_deck(tmp_path / "smoke.pptx")
    count, report = check_deck(path, smoke_example.smoke_outline(), sources=[])
    assert count == 2
    assert [c for c in report if not c["ok"]] == []
    shapes = {s.name: s for s in Presentation(path).slides[1].shapes}
    assert shapes["Code"].text_frame.text == smoke_example.EXAMPLE_CODE
    assert shapes["Output"].text_frame.text == "4 ['AG101']"


def test_sources_are_complete_and_notes_cite_only_known_ids():
    sources = json.loads((ROOT / "workspace/sources.json").read_text(encoding="utf-8"))
    ids = [s["id"] for s in sources]
    assert len(ids) == len(set(ids))
    for s in sources:
        assert s["title"] and s["type"] and s["url"].startswith("https://")
        date.fromisoformat(s["checked_on"])
    notes = (ROOT / "workspace/references/level_notes.md").read_text(encoding="utf-8")
    cited = {i.strip() for group in re.findall(r"\[([a-z][a-z0-9, -]+)\]", notes) for i in group.split(",")}
    assert cited and cited <= set(ids)


def test_env_example_has_no_key():
    assert "OPENAI_API_KEY=\n" in (ROOT / ".env.example").read_text()
