# Private Search Engine (BM25)

Custom inverted-index search engine built with Python, FastAPI, and SQLite-backed postings with Okapi BM25 ranking.

## Core Features
1. Custom tokenizer, stopword filter, and suffix stemmer
2. SQLite-backed inverted index & postings table
3. Okapi BM25 scoring (`k1=1.5`, `b=0.75`) with length normalization
4. Document ingestion API & interactive search UI
5. Automated `pytest` unit & API integration tests

## Standout Features (Interviewer Differentiators)
1. **Explainable Ranking (`?explain=true`)**: Returns per-term TF, IDF, and BM25 score contribution per result.
2. **Fuzzy Typo Tolerance (Levenshtein-1) + Phrase Proximity Boost**: Matches minor typos and boosts documents where query terms appear consecutively.
3. **p95 Query Latency Telemetry**: Persists per-query latency in SQLite and exposes p95 latency via `/api/stats`.

## Quickstart
```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
pytest -q
```
