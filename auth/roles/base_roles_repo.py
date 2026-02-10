from abc import ABC, abstractmethod
from typing import Optional, List, Union

from bson import ObjectId


class BaseRolesRepo(ABC):
    @abstractmethod
    async def get_role(self, role_name: str) -> Optional[dict]:
        raise NotImplementedError()

    @abstractmethod
    async def get_roles(self, roles: List[str]) -> List[dict]:
        raise NotImplementedError()

    @abstractmethod
    async def get_all_roles(self) -> List[dict]:
        raise NotImplementedError()

    @abstractmethod
    async def assign_role(self, user_id: Union[int, str, ObjectId], roles: List[str]) -> bool:
        raise NotImplementedError()

    @abstractmethod
    async def assign_mobile_role(self, id: Union[int, str, ObjectId], roles: List[str]) -> str:
        raise NotImplementedError()

    @abstractmethod
    async def get_user_by_id(self, id: Union[int, str, ObjectId]) -> Optional[dict]:
        raise NotImplementedError()

    @abstractmethod
    async def get_mobile_user_by_id(self, id: Union[int, str, ObjectId]) -> Optional[dict]:
        raise NotImplementedError()

    @abstractmethod
    async def get_user_custom_config(self, user_id: str, plan: str) -> Optional[dict]:
        raise NotImplementedError()

    @abstractmethod
    async def get_api_user_custom_config(self, user_id: str, plan: str) -> Optional[dict]:
        raise NotImplementedError()

    @abstractmethod
    async def get_unit_usage_config(self, user_id: str) -> Optional[dict]:
        raise NotImplementedError()
