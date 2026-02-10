from datetime import datetime
from typing import Optional

import httpx
from httpx_oauth.clients.google import PROFILE_ENDPOINT
from pydantic import BaseModel, Field
from starlette.requests import Request

from auth.models import User


class ProfileModel(BaseModel):
    user_id: str
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    profile_image_url: Optional[str] = None
    profession: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class EditorMigrationModel(BaseModel):
    user_id: str
    document_id: str
    document_prompt: Optional[str] = None
    is_starred: Optional[bool] = False
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    editor_state: Optional[dict] = None


class RegistrationCallback:
    def __init__(self):
        from database.db import get_db

        self.db = get_db()
        self.profile_collection = self.db["profile"]
        self.user_collection = self.db["User"]
        self.writer_collection = self.db["writer_collection"]
        self.writer_migration_collection = self.db["writer_migration_collection"]
        self.password_reset_collection = self.db["password_reset_tracking"]

    @staticmethod
    async def get_google_profile_info(user: User) -> ProfileModel:
        try:
            token = user.oauth_accounts[0].access_token
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    PROFILE_ENDPOINT,
                    params={"personFields": "emailAddresses,names,photos"},
                    headers={"Authorization": f"Bearer {token}"},
                )
                data = response.json()

                names = data.get("names", [{}])[0]
                first_name = names.get("givenName", None)
                last_name = names.get("familyName", None)
                profile_image_url = next(
                    (photo["url"] for photo in data.get("photos", []) if photo.get("metadata", {}).get("primary")), None
                )
        except Exception as e:
            pass

        profile = ProfileModel(
            user_id=str(user.id), first_name=first_name, last_name=last_name, profile_image_url=profile_image_url
        )
        return profile

    async def create_user_profile(self, user: User, request: Optional[Request] = None):
        if request.headers.get('Content-Type') != 'application/json':
            profile = await self.get_google_profile_info(user)
        else:
            payload = await request.json()
            profile = ProfileModel(
                user_id=str(user.id),
                first_name=payload.get("first_name"),
                last_name=payload.get("last_name"),
                profession=payload.get("profession"),
            )

        self.profile_collection.insert_one(profile.dict())
        return profile

    async def migrate_user_editors(self, user):
        user_email = user.email
        cursor = self.writer_migration_collection.find({"email": user_email})
        migrated_editors = []

        async for old_editor in cursor:
            new_editor = {
                "user_id": str(user.id),
                "document_id": old_editor.get("document_id"),
                "created_at": old_editor.get("created_at"),
                "updated_at": old_editor.get("updated_at"),
                "editor_state": old_editor.get("editor_state"),
            }
            await self.writer_collection.insert_one(new_editor)
            migrated_editors.append(new_editor)

        if not migrated_editors:
            return None

        return migrated_editors

    async def rate_limit_password_reset_request(self, user: User):
        """
        Track password reset requests and limit to 10 per day per user.
        Returns True if the request is allowed, False if rate limited.
        """
        today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        reset_tracking = await self.password_reset_collection.find_one({"user_id": str(user.id)})

        if reset_tracking is None:
            await self.password_reset_collection.insert_one(
                {"user_id": str(user.id), "last_reset_date": today, "daily_count": 1}
            )
            return True

        if reset_tracking["last_reset_date"] < today:
            await self.password_reset_collection.update_one(
                {"user_id": str(user.id)}, {"$set": {"last_reset_date": today, "daily_count": 1}}
            )
            return True

        if reset_tracking["daily_count"] >= 10:
            return False

        await self.password_reset_collection.update_one({"user_id": str(user.id)}, {"$inc": {"daily_count": 1}})

        return True


registration_callback = RegistrationCallback()
