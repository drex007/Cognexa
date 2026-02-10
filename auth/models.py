from datetime import datetime
from typing import List
from beanie import Document
from fastapi_users.db import BaseOAuthAccount, BeanieBaseUser, BeanieUserDatabase
from pydantic import Field


class OAuthAccount(BaseOAuthAccount):
    pass


class User(BeanieBaseUser, Document):
    oauth_accounts: List[OAuthAccount] = Field(default_factory=list)
    roles: List[str] = ["basic", "api_free"]
    created_at: datetime = Field(default_factory=datetime.utcnow)


async def get_user_db():
    yield BeanieUserDatabase(User, OAuthAccount)
