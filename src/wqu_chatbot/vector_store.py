from functools import lru_cache

from openai import OpenAI
from qdrant_client import QdrantClient, models

from .config import get_settings
from .models import SourceChunk
from .retrieval import BM25Index, reciprocal_rank_fusion


@lru_cache
def get_embedder():
    settings = get_settings()
    if settings.embedding_provider == "openai":
        client = OpenAI(api_key=settings.openai_api_key, timeout=30, max_retries=1)

        def embed_openai(texts: list[str]) -> list[list[float]]:
            response = client.embeddings.create(model=settings.embedding_model, input=texts)
            rows = sorted(response.data, key=lambda row: row.index)
            if [row.index for row in rows] != list(range(len(texts))):
                raise RuntimeError("Unexpected embedding response indices")
            return [row.embedding for row in rows]

        return embed_openai

    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise RuntimeError("Install local embeddings with pip install -e '.[local]'") from exc

    model = SentenceTransformer(
        settings.embedding_model, device=settings.embedding_device, token=settings.hf_token
    )

    def embed_local(texts: list[str]) -> list[list[float]]:
        return model.encode(texts, normalize_embeddings=True, show_progress_bar=False).tolist()

    return embed_local


class VectorStore:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._embed = get_embedder()
        self.client = (
            QdrantClient(path=self.settings.qdrant_local_path)
            if self.settings.qdrant_local_path
            else QdrantClient(url=self.settings.qdrant_url)
        )
        self.keyword_index: BM25Index | None = None

    def ensure_collection(self, dimension: int | None = None) -> None:
        if self.client.collection_exists(self.settings.index_collection):
            return
        if dimension is None:
            raise RuntimeError(
                f"Missing collection {self.settings.index_collection}. "
                "Run python -m wqu_chatbot.reindex_help first."
            )
        self.client.create_collection(
            collection_name=self.settings.index_collection,
            vectors_config=models.VectorParams(size=dimension, distance=models.Distance.COSINE),
        )

    def upsert(self, chunks: list[SourceChunk], batch_size: int = 64) -> None:
        for start in range(0, len(chunks), batch_size):
            batch = chunks[start : start + batch_size]
            vectors = self._embed([self._document_for_embedding(chunk) for chunk in batch])
            if start == 0:
                self.ensure_collection(len(vectors[0]))
            points = [
                models.PointStruct(id=chunk.id, vector=vector, payload=chunk.model_dump())
                for chunk, vector in zip(batch, vectors, strict=True)
            ]
            self.client.upsert(self.settings.index_collection, points=points, wait=True)
        self.keyword_index = None

    def reset(self) -> None:
        """Delete the configured collection so the next upsert is a complete replacement."""
        if self.client.collection_exists(self.settings.index_collection):
            self.client.delete_collection(self.settings.index_collection)
        self.keyword_index = None

    def search(self, query: str, limit: int | None = None) -> list[tuple[SourceChunk, float]]:
        self.ensure_collection()
        results = self.client.query_points(
            collection_name=self.settings.index_collection,
            query=self._embed([query])[0],
            limit=limit or self.settings.top_k,
            with_payload=True,
        ).points
        return [(SourceChunk.model_validate(hit.payload), hit.score) for hit in results]

    def search_hybrid(
        self, query: str, limit: int | None = None
    ) -> list[tuple[SourceChunk, float]]:
        """Fuse eligible dense and BM25 rankings with reciprocal rank fusion."""
        dense = self.search(query, limit=self.settings.hybrid_dense_candidates)
        keyword = self.keyword_search(query, limit=self.settings.hybrid_keyword_candidates)
        eligible_dense = [
            chunk for chunk, score in dense if score >= self.settings.min_retrieval_score
        ]
        eligible_keyword = [
            result.chunk
            for result in keyword
            if result.score >= self.settings.hybrid_min_keyword_score
        ]
        fused = reciprocal_rank_fusion(
            eligible_dense,
            eligible_keyword,
            self.settings.hybrid_rrf_rank_constant,
        )
        return fused[: limit or self.settings.top_k]

    def keyword_search(self, query: str, limit: int) -> list:
        if self.keyword_index is None:
            self.keyword_index = BM25Index(
                [(chunk, self._document_for_embedding(chunk)) for chunk in self._all_chunks()]
            )
        return self.keyword_index.search(query, limit)

    def _all_chunks(self) -> list[SourceChunk]:
        self.ensure_collection()
        chunks: list[SourceChunk] = []
        offset = None
        while True:
            points, offset = self.client.scroll(
                collection_name=self.settings.index_collection,
                limit=256,
                offset=offset,
                with_payload=True,
                with_vectors=False,
            )
            chunks.extend(SourceChunk.model_validate(point.payload) for point in points)
            if offset is None:
                return chunks

    @staticmethod
    def _document_for_embedding(chunk: SourceChunk) -> str:
        parts = [f"Title: {chunk.title}"]
        if chunk.category:
            parts.append(f"Category: {chunk.category}")
        if chunk.course:
            parts.append(f"Course: {chunk.course}")
        if chunk.chapter:
            parts.append(f"Chapter: {chunk.chapter}")
        parts.append(chunk.text)
        return "\n".join(parts)
