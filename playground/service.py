from typing import Optional

from playground.repo import PlaygroundRepository
from playground.schema import PlaygroundSchema, UpdatePlaygroundSchema
from playground.serializer import CreatePlaygroundResponse, PlaygroundSerializer


class PlaygroundService:
    def __init__(self, repo: PlaygroundRepository):
        self.repo = repo

    async def create_playground(
        self, payload: PlaygroundSchema
    ) -> CreatePlaygroundResponse:
        existing = await self.repo.get_by_user_id(payload.user_id)
        if existing:
            raise ValueError("Playground already exists for this user")

        return await self.repo.create(payload)

    async def get_playground(
        self, user_id: str
    ) -> Optional[PlaygroundSerializer]:
        res = await self.repo.get_by_user_id(user_id)
        if res:
            return res
        return None

    async def update_playground(
        self, user_id: str, payload: UpdatePlaygroundSchema
    ) -> Optional[PlaygroundSerializer]:
        return await self.repo.update(user_id, payload)

   