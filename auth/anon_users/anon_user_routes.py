from fastapi import APIRouter, Depends, HTTPException
from starlette.responses import JSONResponse

from auth.anon_users.anon_user_service import UserAnonService
from auth.anon_users.mobile_user_service import MobileUserService
from auth.anon_users.mongo_user_repo import MongoUserRepo
from auth.anon_users.serializer import (
    MobileUserCreate,
    MobileUser,
    MobileUserResponse,
    DeviceType,
    MobileUserProfile,
    LinkedDeviceResponse,
    AnonymousUserResponse,
    AnonymousUser,
)
from auth.helper import current_active_or_anonymous_user
from auth.models import User
from database.db import get_db
from adapters.component import email_client
from config import get_config

config = get_config()

anon_router = APIRouter()
mobile_user_service = MobileUserService(repo=MongoUserRepo(db=get_db()), config=config, email_client=email_client)
anon_user_service = UserAnonService(repo=MongoUserRepo(db=get_db()))


@anon_router.post("/mobile/user", tags=["mobile"], response_model=MobileUserResponse)
async def create_mobile_user(token: MobileUserCreate, device_type: DeviceType = DeviceType.IOS.value):
    """
    Create a mobile user using the device id
    """
    user = MobileUser(device_id=token.device_id, device_type=device_type.value)
    user_id = await mobile_user_service.create_mobile_user(user.dict())
    return MobileUserResponse(user_id=str(user_id))


@anon_router.get("/mobile/user/me", tags=["mobile"], response_model=MobileUserProfile)
async def get_mobile_user(user=Depends(current_active_or_anonymous_user())):
    """
    Get the currently logged in mobile user
    """
    print(f"User in route handler: {user}")
    try:
        user_id = str(user.id)
        user = await mobile_user_service.get_mobile_user(user_id)
        return MobileUserProfile(**user.dict())
    except Exception as e:
        raise HTTPException(status_code=404, detail="User not found")


@anon_router.delete("/mobile/user/me", tags=["mobile"])
async def delete_mobile_account(user: User = Depends(current_active_or_anonymous_user())):
    await mobile_user_service.delete_mobile_user(str(user.id))
    return JSONResponse(content={"message": "User deleted"}, status_code=200)


@anon_router.get("/mobile/link/web_account", tags=["mobile"])
async def link_web_account_to_mobile(email: str, user: User = Depends(current_active_or_anonymous_user())):
    await mobile_user_service.request_verification_code(str(user.id), email)
    return JSONResponse(content={"message": "Verification link sent to your email"}, status_code=200)


@anon_router.get("/mobile/link/verify", tags=["mobile"])
async def verify_web_account_linkage(token: str):
    await mobile_user_service.verify_linkage(token)
    return JSONResponse(content={"message": "Account successfully linked"}, status_code=200)


@anon_router.get("/mobile/link/mobile_account", tags=["mobile"])
async def link_mobile_account_to_web(device_id: str, user: User = Depends(current_active_or_anonymous_user())):
    await mobile_user_service.link_mobile_account(str(user.id), device_id)
    return JSONResponse(content={"message": "Account successfully linked"}, status_code=200)


@anon_router.get("/mobile/linked_device", response_model=LinkedDeviceResponse, tags=["mobile"])
async def get_linked_mobile_device(user: User = Depends(current_active_or_anonymous_user())):
    return await mobile_user_service.get_linked_mobile_device(str(user.id))


@anon_router.get("/create-anon-user", tags=["auth"], response_model=AnonymousUserResponse)
async def create_anonymous_user():
    """
    Create an anonymous user
    """
    user_id = await anon_user_service.create_anon_user(AnonymousUser().dict())
    return {'userId': user_id}
