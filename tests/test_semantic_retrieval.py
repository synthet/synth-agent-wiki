from __future__ import annotations

import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from conftest import ingest_and_request, proposal

from llmwiki import service as service_module
from llmwiki.config import WikiConfig, load_dotenv
from llmwiki.errors import LLMWikiError
from llmwiki.service import WikiService

KEY = "WIKI_TEST_KEY"


def _set_retrieval(root: Path, **values) -> None:
    config_path = root / ".llmwiki" / "config.yaml"
    config = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    config["retrieval"] = values
    config_path.write_text(yaml.safe_dump(config, sort_keys=True), encoding="utf-8")


def _enable_heuristic_retrieval(root: Path) -> None:
    _set_retrieval(
        root,
        semantic="heuristic",
        candidate_pool_multiplier=5,
        citation_support_threshold=0.55,
        lexical_blend=0.1,
    )


@pytest.fixture
def clean_key():
    """No value of the key before the test, and none left after it."""
    os.environ.pop(KEY, None)
    yield
    os.environ.pop(KEY, None)


@pytest.fixture
def typesafe(wiki, monkeypatch, clean_key):
    """A wiki with one claim, a stand-in for the TypeSafe SDK, and a function that asks and returns the keys it used."""
    root, service = wiki
    _, _, request, leaf = ingest_and_request(root, service)
    claim = service.compile_apply(proposal(request, leaf))["claim_revision_ids"][0]
    service.review(claim, "approve", reviewer="R", note="Checked")
    _set_retrieval(root, semantic="typesafe", api_key_env=KEY)
    used: list[str] = []

    class FakeClient:
        def __init__(self, api_key: str, timeout: float) -> None:
            used.append(api_key)

        def __enter__(self):
            return self

        def __exit__(self, *_exc) -> None:
            return None

        def system_one(self, state, questions):
            return SimpleNamespace(nouls={name: SimpleNamespace(noul=1.0) for name in questions})

    sdk = SimpleNamespace(Noul=lambda instructions: instructions, TypeSafeClient=FakeClient)
    monkeypatch.setitem(sys.modules, "typesafe_sdk", sdk)

    def keys(service: WikiService) -> set[str]:
        used.clear()
        assert service.ask("faces")["answer"]
        return set(used)

    return root, root / ".env", keys


def test_a_running_service_follows_its_dotenv_file(typesafe):
    root, dotenv, keys = typesafe
    dotenv.write_text(f"{KEY}=old\n", encoding="utf-8")
    service = WikiService(root)
    assert keys(service) == {"old"}
    dotenv.write_text(f"{KEY}=new\n", encoding="utf-8")
    assert keys(service) == {"new"}
    # A key that is withdrawn with its line, then with the whole file.
    for withdraw in (lambda: dotenv.write_text("OTHER_LINE\n", encoding="utf-8"), dotenv.unlink):
        withdraw()
        with pytest.raises(LLMWikiError) as refused:
            keys(service)
        assert refused.value.code == "missing_typesafe_credential"
        dotenv.write_text(f"{KEY}=back\n", encoding="utf-8")
        assert keys(service) == {"back"}


def test_a_value_of_the_process_is_never_replaced_or_removed(typesafe, monkeypatch):
    root, dotenv, keys = typesafe
    # The same value first: it still belongs to the process.
    monkeypatch.setenv(KEY, "process")
    dotenv.write_text(f"{KEY}=process\n", encoding="utf-8")
    service = WikiService(root)
    for text in (f"{KEY}=process\n", f"{KEY}=file\n", ""):
        dotenv.write_text(text, encoding="utf-8")
        assert keys(service) == {"process"}
    dotenv.unlink()
    assert keys(service) == {"process"}


def test_a_dotenv_file_that_cannot_be_read_keeps_its_last_values(typesafe, monkeypatch, caplog):
    root, dotenv, keys = typesafe
    dotenv.write_text(f"{KEY}=last\n", encoding="utf-8")
    service = WikiService(root)
    assert keys(service) == {"last"}
    dotenv.write_bytes(f"{KEY}=".encode() + b"\xff\xfe\n")
    assert keys(service) == {"last"}
    assert "UnicodeDecodeError" in caplog.text
    dotenv.write_text(f"{KEY}=next\n", encoding="utf-8")

    def locked(self, *_args, **_kwargs):
        raise PermissionError(self)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "read_text", locked)
        assert keys(service) == {"last"}
    assert keys(service) == {"next"}
    assert KEY not in caplog.text and str(root) not in caplog.text


@pytest.mark.parametrize("semantic", ["off", "heuristic"])
def test_the_dotenv_file_is_read_again_only_for_a_credential(wiki, monkeypatch, semantic: str):
    root, _ = wiki
    _set_retrieval(root, semantic=semantic)
    service = WikiService(root)
    monkeypatch.setattr(service_module, "load_dotenv", lambda _path: pytest.fail("the file was read"))
    service.search("faces")
    service.ask("faces")


