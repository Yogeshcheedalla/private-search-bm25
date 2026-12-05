from collections import Counter, defaultdict
import json
import math
import re
import sqlite3
import time
from typing import Any, Dict, List, Tuple

STOPWORDS = {"a", "an", "the", "is", "are", "was", "were", "in", "on", "at", "of", "for", "to", "and", "or", "with"}


def stem(token: str) -> str:
    for suf in ("ingly", "edly", "ing", "ied", "ies", "es", "ed", "ly", "s"):
        if len(token) > len(suf) + 2 and token.endswith(suf):
            return token[: -len(suf)]
    return token


def tokenize(text: str) -> List[str]:
    raw = re.findall(r"[a-z0-9]+", text.lower())
    out = []
    for t in raw:
        if t in STOPWORDS or len(t) <= 1:
            continue
        st = stem(t)
        out.append(st)
        if st != t:
            out.append(t)
    return out


def edit_distance_1(a: str, b: str) -> bool:
    if abs(len(a) - len(b)) > 1:
        return False
    if a == b:
        return True
    i = j = diffs = 0
    while i < len(a) and j < len(b):
        if a[i] == b[j]:
            i += 1
            j += 1
        else:
            diffs += 1
            if diffs > 1:
                return False
            if len(a) > len(b):
                i += 1
            elif len(b) > len(a):
                j += 1
            else:
                i += 1
                j += 1
    if i < len(a) or j < len(b):
        diffs += 1
    return diffs <= 1


class BM25Store:
    def __init__(self, db_path: str, k1: float = 1.5, b: float = 0.75):
        self.db_path = db_path
        self.k1 = k1
        self.b = b
        self._init_db()

    def _init_db(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS documents (
                    doc_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    url TEXT NOT NULL,
                    body TEXT NOT NULL,
                    tokens_json TEXT NOT NULL,
                    length INTEGER NOT NULL
                )"""
            )
            conn.execute(
                """CREATE TABLE IF NOT EXISTS postings (
                    term TEXT NOT NULL,
                    doc_id TEXT NOT NULL,
                    tf INTEGER NOT NULL,
                    PRIMARY KEY (term, doc_id)
                )"""
            )
            conn.execute(
                """CREATE TABLE IF NOT EXISTS query_metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    query TEXT NOT NULL,
                    latency_ms REAL NOT NULL,
                    hits INTEGER NOT NULL,
                    created_at REAL NOT NULL
                )"""
            )

    def index_document(self, doc_id: str, title: str, url: str, body: str) -> Dict[str, Any]:
        toks = tokenize(f"{title} {title} {body}")
        tf_map = Counter(toks)
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("DELETE FROM postings WHERE doc_id = ?", (doc_id,))
            conn.execute(
                "INSERT OR REPLACE INTO documents (doc_id, title, url, body, tokens_json, length) VALUES (?,?,?,?,?,?)",
                (doc_id, title, url, body, json.dumps(toks), len(toks)),
            )
            conn.executemany(
                "INSERT INTO postings (term, doc_id, tf) VALUES (?,?,?)",
                [(t, doc_id, tf) for t, tf in tf_map.items()],
            )
        return {"doc_id": doc_id, "indexed_terms": len(tf_map), "length": len(toks)}

    def search(self, query: str, top_k: int = 5, explain: bool = False, fuzzy: bool = True) -> Dict[str, Any]:
        t0 = time.perf_counter()
        q_terms = tokenize(query)
        with sqlite3.connect(self.db_path) as conn:
            docs = conn.execute("SELECT doc_id, title, url, body, tokens_json, length FROM documents").fetchall()
            N = len(docs)
            if N == 0 or not q_terms:
                return {"results": [], "latency_ms": 0.0, "query_terms": q_terms}

            doc_map = {r[0]: {"title": r[1], "url": r[2], "body": r[3], "tokens": json.loads(r[4]), "length": r[5]} for r in docs}
            avgdl = sum(d["length"] for d in doc_map.values()) / max(1, N)

            vocab = [r[0] for r in conn.execute("SELECT DISTINCT term FROM postings").fetchall()]
            scores: Dict[str, float] = defaultdict(float)
            breakdowns: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

            for qt in q_terms:
                matched_terms = [qt]
                if fuzzy:
                    matched_terms = [v for v in vocab if v == qt or (len(qt) >= 4 and edit_distance_1(qt, v))]
                for mt in matched_terms:
                    rows = conn.execute("SELECT doc_id, tf FROM postings WHERE term = ?", (mt,)).fetchall()
                    df = len(rows)
                    if df == 0:
                        continue
                    idf = math.log(1.0 + (N - df + 0.5) / (df + 0.5))
                    fuzz_penalty = 1.0 if mt == qt else 0.75
                    for doc_id, tf in rows:
                        dl = doc_map[doc_id]["length"]
                        denom = tf + self.k1 * (1.0 - self.b + self.b * (dl / max(1e-9, avgdl)))
                        term_score = idf * ((tf * (self.k1 + 1.0)) / denom) * fuzz_penalty
                        scores[doc_id] += term_score
                        if explain:
                            breakdowns[doc_id].append({"term": mt, "tf": tf, "idf": round(idf, 4), "score": round(term_score, 4)})

            # Phrase / adjacency boost
            phrase_str = " ".join(q_terms)
            for doc_id in list(scores.keys()):
                if len(q_terms) > 1 and phrase_str in " ".join(doc_map[doc_id]["tokens"]):
                    scores[doc_id] *= 1.25

            ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:top_k]
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            conn.execute(
                "INSERT INTO query_metrics (query, latency_ms, hits, created_at) VALUES (?,?,?,?)",
                (query, latency_ms, len(ranked), time.time()),
            )

        out = []
        for doc_id, sc in ranked:
            d = doc_map[doc_id]
            item: Dict[str, Any] = {
                "doc_id": doc_id,
                "title": d["title"],
                "url": d["url"],
                "snippet": d["body"][:180],
                "score": round(sc, 4),
            }
            if explain:
                item["explain"] = breakdowns[doc_id]
            out.append(item)
        return {"results": out, "latency_ms": latency_ms, "query_terms": q_terms}

    def stats(self) -> Dict[str, Any]:
        with sqlite3.connect(self.db_path) as conn:
            doc_cnt = conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
            term_cnt = conn.execute("SELECT COUNT(DISTINCT term) FROM postings").fetchone()[0]
            latencies = [r[0] for r in conn.execute("SELECT latency_ms FROM query_metrics ORDER BY id DESC LIMIT 100").fetchall()]
        lat_sorted = sorted(latencies)
        p95 = lat_sorted[int(0.95 * (len(lat_sorted) - 1))] if lat_sorted else 0.0
        return {"documents": doc_cnt, "unique_terms": term_cnt, "p95_latency_ms": round(p95, 2)}
