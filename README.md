# WQU Support Chatbot

[![Live Demo](https://img.shields.io/badge/Live%20Demo-WQU%20Study%20Companion-168052)](https://wqu-chatbot.nganltp.com/)

Students can ask about admissions, coursework and university policies in their own words. The chatbot uses retrieval-augmented generation (RAG) to answer from the public [WorldQuant University Help Center](https://help.wqu.edu/en/) and link back to the articles it cites.

**Hybrid retrieval found a supporting article for 113 of 120 answerable questions (94.17% Recall@5).** Semantic search alone scored highest at 95.00%.

## How the chatbot works

```mermaid
flowchart LR
    A[Help Center articles] --> B[Overlapping passages]
    B --> C[Qdrant vector search]
    B --> D[BM25 keyword search]
    Q[Student question + recent context] --> C & D
    C & D --> E[Reciprocal Rank Fusion]
    E --> F[Top 5 passages]
    F --> G[Answer with citations or fallback]
```

- **Document chunking.** The [chunker](src/wqu_chatbot/chunking.py) splits articles into passages of up to 1,000 characters with 180 characters of overlap. It prefers paragraph and sentence boundaries to keep related instructions together.
- **Hybrid retrieval.** The [retriever](src/wqu_chatbot/vector_store.py) uses cosine similarity to find paraphrases and BM25 to match exact terms such as course names. Reciprocal Rank Fusion combines the two rankings using each passage’s position in each list.
- **Answer generation.** The [chat pipeline](src/wqu_chatbot/rag.py) uses recent questions to interpret follow-ups and translates the search query into English. It instructs the language model to cite supporting passages and acknowledge when the evidence is insufficient.

## Retrieval benchmark

The November 18, 2026 benchmark used **102 articles and 229 passages**. The [English evaluation set](evaluation/wqu_help_eval.jsonl) contains 24 original questions and 126 synthetic questions based on Help Center articles.

Recall@5 measures how often at least one of the first five passages comes from an expected article. The 30 out-of-scope questions have no expected source, leaving 120 questions for this metric.

| Retrieval method | Matching questions | Recall@5 |
| --- | ---: | ---: |
| BM25 keyword search | 110/120 | 91.67% |
| BGE-M3 semantic search | 114/120 | **95.00%** |
| Hybrid search (BGE-M3 + BM25 + RRF) | 113/120 | 94.17% |

## Key findings

The one-question gap hides three differences. Semantic search alone found the correct articles about saving an unfinished application and how course cancellation affects transcripts. Hybrid search missed both but found the article about the passing score for a course, which semantic search missed.

**Answer accuracy remains an open question.** The benchmark skipped query rewriting and answer generation. Measuring whether the chatbot gives correct answers, cites supporting evidence and declines out-of-scope questions requires a separate review of generated responses.

[Evaluation methodology](evaluation/README.md) · [Setup, API and deployment](docs/setup.md)
