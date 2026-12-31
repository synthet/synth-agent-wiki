from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "ingest_image_scoring_ecosystem.py"


@pytest.fixture
def script(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    spec = importlib.util.spec_from_file_location("ingest_ecosystem_script", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    ecosystems = tmp_path / "docs" / "ecosystems"
    for name in ("INDEX.md", "image-scoring/README.md", "other/README.md", "other/data/INDEX.md"):
        page = ecosystems / name
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text("# Page\n", encoding="utf-8")
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module, "ECOSYSTEMS", ecosystems)
    return module


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        ([], ["INDEX.md", "image-scoring/README.md"]),
        (["--bundle", "other"], ["INDEX.md", "other/README.md", "other/data/INDEX.md"]),
    ],
)
def test_ingests_the_selected_bundle(
    script: ModuleType, monkeypatch: pytest.MonkeyPatch, argv: list[str], expected: list[str]
) -> None:
    ingested: list[str] = []

    def fake_run(command: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        ingested.append(Path(command[2]).relative_to(script.ECOSYSTEMS).as_posix())
        return subprocess.CompletedProcess(command, 0, stdout="{}", stderr="")

    monkeypatch.setattr(script.subprocess, "run", fake_run)

    assert script.main(argv) == 0
    assert sorted(ingested) == sorted(expected)


def test_missing_bundle_fails(script: ModuleType, capsys: pytest.CaptureFixture[str]) -> None:
    assert script.main(["--bundle", "absent"]) == 1
    assert "bundle missing" in capsys.readouterr().err
