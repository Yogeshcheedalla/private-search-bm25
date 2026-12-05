import os
import tempfile
from fastapi.testclient import TestClient

os.environ["BM25_DB"] = os.path.join(tempfile.gettempdir(), "test_bm25.db")
from app.main import app  # noqa: E402

client = TestClient(app)


def test_index_bm25_explain_and_fuzzy():
    client.post("/api/index", json={"doc_id": "d1", "title": "Inverted Index Guide", "body": "BM25 ranking uses term frequency saturation and IDF."})
    client.post("/api/index", json={"doc_id": "d2", "title": "Pasta Recipe", "body": "Boil water and add tomato sauce."})

    res = client.get("/api/search", params={"q": "ranking", "explain": "true"}).json()
    assert res["results"][0]["doc_id"] == "d1"
    assert len(res["results"][0]["explain"]) >= 1

    # Fuzzy typo tolerance (Levenshtein-1: 'rankng' -> 'ranking')
    fuzz = client.get("/api/search", params={"q": "rankng", "fuzzy": "true"}).json()
    assert fuzz["results"][0]["doc_id"] == "d1"
    assert client.get("/api/stats").json()["documents"] >= 2
