"""
Memory Skill — short-term, long-term, and semantic memory for agents.

Short-term:   in-process dict (single session)
Long-term:    Redis (persistent KV), PostgreSQL (structured)
Semantic:     vector store (Chroma local, Pinecone cloud)
"""
import os
import json
from datetime import datetime
from typing import Any


# ── Short-term memory (in-process, single session) ───────────────────────────
class ShortTermMemory:
    def __init__(self):
        self._store: dict[str, Any] = {}
        self._history: list[dict] = []

    def remember(self, key: str, value: Any) -> None:
        self._store[key] = value

    def recall(self, key: str, default: Any = None) -> Any:
        return self._store.get(key, default)

    def add_message(self, role: str, content: str) -> None:
        self._history.append({"role": role, "content": content, "ts": datetime.utcnow().isoformat()})

    def get_history(self, last_n: int = 20) -> list[dict]:
        return self._history[-last_n:]

    def clear(self) -> None:
        self._store.clear()
        self._history.clear()


# ── Long-term memory (Redis) ──────────────────────────────────────────────────
class RedisMemory:
    def __init__(self, url: str = None, ttl_seconds: int = 86400):
        import redis
        self.client = redis.from_url(url or os.environ["REDIS_URL"])
        self.ttl = ttl_seconds

    def save(self, key: str, value: Any, namespace: str = "agent") -> None:
        full_key = f"{namespace}:{key}"
        self.client.setex(full_key, self.ttl, json.dumps(value))

    def load(self, key: str, namespace: str = "agent") -> Any:
        data = self.client.get(f"{namespace}:{key}")
        return json.loads(data) if data else None

    def delete(self, key: str, namespace: str = "agent") -> None:
        self.client.delete(f"{namespace}:{key}")


# ── Semantic memory (Chroma — local vector store) ─────────────────────────────
class SemanticMemory:
    """
    Store and retrieve memories by semantic similarity.
    Uses Chroma for local dev, swap to Pinecone for production scale.
    """
    def __init__(self, collection_name: str = "agent_memory"):
        import chromadb
        from chromadb.utils import embedding_functions
        self.client = chromadb.Client()  # PersistentClient("/tmp/chroma") for disk storage
        ef = embedding_functions.DefaultEmbeddingFunction()
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            embedding_function=ef,
        )

    def store(self, content: str, metadata: dict = None, doc_id: str = None) -> str:
        import uuid
        doc_id = doc_id or str(uuid.uuid4())
        self.collection.add(
            documents=[content],
            metadatas=[metadata or {}],
            ids=[doc_id],
        )
        return doc_id

    def search(self, query: str, top_k: int = 5) -> list[dict]:
        results = self.collection.query(query_texts=[query], n_results=top_k)
        return [
            {"content": doc, "metadata": meta, "id": doc_id}
            for doc, meta, doc_id in zip(
                results["documents"][0],
                results["metadatas"][0],
                results["ids"][0],
            )
        ]

    def format_for_prompt(self, query: str, top_k: int = 3) -> str:
        results = self.search(query, top_k)
        if not results:
            return "No relevant memories found."
        return "Relevant memories:\n" + "\n".join(f"- {r['content']}" for r in results)
