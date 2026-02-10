import secrets
from typing import Optional, Union
from auth.api_auth.base_repo import BaseAPIRepo
from auth.api_auth.serializer import APISerializer
from utils import sha256_hash


class APIService:
    def __init__(self, api_repo: BaseAPIRepo):
        self.api_repo = api_repo

    def hash_api_key(self, api_key: str) -> str:
        return sha256_hash(api_key)

    def get_api_key(self, hashed_key: str) -> Optional[APISerializer]:
        key = self.api_repo.get_api_key(hashed_key=hashed_key)
        if not key:
            return None
        return APISerializer(**key)

    def get_user(self, user_id: str) -> Optional[dict]:
        user = self.api_repo.get_user_by_id(user_id)
        return user
