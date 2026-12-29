from pathlib import Path
from unittest.mock import Mock

import pytest
import requests

from deploy.rag import benchmark, fingerprint, guard, validate
from wqu_chatbot.chunking import make_chunks
from wqu_chatbot.help_crawler import HelpCenterCrawler
from wqu_chatbot.local_documents import document_id_for_url
from wqu_chatbot.models import SourceDocument


def doc(i):
    url = f"https://help.wqu.edu/en/articles/{i}-test/"
    return SourceDocument(
        id=document_id_for_url(url), title="Test", url=url, content="Test article." * 4
    )


def test_validate():
    docs = [doc(i) for i in range(100)]
    validate(docs)
    for invalid in [
        docs[:5],
        docs + [docs[0]],
        docs + [doc(101).model_copy(update={"source_type": "lecture"})],
    ]:
        with pytest.raises(ValueError):
            validate(invalid)
    with pytest.raises(ValueError):
        guard(docs, docs[:89])
    with pytest.raises(ValueError):
        guard(docs, [doc(i) for i in range(60, 160)])


def test_hash_includes_metadata():
    c = make_chunks(text="ABC", title="Title", url=doc(1).url, category=None)[0]
    assert fingerprint(c) != fingerprint(c.model_copy(update={"title": "New"}))


def test_quality_gate():
    store = Mock()
    store._embed.side_effect = lambda texts: [[0]] * len(texts)
    store.search_hybrid.return_value = []
    with pytest.raises(ValueError, match="Benchmark failed"):
        benchmark(store, Path("evaluation/wqu_help_eval.jsonl"))
    assert store.search_hybrid.call_count == 150


def test_strict_crawl():
    crawler = HelpCenterCrawler()
    crawler.session.get = Mock(side_effect=requests.Timeout)
    with pytest.raises(requests.Timeout):
        crawler.crawl(strict=True)
