from typing import Optional, List, Union

from bson import ObjectId
from motor.motor_asyncio import (
    AsyncIOMotorCollection,
    AsyncIOMotorDatabase,
)

from auth.roles.base_roles_repo import BaseRolesRepo
from utils import convert_to_objectid
from pymongo.collection import Collection


class MongoDBRolesRepo(BaseRolesRepo):
    """Setup Database for authx using MongoDB & Motor"""

    def __init__(self, db) -> None:
        self._db = db
        self._users = self._db["User"]
        self._roles = self._db["Roles"]
        self._api_custom_usage_limit = self._db["api_custom_usage_limit"]
        self._custom_usage_limit = self._db["custom_usage_limit"]
        self._mobile_users = self._db["mobile_user"]
        self._unit_tracker = self._db["unit_tracker"]

    def get_roles(self, roles: List[str]) -> List[dict]:
        existing_roles = self._roles.find({"role_name": {"$in": roles}}).to_list(None)
        return existing_roles

    def get_all_roles(self) -> List[dict]:
        existing_roles = self._roles.find({}).to_list(None)
        return existing_roles

    def get_role(self, role_name: str) -> Optional[dict]:
        return self._roles.find_one({"role_name": role_name}, {"_id": 0})

    @convert_to_objectid
    async def get_user_by_id(self, id: Union[int, str, ObjectId]) -> Optional[dict]:
        user = await self._users.find_one({"_id": id})
        return user

    @convert_to_objectid
    async def get_mobile_user_by_id(self, id: Union[int, str, ObjectId]) -> Optional[dict]:
        user = await self._mobile_users.find_one({"_id": id})
        return user

    @convert_to_objectid
    async def assign_role(self, id: Union[int, str, ObjectId], roles: List[str]) -> str:
        await self._users.update_one({"_id": id}, {"$set": {"roles": roles}})

        roles = [role for role in roles if not role.startswith("api_")]
        await self._mobile_users.update_one({"linked_user_id": str(id)}, {"$set": {"roles": roles}})
        return str(id)

    @convert_to_objectid
    async def assign_mobile_role(self, id: Union[int, str, ObjectId], roles: List[str]) -> str:
        await self._mobile_users.update_one({"_id": id}, {"$set": {"roles": roles}})

        updated_document = await self._mobile_users.find_one({"_id": id})
        web_user = await self._users.find_one({"_id": ObjectId(updated_document.get("linked_user_id"))})
        if web_user:
            _roles = [role for role in web_user.get("roles") if role.startswith("api_")]
            await self._users.update_one({"_id": web_user.get("_id")}, {"$set": {"roles": roles + _roles}})
        return str(id)

    def get_user_custom_config(self, user_id: str, plan: str) -> Optional[dict]:
        usage_config = self._custom_usage_limit.find_one({"user_id": user_id, "plan": plan, "status": "ACTIVE"})
        return usage_config

    def get_api_user_custom_config(self, user_id: str, plan: str) -> Optional[dict]:
        usage_config = self._api_custom_usage_limit.find_one({"user_id": user_id, "plan": plan, "status": "ACTIVE"})
        return usage_config

    def get_unit_usage_config(self, user_id: str) -> Optional[dict]:
        usage_config = self._unit_tracker.find_one({"user_id": user_id})
        return usage_config
