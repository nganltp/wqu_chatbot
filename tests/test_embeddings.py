import sys
from types import SimpleNamespace
from unittest.mock import Mock
from uuid import uuid4

import pytest

from wqu_chatbot import vector_store
from wqu_chatbot.config import Settings
from wqu_chatbot.models import SourceChunk


@pytest.fixture(autouse=True)
def clean_settings(monkeypatch):
    for name in ("EMBEDDING_PROVIDER", "EMBEDDING_MODEL", "OPENAI_API_KEY", "QDRANT_COLLECTION"):
        monkeypatch.delenv(name, raising=False)
    vector_store.get_embedder.cache_clear()
    yield
    vector_store.get_embedder.cache_clear()


def test_local_defaults(monkeypatch):
    settings = Settings(_env_file=None)
    assert settings.index_collection == "wqu_help"
    monkeypatch.setattr(vector_store, "get_settings", lambda: settings)
    factory = Mock()
    factory.return_value.encode.return_value.tolist.return_value = [[1.0]]
    monkeypatch.setitem(
        sys.modules, "sentence_transformers", SimpleNamespace(SentenceTransformer=factory)
    )
    assert vector_store.get_embedder()(["example"]) == [[1.0]]
    assert factory.call_args.args == ("BAAI/bge-m3",)
    factory.return_value.encode.assert_called_once_with(
        ["example"], normalize_embeddings=True, show_progress_bar=False
    )


def test_openai_requires_key_and_compatible_model():
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        Settings(_env_file=None, embedding_provider="openai")
    with pytest.raises(ValueError, match="EMBEDDING_MODEL"):
        Settings(_env_file=None, embedding_provider="openai", embedding_model="BAAI/bge-m3")


def test_openai_index_search_and_reset(monkeypatch, tmp_path):
    settings = Settings(
        _env_file=None,
        embedding_provider="openai",
        openai_api_key="fake",
        qdrant_local_path=str(tmp_path),
    )
    monkeypatch.setattr(vector_store, "get_settings", lambda: settings)
    monkeypatch.setitem(sys.modules, "sentence_transformers", None)
    api = Mock()
    monkeypatch.setattr(vector_store, "OpenAI", api)
    create = api.return_value.embeddings.create
    first = SimpleNamespace(index=0, embedding=[1.0, 0.0])
    second = SimpleNamespace(index=1, embedding=[0.0, 1.0])
    create.side_effect = [SimpleNamespace(data=[second, first]), SimpleNamespace(data=[first])]
    store = vector_store.VectorStore()
    try:
        store.client.create_collection(
            "wqu_help",
            vectors_config=vector_store.models.VectorParams(
                size=3, distance=vector_store.models.Distance.COSINE
            ),
        )
        with pytest.raises(RuntimeError, match="reindex_help"):
            store.search("query")
        chunks = [
            SourceChunk(
                id=str(uuid4()),
                title="Help",
                text=text,
                url="https://help.wqu.edu/",
                source_type="procedure",
            )
            for text in ("one", "two")
        ]
        store.upsert(chunks)
        assert store.search("query")[0][0] == chunks[0]
        assert create.call_count == 2
        create.assert_called_with(model="text-embedding-3-small", input=["query"])
        assert store.client.collection_exists("wqu_help_openai_text-embedding-3-small")
        store.reset()
        assert not store.client.collection_exists(settings.index_collection)
        assert store.client.collection_exists("wqu_help")
    finally:
        store.client.close()
