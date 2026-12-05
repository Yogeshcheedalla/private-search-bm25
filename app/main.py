import os
from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional

from .engine import BM25Store

DB_PATH = os.environ.get("BM25_DB", os.path.join(os.path.dirname(os.path.dirname(__file__)), "bm25.db"))
FRONTEND_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend", "index.html")

app = FastAPI(title="Private Search Engine (BM25)", version="1.0.0")
store = BM25Store(DB_PATH)


class DocIn(BaseModel):
    doc_id: str
    title: str
    url: str = ""
    body: str


@app.get("/")
def home():
    return FileResponse(FRONTEND_PATH)


@app.post("/api/index")
def index_doc(doc: DocIn):
    return store.index_document(doc.doc_id, doc.title, doc.url, doc.body)


@app.get("/api/search")
def search(q: str, top_k: int = 5, explain: bool = False, fuzzy: bool = True):
    return store.search(q, top_k=top_k, explain=explain, fuzzy=fuzzy)


@app.get("/api/stats")
def stats():
    return store.stats()