def test_the_first_line_of_a_double_key_wins_and_no_other_value_shows(tmp_path: Path, monkeypatch, clean_key):
    seen: list[str] = []
    kind = type(os.environ)
    original = kind.__setitem__

    def record(self, key, value):
        if key == KEY:
            seen.append(value)
        original(self, key, value)

    monkeypatch.setattr(kind, "__setitem__", record)
    path = tmp_path / ".env"
    for first in ("one", "two", "two"):
        path.write_text(f"{KEY}={first}\nexport {KEY}=second\n", encoding="utf-8")
        load_dotenv(path)
        assert os.environ[KEY] == first
    assert seen == ["one", "two"]


def test_a_mark_at_the_start_of_the_file_does_not_hide_the_first_key(tmp_path: Path, clean_key):
    path = tmp_path / ".env"
    for encoding in ("utf-8", "utf-8-sig"):
        path.write_text(f"{KEY}=value\n", encoding=encoding)
        load_dotenv(path)
        assert os.environ[KEY] == "value"


def test_a_dotenv_file_does_not_remove_what_another_one_set(tmp_path: Path, clean_key):
    first, second = tmp_path / "first.env", tmp_path / "second.env"
    first.write_text(f"{KEY}=first\n", encoding="utf-8")
    second.write_text(f"{KEY}=second\n", encoding="utf-8")
    assert load_dotenv(first) == 1
    assert load_dotenv(second) == 0
    second.write_text("", encoding="utf-8")
    assert load_dotenv(second) == 0
    assert os.environ[KEY] == "first"


def test_load_dotenv_sets_missing_jev_token(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("JEV_TOKEN", raising=False)
    env_path = tmp_path / ".env"
    env_path.write_text('JEV_TOKEN="unit-test-placeholder"\n', encoding="utf-8")

    assert load_dotenv(env_path) == 1
    assert os.environ.get("JEV_TOKEN") == "unit-test-placeholder"
    assert load_dotenv(env_path) == 0


def test_config_defaults_to_jev_token_env_name(tmp_path: Path):
    WikiService.init(tmp_path)
    config = WikiConfig.load(tmp_path)
    assert config.retrieval.api_key_env == "JEV_TOKEN"


def test_heuristic_rerank_prefers_semantically_aligned_claim(wiki):
    root, _service = wiki
    _enable_heuristic_retrieval(root)
    service = WikiService(root)
    source = root / "animals.md"
    source.write_text(
        "# Animals\n\nRavens remember human faces.\n\nQuokkas are small marsupials.\n",
        encoding="utf-8",
    )
    ingestion = service.ingest_file(source)
    request = service.compile_export([ingestion["revision_id"]])
    raven_leaf = next(node for node in request["evidence_bundle"] if "Ravens" in node["text"])
    quokka_leaf = next(node for node in request["evidence_bundle"] if "Quokkas" in node["text"])
    combined = {
        "version": 1,
        "run_id": request["run_id"],
        "state_version": request["state_version"],
        "claims": [
            {
                "entity": {"name": "Raven"},
                "text": "Ravens remember human faces.",
                "evidence": [
                    {
                        "source_revision_id": raven_leaf["source_revision_id"],
                        "locator": raven_leaf["locator"],
                        "quote": raven_leaf["text"],
                    }
                ],
                "contradicts_claim_revision_ids": [],
            },
            {
                "entity": {"name": "Quokka"},
                "text": "Quokkas are small marsupials.",
                "evidence": [
                    {
                        "source_revision_id": quokka_leaf["source_revision_id"],
                        "locator": quokka_leaf["locator"],
                        "quote": quokka_leaf["text"],
                    }
                ],
                "contradicts_claim_revision_ids": [],
            },
        ],
    }
    raven, quokka = service.compile_apply(combined)["claim_revision_ids"]
    service.review(raven, "approve", reviewer="R", note="Checked")
    service.review(quokka, "approve", reviewer="R", note="Checked")
    service.rebuild_index()

    result = service.search("quokka marsupial", limit=1)

    assert result["semantic_backend"] == "heuristic"
    assert result["results"][0]["text"] == "Quokkas are small marsupials."
    assert result["trace"]["method"].startswith("lexical+semantic-rerank")


def test_ask_filters_unsupported_citations_with_heuristic(wiki):
    root, _service = wiki
    _enable_heuristic_retrieval(root)
    service = WikiService(root)
    _, _, request, leaf = ingest_and_request(root, service)
    claim = service.compile_apply(
        proposal(request, leaf, text="Elephants can fly long distances without rest."),
    )["claim_revision_ids"][0]
    service.review(claim, "approve", reviewer="R", note="Checked")
    service.rebuild_index()

    answer = service.ask("elephants fly")

    assert answer["semantic_backend"] == "heuristic"
    assert answer["insufficient"] is True
    assert "citation support" in answer["reason"].casefold()


def test_semantic_off_preserves_legacy_search_trace(wiki):
    root, service = wiki
    _, _, request, leaf = ingest_and_request(root, service)
    claim = service.compile_apply(proposal(request, leaf))["claim_revision_ids"][0]
    service.review(claim, "approve", reviewer="R", note="Checked")

    result = service.search("faces")

    assert result["semantic_backend"] == "off"
    assert result["trace"]["method"] == "lexical"
    assert result["results"]
