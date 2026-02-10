from bson.errors import InvalidId

from auth.anon_users.base_user_repo import BaseUserRepo
from auth.anon_users.serializer import AnonymousUserRead


class UserAnonService:
    def __init__(self, repo: BaseUserRepo):
        self.repo = repo

    async def get_anon_user(self, user_id: str):
        try:
            anon_user = await self.repo.fetch_anon_conversation(id=user_id)
            if not anon_user:
                return None
        except InvalidId:
            return None
        return AnonymousUserRead(**anon_user)

    async def create_anon_user(self, anon_user: dict):
        user_id = await self.repo.create_anon_user(user=anon_user)
        return user_id
