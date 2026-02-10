from typing import Union, Optional

from bson import ObjectId

from auth.api_auth.base_repo import BaseAPIRepo
from auth.api_auth.serializer import ApiKeyStatus


class MongoAPIRepo(BaseAPIRepo):
    def __init__(self, db):
        self._db = db
        self._api_log = self._db["api_log"]
        self._users = self._db["User"]

    def get_api_key(self, hashed_key: str) -> Optional[Union[dict, None]]:
        keys = self._api_log.find_one({"hashed_key": hashed_key, "status": ApiKeyStatus.ACTIVE.value})
        return keys

    def get_user_by_id(self, id: Union[int, str, ObjectId]) -> Optional[Union[dict, None]]:
        object_id = ObjectId(id)
        user = self._users.find_one({"_id": object_id})
        return user
