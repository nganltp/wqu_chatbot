"""Compare retrieval methods on the same index; no generation or query rewriting.

Run: python evaluation/compare_retrieval.py
Set QDRANT_LOCAL_PATH to an isolated index snapshot if the application is running.
"""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from wqu_chatbot.evaluate import DEFAULT_DATASET, load_cases
from wqu_chatbot.retrieval import reciprocal_rank_fusion
from wqu_chatbot.vector_store import VectorStore


def main():
    cases = load_cases(DEFAULT_DATASET)
    store = VectorStore()
    settings = store.settings
    chunks = store._all_chunks()
    urls = {chunk.url for chunk in chunks}
    missing = {url for case in cases for url in case.expected_urls} - urls
    if missing:
        raise ValueError(f"Expected URLs missing from index: {sorted(missing)}")
    results = []
    for number, case in enumerate(cases, 1):
        dense = store.search(case.question, limit=max(5, settings.hybrid_dense_candidates))
        keyword = store.keyword_search(
            case.question, limit=max(5, settings.hybrid_keyword_candidates)
        )
        dense_eligible = [
            chunk for chunk, score in dense if score >= settings.min_retrieval_score
        ]
        keyword_eligible = [
            hit.chunk for hit in keyword if hit.score >= settings.hybrid_min_keyword_score
        ]
        hybrid = reciprocal_rank_fusion(
            [c for c, score in dense[:settings.hybrid_dense_candidates]
             if score >= settings.min_retrieval_score],
            [hit.chunk for hit in keyword[:settings.hybrid_keyword_candidates]
             if hit.score >= settings.hybrid_min_keyword_score],
            settings.hybrid_rrf_rank_constant,
        )
        rankings = {
            "hybrid": [chunk for chunk, _ in hybrid[:5]],
            "dense_only": dense_eligible[:5],
            "bm25_only": keyword_eligible[:5],
        }
        # Raw rankings allow checking whether score thresholds affect recall.
        rankings["dense_unfiltered"] = [chunk for chunk, _ in dense[:5]]
        rankings["bm25_unfiltered"] = [hit.chunk for hit in keyword[:5]]
        results.append({
            "id": case.id, "question": case.question, "answerable": case.answerable,
            "expected_urls": case.expected_urls,
            "methods": {
                name: {
                    "hit": bool(set(case.expected_urls) & {c.url for c in ranking})
                    if case.answerable else None,
                    "retrieved": [{"id": c.id, "url": c.url} for c in ranking],
                }
                for name, ranking in rankings.items()
            },
        })
        if number % 10 == 0:
            print(f"Processed {number}/{len(cases)}", flush=True)
    answerable = sum(case.answerable for case in cases)
    summary = {
        name: {
            "hits": sum(r["methods"][name]["hit"] is True for r in results),
            "denominator": answerable,
            "recall_at_5_percent": round(
                sum(r["methods"][name]["hit"] is True for r in results)
                / answerable * 100, 2
            ),
            "misses": [r["id"] for r in results if r["methods"][name]["hit"] is False],
        }
        for name in rankings
    }
    report = {
        "generated_at": datetime.now(UTC).isoformat(),
        "dataset": str(DEFAULT_DATASET),
        "dataset_sha256": hashlib.sha256(DEFAULT_DATASET.read_bytes()).hexdigest(),
        "case_count": len(cases), "answerable_count": answerable,
        "article_count": len(urls), "chunk_count": len(chunks),
        "indexed_urls": sorted(urls),
        "settings": {key: getattr(settings, key) for key in (
            "embedding_provider", "embedding_model", "embedding_device", "min_retrieval_score",
            "hybrid_dense_candidates", "hybrid_keyword_candidates",
            "hybrid_min_keyword_score", "hybrid_rrf_rank_constant",
        )},
        "top_k": 5,
        "metric": "At least one expected article URL among top 5 chunks; answerable cases only",
        "generation_enabled": False, "query_rewriting_enabled": False,
        "summary": summary, "results": results,
    }
    output = Path("data/evaluations") / (
        "retrieval-comparison-" + datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + ".json"
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    store.client.close()
    print(json.dumps({"report": str(output), "summary": summary}, indent=2))


if __name__ == "__main__":
    main()
