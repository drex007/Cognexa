from fastapi import APIRouter

from auth.anon_users.zotero_user_repo import zotero_repo
from auth.serializers import UserCreate, UserRead, UserUpdate
from auth.user_manager import (
    SECRET,
    auth_backend,
    cookie_backend,
    fastapi_users,
    google_oauth_client,
    REDIRECT_URL,
    REDIRECT_URL_EXTENSION,
    REDIRECT_URL_APPLE,
    get_apple_oauth_client,
)

router = APIRouter()

router.include_router(
    fastapi_users.get_auth_router(auth_backend, requires_verification=True), prefix="/auth/jwt", tags=["auth"]
)

router.include_router(
    fastapi_users.get_cookie_router(cookie_backend, requires_verification=True), prefix="/auth/cookie", tags=["auth"]
)

router.include_router(
    fastapi_users.get_register_router(UserRead, UserCreate),
    prefix="/auth",
    tags=["auth"],
)
router.include_router(
    fastapi_users.get_reset_password_router(),
    prefix="/auth",
    tags=["auth"],
)
router.include_router(
    fastapi_users.get_cookie_verify_router(cookie_backend),
    prefix="/auth",
    tags=["auth"],
)
router.include_router(
    fastapi_users.get_users_router(UserRead, UserUpdate),
    prefix="/users",
    tags=["users"],
)
router.include_router(
    fastapi_users.get_oauth_router(
        google_oauth_client, cookie_backend, SECRET, REDIRECT_URL, associate_by_email=True, is_verified_by_default=True
    ),
    prefix="/auth/google",
    tags=["auth"],
)

router.include_router(
    fastapi_users.get_oauth_router_mobile(
        google_oauth_client,
        auth_backend,
        SECRET,
        REDIRECT_URL_EXTENSION,
        is_verified_by_default=True,
        associate_by_email=True,
    ),
    prefix="/auth/mobile",
    tags=["auth"],
)


router.include_router(
    fastapi_users.get_one_tap_oauth_router(
        google_oauth_client, cookie_backend, associate_by_email=True, is_verified_by_default=True
    ),
    prefix="/auth/google",
    tags=["auth"],
)
