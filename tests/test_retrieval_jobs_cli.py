from __future__ import annotations

import json
import sqlite3
import tracemalloc
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from conftest import ingest_and_request, proposal

from llmwiki import service as service_module
from llmwiki.cli import main
from llmwiki.errors import LLMWikiError
from llmwiki.service import MAX_QUERY_CHARS, MAX_QUERY_WORDS, WORD_RE, WikiService


@pytest.fixture
def node_search_backend_results(wiki, monkeypatch):
    root, service = wiki
    source = root / "node-search.md"
    source.write_text(
        "# Retrieval\n\n"
        "This deliberately long opening keeps the distinctive query beyond the generated "
        "paragraph heading while the immutable body contains quokka.\n",
        encoding="utf-8",
    )
    service.ingest_file(source)
    if service.rebuild_index()["backend"] != "sqlite-fts5":
        pytest.skip("SQLite FTS5 is unavailable")

    fts = service.search("quokka", include_nodes=True)
    monkeypatch.setattr(service, "_ensure_index", lambda con: "python-lexical")
    fallback = service.search("quokka", include_nodes=True)
    return fts, fallback


def test_tree_is_deterministic_bounded_and_revision_isolated(wiki):
    root, service = wiki
    source = root / "source.md"
    source.write_text("# One\n\nFirst fact.\n\n## Two\n\nSecond fact.\n", encoding="utf-8")
    first = service.ingest_file(source)
    nodes_first = service.list_nodes(first["revision_id"], limit=100)["items"]
    service.rebuild_index()
    nodes_again = service.list_nodes(first["revision_id"], limit=100)["items"]
    assert nodes_first == nodes_again
    assert all(node["token_estimate"] > 0 for node in nodes_first)
    source.write_text("# One\n\nChanged fact.\n", encoding="utf-8")
    second = service.ingest_file(source)
    assert service.list_nodes(first["revision_id"], limit=100)["items"] == nodes_first
    assert service.list_nodes(second["revision_id"], limit=100)["items"] != nodes_first
    result = service.search("Changed", include_nodes=True)
    assert result["backend"] in {"sqlite-fts5", "python-lexical"}
    assert result["trace_id"]
    assert len(result["nodes"]) <= 20


def test_structured_insufficiency_and_review_leakage(wiki):
    root, service = wiki
    _, _, request, leaf = ingest_and_request(root, service)
    service.compile_apply(proposal(request, leaf, text="A private candidate fact."))
    answer = service.ask("private candidate")
    assert answer["insufficient"] is True
    explicit = service.search("private candidate", statuses=["candidate"])
    assert explicit["results"][0]["status"] == "candidate"


def test_lexical_fallback_is_identified(wiki, monkeypatch):
    root, service = wiki
    _, _, request, leaf = ingest_and_request(root, service)
    claim = service.compile_apply(proposal(request, leaf))["claim_revision_ids"][0]
    service.review(claim, "approve", reviewer="R", note="Checked")
    monkeypatch.setattr(service, "_ensure_index", lambda con: "python-lexical")
    result = service.search("faces")
    assert result["backend"] == "python-lexical"
    assert result["results"]


def test_lexical_fallback_searches_resolved_node_content(wiki, monkeypatch):
    root, service = wiki
    source = root / "fallback-node.md"
    source.write_text(
        "# Retrieval\n\n"
        "This deliberately long opening keeps the distinctive query beyond the generated "
        "paragraph heading while the immutable body contains quokka.\n",
        encoding="utf-8",
    )
    ingestion = service.ingest_file(source)
    paragraph = max(
        service.list_nodes(ingestion["revision_id"], limit=100)["items"],
        key=lambda node: node["depth"],
    )
    assert "quokka" not in paragraph["heading"].casefold()
    monkeypatch.setattr(service, "_ensure_index", lambda con: "python-lexical")

    result = service.search("quokka", include_nodes=True)

    assert result["backend"] == "python-lexical"
    assert paragraph["id"] in {node["id"] for node in result["nodes"]}


def test_fts_and_fallback_expose_equivalent_node_matches(node_search_backend_results):
    fts, fallback = node_search_backend_results

    assert {node["id"] for node in fts["nodes"]} == {node["id"] for node in fallback["nodes"]}


def test_repeated_searches_do_not_rebuild_indexes(wiki, monkeypatch):
    root, service = wiki
    _, _, request, leaf = ingest_and_request(root, service)
    claim = service.compile_apply(proposal(request, leaf))["claim_revision_ids"][0]
    service.review(claim, "approve", reviewer="R", note="Checked")

    def unexpected_rebuild(con):
        raise AssertionError("search rebuilt the index")

    monkeypatch.setattr(type(service), "_rebuild_index", staticmethod(unexpected_rebuild))
    assert service.search("faces")["results"]
    assert service.search("faces")["results"]


