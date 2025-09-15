import os
from typing import Union, Optional
from motor.motor_asyncio import AsyncIOMotorClient
from datetime import datetime
from bson import ObjectId

MONGO_URI = os.getenv(
    "MONGO_URI",
    ""
)

DB_NAME = os.getenv("MONGO_DB", "")
COLL_NAME = os.getenv("MONGO_COLL", "companies")

_client: Optional[AsyncIOMotorClient] = None

def get_db():
    global _client
    if _client is None:
        _client = AsyncIOMotorClient(MONGO_URI)
    return _client[DB_NAME]

async def upsert_company(query: dict, doc: dict) -> str:
    db = get_db()
    doc["last_updated"] = datetime.utcnow().isoformat() + "Z"
    doc["scraped_at"] = datetime.utcnow().isoformat() + "Z"  # Add scraped_at for consistency
    result = await db[COLL_NAME].update_one(query, {"$set": doc}, upsert=True)
    if result.upserted_id:
        return str(result.upserted_id)
    found = await db[COLL_NAME].find_one(query, {"_id": 1})
    return str(found["_id"])

async def get_company_by_id(oid: str) -> Optional[dict]:
    db = get_db()
    try:
        object_id = ObjectId(oid)
    except Exception:
        return None
    return await db[COLL_NAME].find_one({"_id": object_id})

async def get_companies_by_user_id(user_id: str) -> list:
    """Get all companies scraped by a specific user"""
    db = get_db()
    cursor = db[COLL_NAME].find({"user_id": user_id})
    companies = []
    async for doc in cursor:
        companies.append(doc)
    return companies
