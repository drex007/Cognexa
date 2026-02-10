from enum import Enum
from typing import Optional

from google.oauth2 import id_token

from google.auth.transport import requests
from fastapi import APIRouter, Request, status
from httpx_oauth.oauth2 import BaseOAuth2

from fastapi_users import models
from fastapi_users.authentication import AuthenticationBackend, Strategy
from fastapi_users.exceptions import UserAlreadyExists
from fastapi_users.jwt import SecretType
from fastapi_users.manager import BaseUserManager, UserManagerDependency
from fastapi_users.router.common import ErrorCode, ErrorModel

from fastapi import Depends, HTTPException

from config import get_config

config = get_config()
GOOGLE_CLIENT_ID_ANDROID = config.auth.google_oauth_client_id_android
GOOGLE_CLIENT_ID_IOS = config.auth.google_oauth_client_id_ios


class DeviceType(Enum):
    ANDROID = "ANDROID"
    IOS = "IOS"


async def verify_token(token: str, client_id: str):
    try:
        idinfo = id_token.verify_oauth2_token(token, requests.Request(), client_id)
        if idinfo['aud'] != client_id or idinfo['iss'] not in ['accounts.google.com', 'https://accounts.google.com']:
            raise HTTPException(status_code=401, detail="Invalid token")
        userid = idinfo['sub']
        return userid

    except Exception as e:
        print(e)
        raise HTTPException(status_code=400, detail="Invalid Google ID token")


def get_oauth_router_mobile(
    oauth_client: BaseOAuth2,
    backend: AuthenticationBackend,
    get_user_manager: UserManagerDependency[models.UP, models.ID],
    state_secret: SecretType,
    redirect_url: Optional[str] = None,
    associate_by_email: bool = False,
    is_verified_by_default: bool = False,
) -> APIRouter:
    """Generate a router with the OAuth routes."""
    router = APIRouter()
    callback_route_name = f"oauth:{oauth_client.name}.{backend.name}.mobile.callback"

    @router.get(
        "/callback",
        name=callback_route_name,
        description="The response varies based on the authentication backend used.",
        responses={
            status.HTTP_400_BAD_REQUEST: {
                "model": ErrorModel,
                "content": {
                    "application/json": {
                        "examples": {
                            "INVALID_STATE_TOKEN": {
                                "summary": "Invalid state token.",
                                "value": None,
                            },
                            ErrorCode.LOGIN_BAD_CREDENTIALS: {
                                "summary": "User is inactive.",
                                "value": {"detail": ErrorCode.LOGIN_BAD_CREDENTIALS},
                            },
                        }
                    }
                },
            },
        },
    )
    async def callback(
        request: Request,
        device_type: DeviceType,
        access_token: str = None,
        identity_token: str = None,
        user_manager: BaseUserManager[models.UP, models.ID] = Depends(get_user_manager),
        strategy: Strategy[models.UP, models.ID] = Depends(backend.get_strategy),
    ):
        # Determine the correct client ID based on the device type
        if device_type == DeviceType.IOS:
            client_id_to_use = GOOGLE_CLIENT_ID_IOS
        else:
            client_id_to_use = GOOGLE_CLIENT_ID_ANDROID

        # Fetch account ID and email using the access token
        account_id, account_email = await oauth_client.get_id_email(access_token)

        if account_email is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=ErrorCode.OAUTH_NOT_AVAILABLE_EMAIL,
            )

        await verify_token(identity_token, client_id_to_use)
        try:
            user = await user_manager.oauth_callback(
                oauth_client.name,
                access_token,
                account_id,
                account_email,
                None,
                None,
                request,
                associate_by_email=associate_by_email,
                is_verified_by_default=is_verified_by_default,
            )
        except UserAlreadyExists:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=ErrorCode.OAUTH_USER_ALREADY_EXISTS,
            )

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=ErrorCode.LOGIN_BAD_CREDENTIALS,
            )

        # Authenticate
        response = await backend.login(strategy, user)
        await user_manager.on_after_login(user, request, response)
        return response

    return router
