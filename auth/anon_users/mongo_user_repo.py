from typing import Optional, List

from bson import ObjectId

from auth.anon_users.base_user_repo import BaseUserRepo
from utils import convert_to_objectid


class MongoUserRepo(BaseUserRepo):
    def __init__(self, db):
        self._db = db
        self._anon_collection = self._db["anonymous_user_collection"]
        self._mobile_user = self._db["mobile_user"]
        self._users = self._db["User"]

    async def create_anon_user(self, user: dict):
        user = await self._anon_collection.insert_one(user)
        return str(user.inserted_id)

    @convert_to_objectid
    async def fetch_anon_conversation(self, id: str):
        return await self._anon_collection.find_one({'_id': id})

    async def fetch_mobile_user(self, query: dict):
        return await self._mobile_user.find_one(query)

    async def fetch_web_user(self, query: dict):
        return await self._users.find_one(query)

    async def delete_mobile_user(self, id: str):
        return await self._mobile_user.delete_one({"_id": ObjectId(id)})

    async def create_mobile_user(self, user: dict):
        existing_user = await self._mobile_user.find_one({"device_id": user["device_id"]})
        if not existing_user:
            inserted_user = await self._mobile_user.insert_one(user)
            return inserted_user.inserted_id
        return existing_user["_id"]

    async def get_user_by_email(self, email: str) -> Optional[dict]:
        user = await self._users.find_one({"email": email})
        return user

    async def transfer_roles(self, mobile_user_id: str, web_user_id: str, roles: List[str]):
        await self.link_web_user_to_mobile_user(web_user_id, mobile_user_id)
        await self._users.update_one({"_id": ObjectId(web_user_id)}, {"$set": {"roles": roles}})

        roles = [role for role in roles if not role.startswith("api")]
        await self._mobile_user.update_one({"_id": ObjectId(mobile_user_id)}, {"$set": {"roles": roles}})

    async def link_web_user_to_mobile_user(self, web_user_id: str, mobile_user_id: str) -> None:
        await self._mobile_user.update_one({"_id": ObjectId(mobile_user_id)}, {"$set": {"linked_user_id": web_user_id}})
