from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from llmwiki import download_ingest
from llmwiki.download_ingest import (
    collect_download_files,
    consume_download_markdown,
    consume_download_pipeline,
)
from llmwiki.service import WikiService

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def _load_script(name: str, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("PYTHONUTF8", "1")  # consume_downloads.py sets it on import
    monkeypatch.setattr(sys, "path", list(sys.path))
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def mixed_downloads(tmp_path: Path) -> Path:
    """A Downloads folder with two personal documents and one ordinary note (all invented)."""
    WikiService.init(tmp_path)
    downloads = tmp_path / "Downloads"
    downloads.mkdir()
    for name in ("Example_Tax_Return.md", "example-passport-scan.txt", "ordinary-notes.md"):
        (downloads / name).write_text(f"# Example\n\nInvented text for {name}.\n", encoding="utf-8")
    return downloads


PROTECTED = ["Example_Tax_Return.md", "example-passport-scan.txt"]


def test_collect_download_files_multi_extension(tmp_path: Path):
    downloads = tmp_path / "Downloads"
    downloads.mkdir()
    (downloads / "doc1.md").write_text("# Doc 1\nContent 1\n", encoding="utf-8")
    (downloads / "spec.txt").write_text("Spec content\n", encoding="utf-8")
    (downloads / "ignore.bin").write_bytes(b"\x00\x01\x02")

    files = collect_download_files([downloads], extensions=(".md", ".txt"))
    names = {f.name for f in files}
    assert names == {"doc1.md", "spec.txt"}


def test_consume_download_pipeline_end_to_end(tmp_path: Path):
    WikiService.init(tmp_path)
    downloads = tmp_path / "Downloads"
    downloads.mkdir()

    doc = downloads / "research_report.md"
    doc.write_text(
        "# Research on Local Neural Models\n\n"
        "Local neural models execute on edge GPUs for latency-critical analysis.\n",
        encoding="utf-8",
    )

    config_path = tmp_path / ".llmwiki" / "config.yaml"
    text = config_path.read_text(encoding="utf-8")
    if "allowed_roots" not in text:
        config_path.write_text(
            text + '\nallowed_roots:\n  - "."\n',
            encoding="utf-8",
        )

    # 1. Dry run
    dry_res = consume_download_pipeline(
        tmp_path,
        directories=[downloads],
        run=False,
    )
    assert dry_res["file_count"] == 1
    assert dry_res["ingestable_count"] == 1
    assert doc.exists()

    # 2. Run with compile, render, and cleanup
    run_res = consume_download_pipeline(
        tmp_path,
        directories=[downloads],
        run=True,
        auto_compile=True,
        render=True,
        cleanup=True,
    )
    assert run_res["ingested"] == 1
    assert run_res["failed"] == 0
    assert run_res["compiled_claims"] >= 1
    assert run_res["rendered_pages"] >= 1
    assert run_res["cleaned_files"] == 1
    assert not doc.exists()

    # 3. Verify in store
    service = WikiService(tmp_path)
    stats = service.stats()
    assert stats["sources"] == 1
    assert stats["claims"] >= 1
    assert (tmp_path / "wiki" / "pages").exists()


@pytest.mark.parametrize("recursive", [False, True])
def test_run_with_cleanup_leaves_sensitive_files_alone(tmp_path: Path, mixed_downloads: Path, recursive: bool):
    before = {name: (mixed_downloads / name).read_bytes() for name in PROTECTED}

    result = consume_download_pipeline(
        tmp_path,
        directories=[mixed_downloads],
        recursive=recursive,
        run=True,
        auto_compile=True,
        render=True,
        cleanup=True,
    )

    # The ordinary note is gone, so cleanup did run; the personal files are unchanged.
    left = {p.name: p.read_bytes() for p in mixed_downloads.iterdir()}
    assert left == before
    assert WikiService(tmp_path).stats()["sources"] == 1
    assert [Path(row["path"]).name for row in result["results"]] == ["ordinary-notes.md"]
    assert (result["ingested"], result["failed"], result["cleaned_files"]) == (1, 0, 1)
    assert sorted(Path(p).name for p in result["protected"]) == PROTECTED


@pytest.mark.parametrize("target_in_folder", [False, True])
def test_link_with_a_sensitive_name_protects_its_target(tmp_path: Path, target_in_folder: bool):
    WikiService.init(tmp_path)
    downloads = tmp_path / "Downloads"
    downloads.mkdir()
    target = (downloads if target_in_folder else tmp_path) / "plain.md"
    target.write_text("# Example\n\nInvented text behind a link.\n", encoding="utf-8")
    link = downloads / "example-tax-return.md"
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip("symlinks unavailable")

    result = consume_download_pipeline(tmp_path, directories=[downloads], run=True, cleanup=True)

    assert target.exists() and link.is_symlink()
    assert WikiService(tmp_path).stats()["sources"] == 0
    assert [Path(p).name for p in result["protected"]] == ["example-tax-return.md"]


def test_dry_run_lists_sensitive_files_as_protected(tmp_path: Path, mixed_downloads: Path):
    result = consume_download_pipeline(tmp_path, directories=[mixed_downloads])

    reasons = {Path(row["path"]).name: (row["ingestable"], row["reason"]) for row in result["plan"]}
    assert reasons == {
        "Example_Tax_Return.md": (False, "protected_sensitive"),
        "example-passport-scan.txt": (False, "protected_sensitive"),
        "ordinary-notes.md": (True, None),
    }
    assert result["ingestable_count"] == 1
    assert sorted(Path(p).name for p in result["protected"]) == PROTECTED


def test_markdown_helper_skips_sensitive_files(tmp_path: Path, mixed_downloads: Path):
    result = consume_download_markdown(tmp_path, directories=[mixed_downloads], run=True)

    assert WikiService(tmp_path).stats()["sources"] == 1
    assert [Path(p).name for p in result["protected"]] == ["Example_Tax_Return.md"]


def test_direct_ingest_of_a_sensitive_file_is_refused(tmp_path: Path, mixed_downloads: Path):
    rows = download_ingest.ingest_planned_paths(WikiService(tmp_path), [mixed_downloads / PROTECTED[0]])

    assert [row["ok"] for row in rows] == [False]
    assert WikiService(tmp_path).stats()["sources"] == 0


@pytest.mark.parametrize("script", ["wiki_ingest_pipeline", "consume_download_markdown"])
@pytest.mark.parametrize("run", [False, True])
def test_scripts_report_protected_files(
    tmp_path: Path,
    mixed_downloads: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    script: str,
    run: bool,
):
    module = _load_script(script, monkeypatch)
    argv = ["--root", str(tmp_path), "--dir", str(mixed_downloads), *(["--run"] if run else [])]

    assert module.main(argv) == 0
    out = capsys.readouterr().out
    assert "[PROTECTED]" in out and PROTECTED[0] in out
    assert module.main([*argv, "--json"]) == 0
    assert PROTECTED[0] in {Path(p).name for p in json.loads(capsys.readouterr().out)["protected"]}


def test_downloads_script_uses_the_shared_filter(monkeypatch: pytest.MonkeyPatch):
    assert _load_script("consume_downloads", monkeypatch).is_sensitive is download_ingest.is_sensitive
