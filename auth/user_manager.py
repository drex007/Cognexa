import asyncio
from typing import Optional, Union

from beanie import PydanticObjectId
from fastapi import Depends, HTTPException, Request
from fastapi_users import exceptions, models, schemas, BaseUserManager
from fastapi_users.authentication import CookieTransport, AuthenticationBackend
from fastapi_users.db import BeanieUserDatabase, ObjectIDIDMixin
from httpx_oauth.clients.google import GoogleOAuth2

from adapters.component import email_client
from adapters.events.event_bus_adapter import event_bus, EventTypes
from auth.anon_users.anon_user_service import UserAnonService
from auth.anon_users.mobile_user_service import MobileUserService
from auth.anon_users.mongo_user_repo import MongoUserRepo
from auth.custom_oauth.apple_oauth_client import AppleOAuth2
from auth.models import User, get_user_db
from auth.overrides.backend_custom import AuthenticationBackendCustom
from auth.overrides.bearer_custom import BearerTransportCustom
from auth.overrides.fast_api_users_custom import FastAPIUsersCustom
from auth.overrides.jwt_custom import JWTCustom
from config import get_config
from database.db import get_db
from utils import check_password
from adapters.component import template_editor


config = get_config()
google_oauth_client = GoogleOAuth2(
    config.auth.google_oauth_client_id,
    config.auth.google_oauth_client_secret,
)
SECRET = config.auth.secret
SERVER_AUDIENCE = config.auth.server_audience
BASE_DOMAIN_NAME = config.auth.base_domain
REDIRECT_URL = config.client.auth_page_url + "/auth/google/callback"
REDIRECT_URL_EXTENSION = config.client.backend_url + "/auth/extension/callback" if config.client.auth_page_url else None
REDIRECT_URL_APPLE = config.client.auth_page_url + "/auth/apple/callback"


def get_apple_oauth_client(type: str = "mobile"):
    apple_oauth_client = AppleOAuth2(device_type=type, config=config)

    return apple_oauth_client


class UserManager(ObjectIDIDMixin, BaseUserManager[User, PydanticObjectId]):
    reset_password_token_secret = SECRET
    verification_token_secret = SECRET

    async def on_after_register(self, user: User, request: Optional[Request] = None):
        from auth.overrides.registration_callback import registration_callback

        reg_method = "google" if user.oauth_accounts else "normal_signup"
        try:
            if reg_method == "normal_signup":
                payload = await request.json()
                await event_bus().publish(
                    EventTypes.USER_SIGNUP,
                    user.email,
                    payload.get("first_name"),
                    payload.get("last_name"),
                    reg_method,
                    request,
                )
        except Exception as e:
            pass

        print(f"User {user.id} has registered.")
        try:
            user = await self.get_by_email(user.email)
            await self.request_verify(user, request)

        except (
            exceptions.UserNotExists,
            exceptions.UserInactive,
            exceptions.UserAlreadyVerified,
        ):
            pass

        profile = await registration_callback.create_user_profile(user, request)
        if reg_method == "google":
            await event_bus().publish(
                EventTypes.USER_SIGNUP,
                user.email,
                profile.first_name or "",
                profile.last_name or "",
                reg_method,
                request,
            )
        await registration_callback.migrate_user_editors(user)
        return None

    @staticmethod
    async def _send_password_reset_email(email: str, token: str):
        redirection_url = f"{config.client.auth_page_url}/auth/reset?token={token}"
        subject = "Reset your password"
        email_body = template_editor.edit_template_and_return_body(
            "password_reset_template.html", {"subject": subject, "redirect_url": f"{redirection_url}"}
        )
        return await email_client.send_html_email(config.client.sender_email_address, email, subject, email_body)

    async def on_after_forgot_password(self, user: User, token: str, request: Optional[Request] = None):
        from auth.overrides.registration_callback import registration_callback

        if not await registration_callback.rate_limit_password_reset_request(user):
            raise HTTPException(
                status_code=429, detail="Too many password reset requests. Please try again in 24 hours."
            )
        await asyncio.create_task(self._send_password_reset_email(user.email, token))
        print(f"User {user.id} has forgot their password. Reset token: {token}")

    @staticmethod
    async def _send_verification_email(email: str, token: str):
        redirection_url = f"{config.client.auth_page_url}/auth/verify?token={token}"
        subject = "Please confirm your email"
        email_body = template_editor.edit_template_and_return_body(
            "verification_template.html", {"subject": subject, "redirect_url": f"{redirection_url}"}
        )
        return await email_client.send_html_email(config.client.sender_email_address, email, subject, email_body)

    async def on_after_request_verify(self, user: User, token: str, request: Optional[Request] = None):
        await asyncio.create_task(self._send_verification_email(user.email, token))
        print(f"Verification requested for user {user.id}. Verification token: {token}")

    async def validate_password(self, password: str, user: Union[schemas.UC, models.UP]) -> None:
        """
        Validate a password.

        *You should overload this method to add your own validation logic.*

        :param password: The password to validate.
        :param user: The user associated to this password.
        :raises InvalidPasswordException: The password is invalid.
        :return: None if the password is valid.
        """

        try:
            check_password(password)
        except ValueError as e:
            raise exceptions.InvalidPasswordException(str(e))

        return


async def get_user_manager(user_db: BeanieUserDatabase = Depends(get_user_db)):
    yield UserManager(user_db)


bearer_transport = BearerTransportCustom(tokenUrl="auth/jwt/login")


def get_jwt_strategy() -> JWTCustom:
    return JWTCustom(
        secret=SECRET,
        token_audience=[SERVER_AUDIENCE],
        lifetime_seconds=config.auth.access_lifetime_seconds,
        refresh_lifetime_seconds=config.auth.refresh_lifetime_seconds,
    )


auth_backend = AuthenticationBackendCustom(
    name="jwt",
    transport=bearer_transport,
    get_strategy=get_jwt_strategy,
)

cookie_transport = CookieTransport(
    cookie_name="Authorization",
    cookie_domain=BASE_DOMAIN_NAME,
    cookie_secure=True,
    cookie_httponly=True,
    cookie_max_age=config.auth.access_lifetime_seconds,
)

cookie_backend = AuthenticationBackend(
    name="cookie",
    transport=cookie_transport,
    get_strategy=get_jwt_strategy,
)

fastapi_users = FastAPIUsersCustom[User, PydanticObjectId](get_user_manager, [auth_backend, cookie_backend])
anon_user_service = UserAnonService(repo=MongoUserRepo(db=get_db()))
mobile_user_service = MobileUserService(repo=MongoUserRepo(db=get_db()), config=config, email_client=email_client)

current_active_user = fastapi_users.current_user(active=True)
current_superuser = fastapi_users.current_user(active=True, superuser=True)
