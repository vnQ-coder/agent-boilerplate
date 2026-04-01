"""
MongoDB Skill — production-ready async MongoDB operations.

Uses Motor (async driver) for all operations. No mocks, no in-memory fakes.
Requires: pip install motor pymongo

Connection string format: mongodb+srv://user:pass@cluster.mongodb.net/dbname
"""
import os
from typing import Any
from datetime import datetime, timezone
from bson import ObjectId
from dotenv import load_dotenv

load_dotenv()

# ── Singleton client (reused across calls) ────────────────────────────────────
_client = None
_db = None


def get_db(db_name: str = None):
    """Get the Motor async database instance."""
    global _client, _db
    if _client is None:
        import motor.motor_asyncio
        uri = os.environ["MONGODB_URI"]
        _client = motor.motor_asyncio.AsyncIOMotorClient(
            uri,
            maxPoolSize=50,
            minPoolSize=10,
            serverSelectionTimeoutMS=5000,
            connectTimeoutMS=10000,
        )
        db_name = db_name or os.environ.get("MONGODB_DB", "app")
        _db = _client[db_name]
    return _db


def get_sync_db(db_name: str = None):
    """Synchronous PyMongo client — use only for scripts/migrations."""
    import pymongo
    uri = os.environ["MONGODB_URI"]
    client = pymongo.MongoClient(uri, serverSelectionTimeoutMS=5000)
    return client[db_name or os.environ.get("MONGODB_DB", "app")]


# ── Type helpers ──────────────────────────────────────────────────────────────
def to_object_id(id_str: str) -> ObjectId:
    """Convert string to ObjectId, raises ValueError if invalid."""
    try:
        return ObjectId(id_str)
    except Exception:
        raise ValueError(f"Invalid ObjectId: {id_str}")


def serialize_doc(doc: dict) -> dict:
    """Convert MongoDB document to JSON-serializable dict."""
    if doc is None:
        return None
    result = {}
    for key, value in doc.items():
        if key == "_id":
            result["id"] = str(value)
        elif isinstance(value, ObjectId):
            result[key] = str(value)
        elif isinstance(value, datetime):
            result[key] = value.isoformat()
        elif isinstance(value, list):
            result[key] = [serialize_doc(v) if isinstance(v, dict) else v for v in value]
        elif isinstance(value, dict):
            result[key] = serialize_doc(value)
        else:
            result[key] = value
    return result


# ── CRUD Operations ───────────────────────────────────────────────────────────
async def find_one(collection: str, filter: dict, projection: dict = None) -> dict | None:
    """Find a single document. Returns None if not found."""
    db = get_db()
    doc = await db[collection].find_one(filter, projection)
    return serialize_doc(doc)


async def find_many(
    collection: str,
    filter: dict = None,
    projection: dict = None,
    sort: list[tuple] = None,
    skip: int = 0,
    limit: int = 50,
) -> list[dict]:
    """Find multiple documents with pagination."""
    db = get_db()
    cursor = db[collection].find(filter or {}, projection)
    if sort:
        cursor = cursor.sort(sort)
    cursor = cursor.skip(skip).limit(limit)
    docs = await cursor.to_list(length=limit)
    return [serialize_doc(doc) for doc in docs]


async def insert_one(collection: str, document: dict) -> str:
    """Insert a document. Returns the new document's string ID."""
    db = get_db()
    document.setdefault("createdAt", datetime.now(timezone.utc))
    document.setdefault("updatedAt", datetime.now(timezone.utc))
    result = await db[collection].insert_one(document)
    return str(result.inserted_id)


async def insert_many(collection: str, documents: list[dict]) -> list[str]:
    """Insert multiple documents. Returns list of string IDs."""
    db = get_db()
    now = datetime.now(timezone.utc)
    for doc in documents:
        doc.setdefault("createdAt", now)
        doc.setdefault("updatedAt", now)
    result = await db[collection].insert_many(documents)
    return [str(id) for id in result.inserted_ids]


async def update_one(collection: str, filter: dict, update: dict, upsert: bool = False) -> dict:
    """Update a single document. Always sets updatedAt."""
    db = get_db()
    if "$set" in update:
        update["$set"]["updatedAt"] = datetime.now(timezone.utc)
    else:
        update.setdefault("$set", {})["updatedAt"] = datetime.now(timezone.utc)
    result = await db[collection].update_one(filter, update, upsert=upsert)
    return {
        "matched": result.matched_count,
        "modified": result.modified_count,
        "upserted_id": str(result.upserted_id) if result.upserted_id else None,
    }


async def delete_one(collection: str, filter: dict) -> int:
    """Hard delete a document. Returns number of deleted docs."""
    db = get_db()
    result = await db[collection].delete_one(filter)
    return result.deleted_count


async def soft_delete(collection: str, filter: dict) -> dict:
    """Soft delete — sets deletedAt instead of removing."""
    return await update_one(collection, filter, {
        "$set": {"deletedAt": datetime.now(timezone.utc), "isDeleted": True}
    })


async def count(collection: str, filter: dict = None) -> int:
    """Count documents matching filter."""
    db = get_db()
    return await db[collection].count_documents(filter or {})


# ── Aggregation Pipelines ─────────────────────────────────────────────────────
async def aggregate(collection: str, pipeline: list[dict]) -> list[dict]:
    """
    Run an aggregation pipeline. Use this instead of N+1 queries.

    Example pipeline for paginated user orders with product details:
    pipeline = [
        {"$match": {"userId": ObjectId(user_id), "deletedAt": None}},
        {"$lookup": {"from": "products", "localField": "items.productId",
                     "foreignField": "_id", "as": "products"}},
        {"$sort": {"createdAt": -1}},
        {"$skip": skip},
        {"$limit": limit},
    ]
    """
    db = get_db()
    cursor = db[collection].aggregate(pipeline)
    docs = await cursor.to_list(length=None)
    return [serialize_doc(doc) for doc in docs]


# ── Index Management ──────────────────────────────────────────────────────────
async def create_indexes(collection: str, indexes: list[dict]) -> None:
    """
    Create indexes. Call this on application startup.

    Example indexes:
    [
        {"keys": [("email", 1)], "unique": True},
        {"keys": [("userId", 1), ("createdAt", -1)]},
        {"keys": [("title", "text"), ("content", "text")]},  # text search
        {"keys": [("location", "2dsphere")]},                 # geo queries
    ]
    """
    db = get_db()
    from pymongo import IndexModel, ASCENDING, DESCENDING, TEXT, GEOSPHERE
    index_models = []
    for idx in indexes:
        keys = idx["keys"]
        options = {k: v for k, v in idx.items() if k != "keys"}
        index_models.append(IndexModel(keys, **options))
    await db[collection].create_indexes(index_models)
    print(f"Created {len(index_models)} indexes on '{collection}'")


# ── Health Check ──────────────────────────────────────────────────────────────
async def ping() -> bool:
    """Check if MongoDB connection is alive."""
    try:
        db = get_db()
        await db.command("ping")
        return True
    except Exception:
        return False


# ── Transaction Support ───────────────────────────────────────────────────────
async def run_transaction(operations) -> Any:
    """
    Run multiple operations atomically in a transaction.
    Requires a replica set (MongoDB Atlas always has this).

    Usage:
        async def my_ops(session):
            await db['orders'].insert_one({...}, session=session)
            await db['inventory'].update_one({...}, session=session)

        await run_transaction(my_ops)
    """
    client = _client or get_db().client
    async with await client.start_session() as session:
        async with session.start_transaction():
            return await operations(session)
