from typing import Union

from auth.anon_users.serializer import AnonymousUserRead
from auth.models import User
from auth.roles.base_roles_repo import BaseRolesRepo
from config import PlanConfig, BasePlanConfig


class Roles:
    def __init__(self, role_repo: BaseRolesRepo):
        self.role_repo = role_repo

    def _create_plan_config(self, user_id: str, plan: BasePlanConfig) -> BasePlanConfig:
        plan.set_plan_max_unit(plan.max_units)
        config = self.role_repo.get_user_custom_config(user_id=user_id, plan=plan.supported_roles[0])
        unit_config = self.role_repo.get_unit_usage_config(user_id=user_id) or {}

        if config:
            merged_config = {**config, **unit_config}
            return BasePlanConfig(**merged_config, name=plan.supported_roles[0])

        # Create a new dictionary with the plan's data
        plan_dict = plan.dict()

        merged_config = {**plan_dict, **unit_config}
        return BasePlanConfig(**merged_config)

    def get_user_plan(
        self, user: Union[AnonymousUserRead, User], plan_config: PlanConfig, is_anon_user
    ) -> BasePlanConfig:
        user_roles = user.roles if not is_anon_user else [user.role]
        plan = plan_config.free
        if any(role in plan_config.enterprise.supported_roles for role in user_roles):
            plan = plan_config.enterprise

        elif any(role in plan_config.pro.supported_roles for role in user_roles):
            plan = plan_config.pro

        elif any(role in plan_config.premium.supported_roles for role in user_roles):
            plan = plan_config.premium

        elif any(role in plan_config.free.supported_roles for role in user_roles):
            plan = plan_config.free

        return self._create_plan_config(str(user.id), plan)

    def initialize_user(self, user: Union[AnonymousUserRead, User], plan_config: PlanConfig):
        is_anon_user = isinstance(user, AnonymousUserRead)
        user_id = str(user.id)
        user_plan = self.get_user_plan(user, plan_config, is_anon_user)
        return is_anon_user, user_id, user_plan
