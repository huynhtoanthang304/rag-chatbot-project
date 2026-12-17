"""Disposable localhost-only UI test fixture with measured benchmark traces."""
import json
import os
import tempfile
from pathlib import Path

import uvicorn
from config.settings import ROOT
from core.telemetry import Store

if __name__=="__main__":
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)/"ui.sqlite3"
        db = Store(path)
        for file in sorted((ROOT/"experiments"/"monitoring").glob("new-??.json")):
            for trace in json.loads(file.read_text(encoding="utf8")):
                db.append(trace)
        os.environ.update(FINMATE_TRACE_DB=str(path),FINMATE_MODEL="",FINMATE_SEMANTIC="0",
                          FINMATE_SEARCH="bm25", FINMATE_MONITOR_KEY="",FINMATE_CAPTURE_TEXT="0")
        uvicorn.run("api.main:app",host="127.0.0.1",port=18126)
