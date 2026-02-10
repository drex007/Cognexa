from abc import ABC, abstractmethod
from typing import Union, Optional
from bson import ObjectId


class BaseAPIRepo(ABC):
    @abstractmethod
    def get_api_key(self, hashed_key: str):
        raise NotImplementedError

    @abstractmethod
    def get_user_by_id(self, id: Union[int, str, ObjectId]) -> Optional[dict]:
        raise NotImplementedError
