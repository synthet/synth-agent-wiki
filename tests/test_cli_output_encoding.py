from __future__ import annotations

import io
import json
import sys
from pathlib import Path

from llmwiki.cli import main


def test_json_output_survives_non_utf8_stdout(tmp_path: Path, monkeypatch):
    # Windows pipes default to cp1252; Cyrillic and arrows are not encodable there.
    root = tmp_path / "вики→store"
    out_buffer, err_buffer = io.BytesIO(), io.BytesIO()
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(out_buffer, encoding="cp1252"))
    monkeypatch.setattr(sys, "stderr", io.TextIOWrapper(err_buffer, encoding="cp1252"))

    code = main(["init", "--root", str(root), "--json"])
    sys.stdout.flush()
    sys.stderr.flush()

    assert code == 0, err_buffer.getvalue()
    payload = json.loads(out_buffer.getvalue().decode("cp1252"))
    assert payload["ok"] is True
    assert "вики→store" in json.dumps(payload, ensure_ascii=False)
