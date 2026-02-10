from datetime import datetime
from enum import Enum
from typing import Union, List, Optional

from pydantic import BaseModel, Field, validator


class ApiKeyStatus(str, Enum):
    ACTIVE = "ACTIVE"
    IN_ACTIVE = "IN_ACTIVE"
    REVOKED = "REVOKED"


class APIUsageType(str, Enum):
    PROD = "PROD"
    DEV = "DEV"


class APISerializer(BaseModel):
    user_id: str
    name: str
    hashed_key: str
    domain: str = ""
    key_type: str = APIUsageType.DEV.value
    status: ApiKeyStatus = ApiKeyStatus.ACTIVE.value
    created: datetime = Field(default_factory=datetime.utcnow)


class UserRead(BaseModel):
    id: Union[int, str] = Field(alias="_id")
    email: str
    is_active: bool = True
    is_superuser: bool = False
    is_verified: bool = False
    oauth_accounts: List[dict] = Field(default_factory=list)
    roles: List[str] = Field(default_factory=list)
    external_user_id: Optional[str] = None

    @validator('id', pre=True)
    def convert_id(cls, v):
        return str(v) if v else v