def test_read_only_search_does_not_change_canonical_or_index_state(wiki):
    root, service = wiki
    _, _, request, leaf = ingest_and_request(root, service)
    claim = service.compile_apply(proposal(request, leaf))["claim_revision_ids"][0]
    service.review(claim, "approve", reviewer="R", note="Checked")
    with service.store.reader() as con:
        before = dict(con.execute("SELECT key, value FROM meta").fetchall())
        traces_before = con.execute("SELECT COUNT(*) FROM retrieval_traces").fetchone()[0]

    observer = sqlite3.connect(service.store.db_path)
    data_version_before = observer.execute("PRAGMA data_version").fetchone()[0]
    result = service.search("faces")

    with service.store.reader() as con:
        assert dict(con.execute("SELECT key, value FROM meta").fetchall()) == before
        assert con.execute("SELECT COUNT(*) FROM retrieval_traces").fetchone()[0] == traces_before
    assert observer.execute("PRAGMA data_version").fetchone()[0] == data_version_before
    observer.close()
    assert result["trace"]["persisted"] is False


def test_concurrent_search_readers_are_supported(wiki):
    root, service = wiki
    _, _, request, leaf = ingest_and_request(root, service)
    claim = service.compile_apply(proposal(request, leaf))["claim_revision_ids"][0]
    service.review(claim, "approve", reviewer="R", note="Checked")

    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(lambda _: service.search("faces"), range(8)))

    assert all(result["results"] for result in results)


def test_explicit_rebuild_restores_out_of_date_index(wiki):
    root, service = wiki
    _, _, request, leaf = ingest_and_request(root, service)
    claim = service.compile_apply(proposal(request, leaf))["claim_revision_ids"][0]
    service.review(claim, "approve", reviewer="R", note="Checked")
    with service.store.transaction() as con:
        con.execute("DELETE FROM claim_fts WHERE id=?", (claim,))
        con.execute("UPDATE meta SET value='-1' WHERE key='search_index_state_version'")

    stale = service.search("faces")
    assert stale["backend"] == "python-lexical"
    rebuilt = service.rebuild_index()

    assert rebuilt["backend"] == "sqlite-fts5"
    assert service.search("faces")["backend"] == "sqlite-fts5"
    assert service.search("faces")["results"]


@pytest.fixture
def long_document(wiki):
    """A wiki with one document of 400 kB and 400 paragraphs, each with some of the words quokka and numbat."""
    root, service = wiki
    words = [f"quokka{' numbat' * (number % 7)} " + "filler " * 140 for number in range(400)]
    source = root / "long.md"
    source.write_text("# Long\n\n" + "\n\n".join(words), encoding="utf-8")
    return service, service.ingest_file(source)["revision_id"]


def _peak(action) -> int:
    tracemalloc.start()
    try:
        action()
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def test_a_search_and_a_rebuild_never_hold_a_document_once_for_each_node(long_document, monkeypatch):
    service, _ = long_document
    # 400 copies of the document would be 160 MB.
    assert _peak(service.rebuild_index) < 10_000_000
    monkeypatch.setattr(service, "_ensure_index", lambda con: "python-lexical")
    assert _peak(lambda: service.search("quokka", include_nodes=True)) < 10_000_000


def test_the_fallback_returns_the_best_nodes_in_order(long_document, monkeypatch):
    service, revision_id = long_document
    monkeypatch.setattr(service, "_ensure_index", lambda con: "python-lexical")
    found = service.search("numbat Quokka numbat", limit=20, include_nodes=True)["nodes"]

    expected = []
    with service.store.reader() as con:
        rows = con.execute("SELECT id FROM document_nodes WHERE source_revision_id=?", (revision_id,)).fetchall()
    for (node_id,) in rows:
        node = service.read_node(node_id)
        count = Counter(WORD_RE.findall(f"{node['heading']} {node['text']}".casefold()))
        expected.append((-(count["numbat"] + count["quokka"]), node_id))
    assert [(-node["score"], node["id"]) for node in found] == sorted(expected)[:40]


def test_a_query_with_too_many_words_is_refused(wiki):
    _, service = wiki
    words = [f"word{number}" for number in range(MAX_QUERY_WORDS)]
    # Repeats do not count.
    service.search(" ".join(words * 4))
    for call in (service.search, service.ask):
        with pytest.raises(LLMWikiError) as refused:
            call(" ".join([*words, "extra"]))
        assert refused.value.code == "query_too_long"
        assert refused.value.details == {"words": MAX_QUERY_WORDS + 1, "limit": MAX_QUERY_WORDS}


