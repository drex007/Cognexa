import re
from datetime import datetime
from enum import Enum
from typing import Union, Optional

from pydantic import BaseModel, Field, validator


class AnonymousUser(BaseModel):
    created_datetime: datetime = Field(default_factory=datetime.utcnow)
    role: str = "anonymous"


class AnonymousUserRead(BaseModel):
    id: Union[int, str] = Field(alias="_id")
    role: str

    @validator('id', pre=True)
    def convert_id(cls, v):
        return str(v) if v else v


class AnonymousUserCreate(BaseModel):
    signature: str

    @validator('signature')
    def validate_signature(cls, v):
        if not re.match(r'^\d{10}$', v):
            raise ValueError('Signature must be a 10-digit string')
        return v


class AnonymousUserResponse(BaseModel):
    userId: str


class MobileUser(BaseModel):
    device_id: str
    is_active: Optional[bool] = True
    is_verified: Optional[bool] = True
    roles: Optional[list] = ["basic"]
    device_type: str
    created_at: datetime = Field(default_factory=datetime.utcnow)


class MobileUserCreate(BaseModel):
    device_id: str

    @validator("device_id")
    def validate_device_id_length(cls, v):
        if len(v) <= 10:
            raise ValueError("device_id must be longer than 10 characters")
        return v


class MobileUserResponse(BaseModel):
    user_id: str


class MobileUserRead(MobileUser):
    id: Union[int, str] = Field(alias="_id")
    linked_user_id: Optional[str] = None

    @validator('id', pre=True)
    def convert_id(cls, v):
        return str(v) if v else v


class MobileUserProfile(BaseModel):
    device_id: str
    roles: Optional[list] = ["basic"]
    device_type: str


class DeviceType(Enum):
    IOS = "IOS"
    ANDROID = "ANDROID"


class LinkedDeviceResponse(BaseModel):
    device_id: Optional[str] = None
    device_type: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
