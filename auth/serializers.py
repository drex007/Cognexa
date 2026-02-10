from datetime import datetime
from typing import List, Optional, Union

from beanie import PydanticObjectId
from fastapi_users import schemas
from pydantic import validator, Field


class UserRead(schemas.BaseUser[PydanticObjectId]):
    id: Union[int, str] = Field(alias="id")
    roles: List[str]
    created_at: Optional[datetime] = None

    @validator('id', pre=True)
    def convert_id(cls, v):
        return str(v) if v else v


class UserCreate(schemas.BaseUserCreate):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    profession: Optional[str] = None

    @validator('first_name', 'last_name', pre=True, always=True)
    def check_name_length(cls, value):
        if value is not None and len(value) <= 2:
            raise ValueError('must be more than 2 characters')
        return value


class UserUpdate(schemas.BaseUserUpdate):
    pass
