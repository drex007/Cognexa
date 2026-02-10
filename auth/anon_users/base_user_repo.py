from abc import ABC, abstractmethod
from typing import Optional, List


class BaseUserRepo(ABC):
    @abstractmethod
    async def create_anon_user(self, user: dict):
        raise NotImplementedError

    @abstractmethod
    async def fetch_anon_conversation(self, id: str):
        raise NotImplementedError

    @abstractmethod
    async def create_mobile_user(self, user: dict):
        raise NotImplementedError

    @abstractmethod
    async def fetch_mobile_user(self, query: dict):
        raise NotImplementedError

    @abstractmethod
    async def delete_mobile_user(self, id: str):
        raise NotImplementedError

    @abstractmethod
    async def get_user_by_email(self, email: str) -> Optional[dict]:
        raise NotImplementedError

    @abstractmethod
    async def transfer_roles(self, mobile_user_id: str, web_user_id: str, roles: List[str]):
        raise NotImplementedError

    @abstractmethod
    async def link_web_user_to_mobile_user(self, web_user_id: str, mobile_user_id: str) -> None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_web_user(self, query: dict):
        raise NotImplementedError
