# Private Search Engine (BM25)

> **Custom inverted-index lexical search engine with dual stem+exact indexing, Okapi BM25 ranking, Levenshtein-1 fuzzy typo tolerance, explainable scoring, and p95 latency telemetry.**

---

## Problem Statement
Using `LIKE '%query%'` in SQL ignores term rarity, document length, and word variants, while black-box search APIs hide *why* a document ranked #1. This project implements a transparent, from-scratch search engine backed by SQLite postings.

---

## System Architecture
- **Indexing & Ranking Engine (`app/engine.py`)**: Stopword filtering, suffix stemming, dual stem+exact token indexing, SQLite `postings` table, and Okapi BM25 scorer (`k1=1.5`, `b=0.75`).
- **API Layer (`app/main.py`)**: FastAPI endpoints for indexing, querying with `?explain=true` / `?fuzzy=true`, and p95 latency metrics.
- **Database (SQLite `bm25.db`)**: Stores `documents`, inverted `postings (term, doc_id, tf)`, and `query_metrics`.
- **Frontend (`frontend/index.html`)**: Live document indexer and search UI displaying score breakdowns.

---

## Core Engineering Features
1. **Custom Tokenizer & Suffix Stemmer**: Normalizes case, removes stopwords, and strips common English suffixes (`ing`, `ed`, `ly`, `ies`, `s`).
2. **Persistent Inverted Index**: Stores `(term, doc_id, tf)` postings in SQLite with incremental per-document re-indexing.
3. **Okapi BM25 Ranking**: Balances term frequency saturation (`k1=1.5`) and document length normalization (`b=0.75`) with title weighting (`title` indexed 2x).
4. **Batch & Live Ingestion API**: Add or update documents at runtime without rebuilding the entire corpus.
5. **Automated Test Suite (`tests/test_app.py`)**: Verifies ranking order, explain output, fuzzy matching, and stats.

---

## Standout Features (Why This Outperforms Standard Search Demos)
1. **Dual Stem + Exact Token Indexing (`tokenize`)**
   - Indexes both the stemmed form (`rank`) and the original token (`ranking`) when they differ, enabling accurate stem recall *and* 1-edit fuzzy matching on inflected user typos (`rankng` -> `ranking`).
2. **Explainable Ranking (`?explain=true`)**
   - Returns exact per-term `tf`, `idf`, and BM25 score contributions for every hit so ranking behavior can be audited and tuned transparently.
3. **Levenshtein-1 Fuzzy Tolerance + Phrase Proximity Boost + p95 Telemetry**
   - Automatically matches single-character typos (`edit_distance_1`), applies a `1.25x` boost when multi-word query terms appear consecutively, and tracks p95 query latency in `query_metrics`.

---

## API Endpoints
| Method | Endpoint | Description |
|---|---|---|
| `POST` | `/api/index` | Tokenize and upsert a document into the inverted index |
| `GET` | `/api/search?q=...&explain=true&fuzzy=true` | Rank documents with optional score breakdown & fuzzy matching |
| `GET` | `/api/stats` | Return indexed document count, vocabulary size, and p95 latency (ms) |

---

## Quickstart & Testing
```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
# Open http://127.0.0.1:8000

pytest -q
```

---

## Interview Talking Points
- *"I solved the classic stem-vs-fuzzy mismatch by indexing both the stemmed root and original surface form, allowing Levenshtein-1 typo recovery even when suffixes are stripped."*
- *"Every query supports `?explain=true` to inspect per-term IDF and TF saturation, and logs query latency to compute live p95 metrics."*
