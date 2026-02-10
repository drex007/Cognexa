from abc import ABC, abstractmethod
from typing import Optional, Union
from uuid import UUID

from bson import ObjectId


class BaseRepo(ABC):

    @abstractmethod
    async def get(self, id: Union[int, str, ObjectId]) -> Optional[dict]:
        raise NotImplementedError

    @abstractmethod
    async def get_user_by_id(self, id: Union[int, str, ObjectId]) -> Optional[dict]:
        raise NotImplementedError

    @abstractmethod
    async def create(self, obj: dict) -> Union[int, UUID]:
        raise NotImplementedError()

    @abstractmethod
    async def update(self, id: Union[int, UUID], obj: dict) -> bool:
        raise NotImplementedError()

    @abstractmethod
    async def delete(self, id: Union[int, UUID]) -> bool:
        raise NotImplementedError()

    @abstractmethod
    async def count(self, query: Optional[dict] = None) -> int:
        raise NotImplementedError()

    @abstractmethod
    async def search(self, f: dict, p: int, size: int) -> tuple[dict, int]:
        raise NotImplementedError()
