import json
import time
from typing import Dict, Any, Optional, List, Tuple, cast

import jwt
from httpx_oauth.exceptions import GetIdEmailError
from jwcrypto import jwk
from fastapi import HTTPException
from httpx_oauth.oauth2 import BaseOAuth2, GetAccessTokenError, OAuth2Token

AUTHORIZE_ENDPOINT = "https://appleid.apple.com/auth/authorize"
ACCESS_TOKEN_ENDPOINT = "https://appleid.apple.com/auth/token"
REVOKE_TOKEN_ENDPOINT = "https://appleid.apple.com/auth/revoke"
APPLE_PUBLIC_KEY_URL = "https://appleid.apple.com/auth/keys"
BASE_SCOPES = ["name", "email"]


def generate_apple_client_secret(key_id: str, issuer_id: str, bundle_id: str, private_key: str) -> str:
    # JWT Header
    header = {"alg": "ES256", "kid": key_id}

    # JWT Payload
    payload = {
        "iss": issuer_id,
        "iat": int(time.time()),
        "exp": int(time.time()) + 3600,
        "aud": "https://appleid.apple.com",
        "sub": bundle_id,
    }

    key = f"""-----BEGIN PRIVATE KEY-----
{private_key}
-----END PRIVATE KEY-----"""

    token = jwt.encode(payload, key, algorithm="ES256", headers=header)
    return token


class AppleOAuth2(BaseOAuth2[Dict[str, Any]]):
    def __init__(
        self,
        config: Any,
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        scopes: Optional[List[str]] = BASE_SCOPES,
        name="apple",
        device_type: str = "mobile",
    ):
        super().__init__(
            client_id,
            client_secret,
            AUTHORIZE_ENDPOINT,
            ACCESS_TOKEN_ENDPOINT,
            ACCESS_TOKEN_ENDPOINT,
            REVOKE_TOKEN_ENDPOINT,
            name=name,
            base_scopes=scopes,
        )
        self.client_id = config.auth.apple_bundle_id if device_type == "mobile" else config.auth.apple_service_id
        self.device_type = device_type
        self.config = config

    @property
    def get_apple_oauth_client(self):
        client_secret = generate_apple_client_secret(
            self.config.auth.apple_key_id,
            self.config.auth.apple_issuer_id,
            self.client_id,
            self.config.auth.apple_private_key,
        )
        return self.client_id, client_secret

    async def get_access_token(self, code: str, redirect_uri: str, code_verifier: Optional[str] = None):
        client_id, client_secret = self.get_apple_oauth_client
        async with self.get_httpx_client() as client:
            data = {
                "grant_type": "authorization_code",
                "redirect_uri": redirect_uri,
                "code": code,
                "client_id": client_id,
                "client_secret": client_secret,
            }

            if code_verifier:
                data.update({"code_verifier": code_verifier})

            response = await client.post(
                self.access_token_endpoint,
                data=data,
                headers=self.request_headers,
            )

            data = cast(Dict[str, Any], response.json())
            if response.status_code >= 400:
                raise GetAccessTokenError(data)
            return OAuth2Token(data)

    async def get_apple_public_keys(self):
        async with self.get_httpx_client() as client:
            response = await client.get(APPLE_PUBLIC_KEY_URL)
            if response.status_code >= 400:
                raise GetIdEmailError(response.json())
            data = cast(Dict[str, Any], response.json())
            return data["keys"]

    async def get_id_email(self, token: str) -> Tuple[str, Optional[str]]:
        keys = await self.get_apple_public_keys()
        for key_data in keys:
            jwk_key = jwk.JWK.from_json(json.dumps(key_data))
            pem_key = jwk_key.export_to_pem(private_key=False, password=None).decode('utf-8')

            try:
                decoded_token = jwt.decode(token, pem_key, algorithms=["RS256"], audience=self.client_id)
                user_email = decoded_token.get("email")
                email_verified = decoded_token.get("email_verified")
                user_id = decoded_token["sub"]

                if not user_email or not email_verified:
                    raise HTTPException(status_code=400, detail="A verified email is required")

                return user_id, user_email

            except jwt.PyJWTError:
                continue

        raise HTTPException(status_code=400, detail="Invalid token")
