"""Stream only public Help Center documents. Build an isolated index on EC2."""

import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
from pathlib import Path

from wqu_chatbot.chunking import make_chunks
from wqu_chatbot.local_documents import document_id_for_url, load_documents
from wqu_chatbot.models import SourceDocument

LIMIT = 8 * 1024 * 1024


def validate(docs):
    ids = set()
    for d in docs:
        match = re.fullmatch(r"https://help\.wqu\.edu/en/articles/(\d+)[^?#/]*/", d.url)
        if (
            not match
            or d.source_type != "procedure"
            or d.id != document_id_for_url(d.url)
            or not d.title.strip()
            or len(d.content.strip()) < 30
            or d.url in ids
        ):
            raise ValueError(f"Invalid or duplicate WQU article: {d.id}")
        ids.add(d.url)
    if not 90 <= len(ids) <= 500:
        raise ValueError(f"Unexpected article count: {len(ids)}")


def send(root):
    for f in (root / "metadata").glob("*.json"):
        meta = json.loads(f.read_text())
        if (
            not re.fullmatch("help-[0-9a-f]{64}", f.stem)
            or f.is_symlink()
            or meta["document_id"] != f.stem
            or meta.get("content_id", f.stem) != f.stem
            or (root / "content" / (f.stem + ".md")).is_symlink()
        ):
            raise ValueError("Unexpected snapshot path")
    docs = load_documents(root)
    validate(docs)
    data = json.dumps([d.model_dump() for d in docs]).encode()
    if len(data) > LIMIT:
        raise ValueError("Snapshot too large")
    sys.stdout.buffer.write(data)


def fingerprint(chunk):
    from wqu_chatbot.vector_store import VectorStore

    return hashlib.sha256(VectorStore._document_for_embedding(chunk).encode()).digest()


def guard(old, new):
    if len(new) < 0.9 * len(old) or len(new) > 2 * len(old):
        raise ValueError(f"Unexpected chunk count change: {len(old)} -> {len(new)}")

    def articles(rows):
        return {c.url.split("/")[-2].split("-")[0] for c in rows}

    before = articles(old)
    if len(before - articles(new)) > len(before) * 0.1:
        raise ValueError("More than 10% of existing articles missing")


def snapshot(live, stage, name):
    # Qdrant local mode uses one SQLite store per collection. Do not copy its lock.
    if {p.name for p in (live / "collection").iterdir()} != {name}:
        raise ValueError("Expected a dedicated single-collection index")
    db = Path("collection") / name / "storage.sqlite"
    (stage / db).parent.mkdir(parents=True)
    shutil.copyfile(live / "meta.json", stage / "meta.json")
    with (
        sqlite3.connect(f"file:{live / db}?mode=ro", uri=True) as src,
        sqlite3.connect(stage / db) as dst,
    ):
        src.backup(dst)


def benchmark(store, dataset=None):
    dataset = dataset or Path(__file__).with_name("wqu_help_eval.jsonl")
    cases = [json.loads(line) for line in dataset.read_text().splitlines() if line.strip()]
    queries = [c["question"] for c in cases]
    vectors = store._embed(queries)
    cache = dict(zip(queries, vectors, strict=True))
    store._embed = lambda texts: [cache[t] for t in texts]
    hits = total = empty = 0
    for case in cases:
        rows = store.search_hybrid(case["question"], limit=5)
        if case["answerable"]:
            total += 1
            hits += bool(set(case["expected_urls"]) & {c.url for c, _ in rows})
        else:
            empty += not rows
    print(f"Hybrid Recall@5 {hits}/{total}, empty on unanswerable {empty}/{len(cases) - total}")
    if len(cases) != 150 or total != 120 or hits < 108:
        raise ValueError("Benchmark failed: require 90% Recall@5 on 120 answerable cases")


def build():
    from wqu_chatbot.config import get_settings
    from wqu_chatbot.vector_store import VectorStore

    data = sys.stdin.buffer.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("Snapshot too large")
    docs = [SourceDocument.model_validate(row) for row in json.loads(data)]
    validate(docs)
    chunks = [
        c
        for d in docs
        for c in make_chunks(text=d.content, title=d.title, url=d.url, category=d.category)
    ]
    stage = Path(os.environ["QDRANT_LOCAL_PATH"])
    name = get_settings().index_collection
    if name != "wqu_help_openai_text-embedding-3-small" or stage.name != "qdrant_staging":
        raise ValueError("Wrong target")
    snapshot(stage.parent / "qdrant", stage, name)
    store = VectorStore()
    try:
        old = store._all_chunks()
        guard(old, chunks)
        previous = {c.id: c for c in old}
        changed = [
            c
            for c in chunks
            if c.id not in previous or fingerprint(c) != fingerprint(previous[c.id])
        ]
        deleted = sorted(set(previous) - {c.id for c in chunks})
        print(
            f"{len(docs)} articles, {len(chunks)} chunks, {len(changed)} new/changed, {len(deleted)} removed"
        )
        if deleted:
            store.client.delete(name, points_selector=deleted, wait=True)
        if changed:
            store.upsert(changed)
    finally:
        store.client.close()
    store = VectorStore()
    try:
        if {c.id: c for c in store._all_chunks()} != {c.id: c for c in chunks}:
            raise ValueError("Staged payload mismatch")
        benchmark(store)
    finally:
        store.client.close()
    if changed or deleted:
        (stage / ".changed").touch()


if __name__ == "__main__":
    if sys.argv[1] == "send":
        send(Path(sys.argv[2]))
    elif sys.argv[1] == "build":
        build()
    else:
        raise SystemExit("Use send or build")
