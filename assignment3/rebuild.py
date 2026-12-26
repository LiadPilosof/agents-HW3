"""Rebuild and check a deck from an existing outline. No model and no API key.

    python rebuild.py /outline.json            # paths are relative to the workspace folder
    python rebuild.py /outline.json final      # output/final/, the submitted deck; delete the old one first
"""

import sys
from datetime import datetime

from deck_tools import build_version

if __name__ == "__main__":
    spec_path = sys.argv[1] if len(sys.argv) > 1 else "/outline.json"
    run_id = sys.argv[2] if len(sys.argv) > 2 else datetime.now().strftime("local-%Y%m%d-%H%M%S")
    result = build_version(spec_path, "deck.pptx", run_id=run_id)
    for check in result["checks"]:
        print("ok  " if check["ok"] else "FAIL", check["check"], check["slide_id"] or "", check["detail"])
    print(result["status"], result["path"], "slides:", result["slide_count"])
    sys.exit(result["status"] != "passed")
