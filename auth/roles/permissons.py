from enum import Enum
from typing import Union, List

from fastapi import Depends, HTTPException
from starlette import status

from auth.models import User
from auth.roles.base_roles_repo import BaseRolesRepo
from auth.roles.mongo_roles_repo import MongoDBRolesRepo
from auth.user_manager import current_active_user
from cache.base_cache import BaseCache
from cache.cache import get_local_client
from cache.local_cache import LocalCacheBackend
from database.db import get_db


class ErrorCode(str, Enum):
    USER_DOES_HAVE_PERMISSION = "USER DOES HAVE REQUIRED PERMISSION"


class PermissionCheck:
    def __init__(self, role_repo: BaseRolesRepo, cache: BaseCache):
        self.role_repo = role_repo
        self.cache = cache

    async def _update_cache(self):
        all_roles = await self.role_repo.get_all_roles()
        for role in all_roles:
            await self.cache.set(str(role["roleName"]), role["permissions"])

    async def _get_permissions_from_cache(self, user_roles: List[str]):
        user_permissions = []
        for role in user_roles:
            try:
                role_permissions = await self.cache.get(str(role))
            except KeyError:
                await self._update_cache()
                return None

            user_permissions.extend(role_permissions)

        return set(user_permissions)

    async def _get_user_permissions(self, user_roles: List[str]):
        roles_info = await self.role_repo.get_roles(user_roles)
        user_permissions = []
        for role in roles_info:
            user_permissions.extend(role["permissions"])
        return set(user_permissions)

    def permission_check(self, permissions: Union[str, List[str]]):
        if isinstance(permissions, str):
            permissions = [permissions.lower()]

        if isinstance(permissions, list):
            permissions = [_permission.lower() for _permission in permissions]

        async def _permission_check(current_user: User = Depends(current_active_user)):
            user_roles = current_user.roles
            user_permissions = await self._get_permissions_from_cache(user_roles)

            if user_permissions is None:
                user_permissions = await self._get_user_permissions(user_roles)

            has_permission = set(permissions).issubset(user_permissions)
            if not has_permission:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=ErrorCode.USER_DOES_HAVE_PERMISSION,
                )

        return _permission_check

    async def _assign_role_helper(self, user: dict, plan: str, role_hierarchy: list[str]):
        plan = plan.lower()
        user_roles = user.get("roles", [])

        try:
            remove_up_to_index = role_hierarchy.index(plan)
        except ValueError:
            return None

        for role in role_hierarchy[:remove_up_to_index]:
            if role in user_roles:
                user_roles.remove(role)

        if plan not in user_roles:
            user_roles.append(plan)

        return user_roles

    @staticmethod
    def get_role_hierarchy(plan: str):
        if plan.lower().startswith("api"):
            return ["api_enterprise", "api_premium", "api_free"]
        else:
            return ["enterprise", "pro", "premium", "basic"]

    async def assign_role(self, user_id: str, plan: str):
        user = await self.role_repo.get_user_by_id(user_id)
        role_hierarchy = self.get_role_hierarchy(plan)

        user_roles = await self._assign_role_helper(user, plan, role_hierarchy)
        return await self.role_repo.assign_role(user_id, user_roles)

    async def assign_mobile_role(self, user_id: str, plan: str):
        user = await self.role_repo.get_mobile_user_by_id(user_id)
        role_hierarchy = self.get_role_hierarchy(plan)

        user_roles = await self._assign_role_helper(user, plan, role_hierarchy)
        return await self.role_repo.assign_mobile_role(user_id, user_roles)


role_repo = MongoDBRolesRepo(get_db())
permission = PermissionCheck(role_repo=role_repo, cache=LocalCacheBackend(get_local_client()))
permission_check = permission.permission_check
