from fastapi import Response, status

from fastapi_users import models
from fastapi_users.authentication import AuthenticationBackend
from fastapi_users.authentication.strategy import (
    Strategy,
    StrategyDestroyNotSupportedError,
)
from fastapi_users.authentication.transport import (
    TransportLogoutNotSupportedError,
)


class AuthenticationBackendCustom(AuthenticationBackend):
    async def login(self, strategy: Strategy[models.UP, models.ID], user: models.UP) -> Response:
        access_token = await strategy.write_token(user, token_type="access")
        refresh_token = await strategy.write_token(user, token_type="refresh")
        return await self.transport.get_login_response(access_token, refresh_token)

    async def logout(self, strategy: Strategy[models.UP, models.ID], user: models.UP, token: str) -> Response:
        try:
            await strategy.destroy_token(token, user)
        except StrategyDestroyNotSupportedError:
            pass

        try:
            response = await self.transport.get_logout_response()
        except TransportLogoutNotSupportedError:
            response = Response(status_code=status.HTTP_204_NO_CONTENT)

        return response
