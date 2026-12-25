"""Rebuild and check a deck from an existing outline. No model and no API key.

    python rebuild.py /outline.json            # paths are relative to the workspace folder
"""

import sys
from datetime import datetime

from deck_tools import build_version

if __name__ == "__main__":
    spec_path = sys.argv[1] if len(sys.argv) > 1 else "/outline.json"
    result = build_version(spec_path, "deck.pptx", run_id=datetime.now().strftime("local-%Y%m%d-%H%M%S"))
    for check in result["checks"]:
        print("ok  " if check["ok"] else "FAIL", check["check"], check["slide_id"] or "", check["detail"])
    print(result["status"], result["path"], "slides:", result["slide_count"])
    sys.exit(result["status"] != "passed")
