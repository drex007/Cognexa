from typing import Optional

from fastapi import Depends, HTTPException
from starlette import status
from starlette.requests import Request
from starlette.websockets import WebSocket

from auth.user_manager import (
    get_jwt_strategy,
    get_user_manager,
    bearer_transport,
    anon_user_service,
    mobile_user_service,
)
from utils import get_cookie_websocket

from sentry_sdk import configure_scope, set_user
from auth.api_auth.serializer import ApiKeyStatus, UserRead
from pydantic import BaseModel
from auth.api_auth.repo import MongoAPIRepo
from auth.api_auth.service import APIService
from fastapi.security import APIKeyHeader
from database.db import get_db


def current_active_or_anonymous_user(user_service=anon_user_service, mobile_user_service=mobile_user_service):
    """This is used for http authentication."""

    async def current_user_dependency(
        request: Request, user_manager=Depends(get_user_manager), token=Depends(bearer_transport.scheme)
    ):
        access_token = request.cookies.get("Authorization")
        if not access_token:
            access_token = token

        user = None
        if request:
            user = (
                await get_jwt_strategy().read_token(access_token, user_manager)
                or await mobile_user_service.get_mobile_user(user_id=access_token)
                or await user_service.get_anon_user(user_id=access_token)
            )

            if user:
                if user.dict().get("role") == "anonymous":
                    anon_id = user.dict().get("id")
                    set_user({"id": anon_id, "username": f"anon_{anon_id}"})
                    return user

                if user.dict().get("device_id"):
                    device_id = user.dict().get("device_id")
                    set_user({"id": device_id, "username": f"mobile_{device_id}"})
                    return user

                if user.is_superuser:
                    return user

                oauth_accounts = user.oauth_accounts
                if not oauth_accounts and not user.is_verified:
                    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)

                if not user.is_active:
                    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN)
            else:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)

            set_user({"id": str(user.id), "email": user.email})
            return user

        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)

    return current_user_dependency


def current_active_or_anonymous_user_ws(user_service=anon_user_service):
    """This is used for WebSocket authentication."""

    async def current_user_dependency(
        websocket: WebSocket, token: Optional[str] = None, user_manager=Depends(get_user_manager)
    ):
        access_token = token

        token: Optional[str] = get_cookie_websocket(websocket, key="Authorization")
        if token:
            access_token = token

        if access_token:
            user = await get_jwt_strategy().read_token(access_token, user_manager) or await user_service.get_anon_user(
                user_id=access_token
            )
            return user

    return current_user_dependency


api_service = APIService(api_repo=MongoAPIRepo(db=get_db()))
API_KEY_NAME = "X-API-Key"
api_key_header = APIKeyHeader(name=API_KEY_NAME)


class CommonUser(BaseModel):
    id: Optional[str] = None
    email: Optional[str] = None


def current_active_user_key(_api_service=api_service):
    """This is used for api authentication."""

    async def current_user_dependency(request: Request, api_key=Depends(api_key_header)):
        hashed_api_key = _api_service.hash_api_key(api_key)
        api_details = _api_service.get_api_key(hashed_api_key)
        if api_details is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)

        if api_details.status.value.lower() != ApiKeyStatus.ACTIVE.value.lower():
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)
        user = _api_service.get_user(user_id=api_details.user_id)

        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED)

        with configure_scope() as scope:
            scope.set_user(CommonUser(id=str(user.get("_id")), email=user.get("email")).dict())

        external_user_id = request.headers.get("external-user-id", None)
        return UserRead(**user, external_user_id=external_user_id)

    return current_user_dependency
