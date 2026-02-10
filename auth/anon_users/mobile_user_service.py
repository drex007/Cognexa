from typing import Union

import jwt
from bson import ObjectId
from fastapi import HTTPException
from fastapi_users import exceptions
from fastapi_users.jwt import decode_jwt, generate_jwt
from fastapi_users.manager import VERIFY_USER_TOKEN_AUDIENCE
from pydantic import Field, validator
from starlette import status

from adapters.email_adapters.email_adapter import EmailAdapter
from adapters.email_adapters.ses_adapter import EmailTemplateEditor
from auth.anon_users.base_user_repo import BaseUserRepo
from auth.anon_users.serializer import MobileUserRead, LinkedDeviceResponse
from auth.serializers import UserRead
from auth.common import ErrorCode
from config import Config

template_editor = EmailTemplateEditor()


def merge_roles(web_roles: list[str], mobile_roles: list[str]):
    roles = list(set(web_roles + mobile_roles))
    return roles


class AlreadyLinkedError(HTTPException):
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This account is already linked to another account.",
        )


class InvalidVerifyToken(HTTPException):
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid verification token",
        )


class UserDetails(UserRead):
    id: Union[int, str] = Field(alias="_id")

    @validator('id', pre=True)
    def convert_id(cls, v):
        return str(v) if v else v


class MobileUserService:
    def __init__(self, repo: BaseUserRepo, config: Config, email_client: EmailAdapter):
        self.repo = repo
        self.verification_token_lifetime_seconds: int = 3600
        self.verification_token_audience: str = VERIFY_USER_TOKEN_AUDIENCE
        self.verification_token_secret = config.auth.secret
        self.email_client = email_client
        self.config = config

    async def get_mobile_user(self, user_id: str):
        try:
            user = await self.repo.fetch_mobile_user({"_id": ObjectId(user_id)})
            if user:
                return MobileUserRead(**user)

        except Exception as e:
            return None

    async def get_web_user(self, email: str):
        web_user = await self.repo.get_user_by_email(email=email.lower())
        if not web_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=ErrorCode.USER_DOES_NOT_EXIST,
            )
        return UserDetails(**web_user)

    async def create_mobile_user(self, user: dict):
        user_id = await self.repo.create_mobile_user(user=user)
        return user_id

    async def delete_mobile_user(self, id: str):
        return await self.repo.delete_mobile_user(id=id)

    async def send_link_verification(self, email: str, token: str):
        redirection_url = f"{self.config.client.auth_page_url}/link/verify?token={token}"
        subject = "Link your account"
        email_body = template_editor.edit_template_and_return_body(
            "link_account_template.html", {"subject": subject, "redirect_url": f"{redirection_url}"}
        )
        return await self.email_client.send_html_email(
            self.config.client.sender_email_address, email, subject, email_body
        )

    async def link_user(self, web_user_id: str, mobile_user_id: str, roles: list[str]):
        await self.repo.transfer_roles(mobile_user_id=mobile_user_id, web_user_id=web_user_id, roles=roles)

    async def verify_linkage(self, token: str):
        try:
            data = decode_jwt(
                token,
                self.verification_token_secret,
                [self.verification_token_audience],
            )
        except jwt.PyJWTError:
            raise InvalidVerifyToken()

        try:
            web_user_id = data["sub"]
            mobile_user_id = data["mobile_user_id"]
            email = data["email"]
        except KeyError:
            raise InvalidVerifyToken()

        try:
            web_user = await self.get_web_user(email)
            mobile_user = await self.get_mobile_user(mobile_user_id)
        except exceptions.UserNotExists:
            raise InvalidVerifyToken()

        if web_user_id != str(web_user.id) or mobile_user_id != str(mobile_user.id):
            raise InvalidVerifyToken()

        roles = merge_roles(web_user.roles, mobile_user.roles)
        await self.link_user(web_user_id, mobile_user_id, roles)

    async def request_verification_code(self, user_id: str, email: str):
        mobile_user = await self.get_mobile_user(user_id=user_id)
        web_user = await self.get_web_user(email=email)

        if not web_user.is_active:
            raise exceptions.UserInactive()

        token_data = {
            "sub": str(web_user.id),
            "email": web_user.email,
            "mobile_user_id": str(mobile_user.id),
            "aud": self.verification_token_audience,
        }

        token = generate_jwt(
            token_data,
            self.verification_token_secret,
            self.verification_token_lifetime_seconds,
        )
        if mobile_user.linked_user_id:
            raise AlreadyLinkedError()

        await self.send_link_verification(email=email, token=token)

    async def link_mobile_account(self, user_id: str, device_id: str):
        mobile_user = await self.repo.fetch_mobile_user({"device_id": device_id})
        web_user = await self.repo.fetch_web_user({"_id": ObjectId(user_id)})

        if not mobile_user or not web_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=ErrorCode.USER_DOES_NOT_EXIST,
            )

        web_user = UserDetails(**web_user)
        mobile_user = MobileUserRead(**mobile_user)

        if await self.repo.fetch_mobile_user({"linked_user_id": user_id}):
            raise AlreadyLinkedError()

        roles = merge_roles(web_user.roles, mobile_user.roles)
        await self.link_user(str(web_user.id), str(mobile_user.id), roles)

    async def get_linked_mobile_device(self, user_id: str):
        mobile_user = await self.repo.fetch_mobile_user({"linked_user_id": user_id})
        if mobile_user:
            return LinkedDeviceResponse(**mobile_user)
        return {}
