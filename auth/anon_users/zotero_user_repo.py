from datetime import datetime, timedelta
from typing import Dict, Any

from bson import ObjectId
from database.db import get_db


class ZoteroRepo:
    def __init__(self, db):
        self._db = db
        self._zotero = db["zotero_users"]
        self._zotero_one_time = db["zotero_one_time_creds"]
        self._user = db["User"]

    async def save_access_token(self, user_id: str, auth_details: Dict[str, Any]):
        await self._zotero.update_one({"user_id": user_id}, {"$set": {"user_id": user_id, **auth_details}}, upsert=True)

    async def delete_user_cred(self, user_id: str):
        await self._zotero.delete_one({"user_id": user_id})

    async def get_access_token(self, user_id: str):
        return await self._zotero.find_one({"user_id": user_id})

    async def save_one_time_cred(self, user_id: str, auth_details: Dict[str, Any], ttl: int = 180):
        expiry_time = datetime.utcnow() + timedelta(seconds=ttl)
        await self._zotero_one_time.update_one(
            {"user_id": user_id},
            {"$set": {"user_id": user_id, "expiry": expiry_time, "credentials": auth_details}},
            upsert=True,
        )

    async def get_one_time_cred(self, user_id: str):
        result = await self._zotero_one_time.find_one({"user_id": user_id, "expiry": {"$gt": datetime.utcnow()}})
        if result:
            await self._zotero_one_time.delete_many({"user_id": user_id})
            return result.get("credentials")
        else:
            await self._zotero_one_time.delete_many({"user_id": user_id, "expiry": {"$lt": datetime.utcnow()}})
            return None

    async def get_zotero_user_id(self, access_token: str):
        user = await self._zotero.find_one({"_id": ObjectId(access_token)})
        if user:
            return user.get("user_id")
        else:
            return None

    async def get_user(self, user_id: str):
        return await self._user.find_one({"_id": ObjectId(user_id)})


zotero_repo = ZoteroRepo(db=get_db())
