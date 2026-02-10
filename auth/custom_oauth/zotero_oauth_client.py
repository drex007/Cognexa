from typing import Optional

from fastapi import HTTPException
from pydantic import BaseModel
from requests_oauthlib import OAuth1Session
from starlette import status

from config import get_config, ZOTERO_KEY, ZOTERO_SECRET

REQUEST_ENDPOINT = "https://www.zotero.org/oauth/request"
ACCESS_TOKEN_ENDPOINT = "https://www.zotero.org/oauth/access"
AUTHORIZE_ENDPOINT = "https://www.zotero.org/oauth/authorize"
CALLBACK_ENDPOINT = f"{get_config().client.frontend_url}/settings"


class ZoteroOAuth2(OAuth1Session):
    def __init__(
        self,
        client_id: str,
        client_secret: str,
    ):
        super().__init__(
            client_id,
            client_secret,
            callback_uri=CALLBACK_ENDPOINT,
        )

    @staticmethod
    def validate_oauth(oauth_token: str, oauth_credentials: Optional[dict] = None):
        try:
            oauth_token_secret = oauth_credentials['oauth_token_secret']
        except KeyError:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Session not found or expired")

        if oauth_credentials.get('oauth_token') != oauth_token:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid OAuth state or token mismatch")

        return oauth_token_secret


class ZoteroModel(BaseModel):
    zotero_user_id: str
    username: str
    oauth_token: str
    oauth_token_secret: str


class ZoteroResponse(BaseModel):
    access_key: str
    zotero_user_id: str
    username: str


def get_zotero_oauth_client():
    return ZoteroOAuth2(ZOTERO_KEY, ZOTERO_SECRET)