def test_a_query_with_too_many_characters_is_refused(wiki):
    _, service = wiki
    # One word for Python, but a thousand for SQLite.
    query = "part_" * (MAX_QUERY_CHARS // 5)
    assert service.search(query)["backend"] == "sqlite-fts5"
    with pytest.raises(LLMWikiError) as refused:
        service.search(query + "_")
    assert refused.value.code == "query_too_long"
    assert refused.value.details == {"characters": MAX_QUERY_CHARS + 1, "limit": MAX_QUERY_CHARS}


@pytest.mark.parametrize("backend", ["sqlite-fts5", "python-lexical"])
def test_a_search_ends_at_its_time_limit(long_document, monkeypatch, backend: str):
    service, _ = long_document
    monkeypatch.setattr(service, "_ensure_index", lambda con: backend)
    # Over already. The clock of Windows is too coarse for a limit of zero.
    monkeypatch.setattr(service_module, "SEARCH_SECONDS", -1.0)
    with pytest.raises(LLMWikiError) as stopped:
        service.search("quokka", include_nodes=True)
    assert stopped.value.code == "search_too_slow"
    monkeypatch.undo()
    assert service.search("quokka", include_nodes=True)["nodes"]


def test_the_time_limit_also_counts_over_many_small_documents(wiki, monkeypatch):
    root, service = wiki
    for number in range(3):
        (root / f"{number}.md").write_text(f"# Quokka {number}\n\nSmall.\n", encoding="utf-8")
        service.ingest_file(root / f"{number}.md")
    monkeypatch.setattr(service, "_ensure_index", lambda con: "python-lexical")
    # SQLite does too little for each of them to notice the time itself.
    monkeypatch.setattr(service_module, "SEARCH_SECONDS", -1.0)
    with pytest.raises(LLMWikiError) as stopped:
        service.search("quokka", include_nodes=True)
    assert stopped.value.code == "search_too_slow"


def test_a_new_entity_and_an_import_keep_the_index_current(wiki, tmp_path: Path):
    root, service = wiki
    ingest_and_request(root, service)
    service.new_entity("Heron", ["Egret"])
    assert service.search("faces")["backend"] == "sqlite-fts5"

    legacy = root / "legacy"
    legacy.mkdir()
    (legacy / "owl.md").write_text("---\ntitle: Owl\nclaims:\n  - Owls hunt at night.\n---\n", encoding="utf-8")
    service.import_markdown(legacy)
    backup = tmp_path / "backup.json"
    service.export_json(backup)
    WikiService.init(tmp_path / "restored")
    restored = WikiService(tmp_path / "restored")
    restored.import_json(backup)
    for wiki_service in (service, restored):
        found = wiki_service.search("owls night faces", statuses=["candidate"], include_nodes=True)
        assert found["backend"] == "sqlite-fts5"
        assert [claim["text"] for claim in found["results"]] == ["Owls hunt at night."]
        assert found["nodes"]


@pytest.mark.parametrize(
    ("message", "imported"),
    [("database or disk is full", False), ("no such module: fts5", True)],
)
def test_an_import_succeeds_without_fts5_but_not_when_its_index_fails(
    wiki, tmp_path: Path, monkeypatch, message: str, imported: bool
):
    root, service = wiki
    ingest_and_request(root, service)
    backup = tmp_path / "backup.json"
    service.export_json(backup)
    WikiService.init(tmp_path / "restored")
    restored = WikiService(tmp_path / "restored")

    def failing(*_args) -> None:
        raise sqlite3.OperationalError(message)

    monkeypatch.setattr(WikiService, "_index_nodes", staticmethod(failing))
    if imported:
        restored.import_json(backup)
        assert restored.search("faces", include_nodes=True)["backend"] == "python-lexical"
    else:
        with pytest.raises(sqlite3.OperationalError):
            restored.import_json(backup)
    assert restored.stats()["sources"] == int(imported)


def test_an_index_that_is_out_of_date_stays_so_until_the_rebuild(wiki):
    root, service = wiki
    ingest_and_request(root, service)
    with service.store.transaction() as con:
        service.store.bump_state(con)
    service.new_entity("Heron")
    (root / "other.md").write_text("# Other\n\nQuokkas smile.\n", encoding="utf-8")
    service.ingest_file(root / "other.md")
    assert service.search("faces")["backend"] == "python-lexical"
    service.rebuild_index()
    assert service.search("faces")["backend"] == "sqlite-fts5"


def test_idempotent_jobs_and_cancel(wiki):
    root, service = wiki
    source = root / "job.txt"
    source.write_text("Job source", encoding="utf-8")
    first = service.submit_job("ingest_file", {"path": str(source)}, idempotency_key="same", wait=False)
    second = service.submit_job("ingest_file", {"path": str(source)}, idempotency_key="same", wait=False)
    assert first["id"] == second["id"]
    cancelled = service.cancel_job(first["id"])
    assert cancelled["status"] == "cancelled"


def test_cli_json_root_anywhere_and_exit_codes(tmp_path: Path, capsys):
    assert main(["init", "--root", str(tmp_path), "--json"]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["ok"] is True
    source = tmp_path / "cli.txt"
    source.write_text("CLI evidence", encoding="utf-8")
    assert main(["ingest", str(source), "--root", str(tmp_path), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["result"]["status"] == "completed"
    assert main(["get", "missing", "--root", str(tmp_path), "--json"]) == 4
    assert json.loads(capsys.readouterr().err)["error"]["code"] == "page_not_found"


def test_no_pageindex_dependency_or_name_in_manifest():
    manifest = Path("pyproject.toml").read_text(encoding="utf-8").casefold()
    lock = Path("uv.lock").read_text(encoding="utf-8").casefold()
    assert "pageindex" not in manifest
    assert "pageindex" not in lock
