from typing import Optional, List
import jwt

from fastapi_users.authentication import JWTStrategy

from fastapi_users import models, BaseUserManager, exceptions
from fastapi_users.jwt import generate_jwt, SecretType, decode_jwt


class JWTCustom(JWTStrategy):
    def __init__(
        self,
        secret: SecretType,
        lifetime_seconds: Optional[int],
        refresh_lifetime_seconds: Optional[int],
        token_audience: List[str] = ["fastapi-users:auth"],
        algorithm: str = "HS256",
        public_key: Optional[SecretType] = None,
    ):
        super().__init__(secret, lifetime_seconds, token_audience, algorithm, public_key)
        self.refresh_lifetime_seconds = refresh_lifetime_seconds

    async def read_token(
        self, token: Optional[str], user_manager: BaseUserManager[models.UP, models.ID]
    ) -> Optional[models.UP]:
        if token is None:
            return None

        try:
            data = decode_jwt(token, self.decode_key, self.token_audience, algorithms=[self.algorithm])
            user_id = data.get("sub")
            token_type = data.get("type")

            if user_id is None or token_type == "refresh":
                return None

        except jwt.PyJWTError:
            return None

        try:
            parsed_id = user_manager.parse_id(user_id)
            return await user_manager.get(parsed_id)
        except (exceptions.UserNotExists, exceptions.InvalidID):
            return None

    async def write_token(self, user: models.UP, token_type: str = "access") -> str:
        data = {
            "sub": str(user.id),
            "aud": self.token_audience,
            "type": token_type,
            "roles": user.roles,
        }

        if token_type == "refresh":
            self.lifetime_seconds = self.refresh_lifetime_seconds

        return generate_jwt(data, self.encode_key, self.lifetime_seconds, algorithm=self.algorithm)
