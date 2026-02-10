from typing import Optional, List

from cachetools import TTLCache
from fastapi import APIRouter, status, Query, Depends
from fastapi_users.router.oauth import OAuth2AuthorizeResponse

from fastapi_users.router.common import ErrorCode, ErrorModel

from fastapi import HTTPException

from auth.anon_users.zotero_user_repo import ZoteroRepo
from auth.custom_oauth.zotero_oauth_client import (
    REQUEST_ENDPOINT,
    AUTHORIZE_ENDPOINT,
    ACCESS_TOKEN_ENDPOINT,
    ZoteroModel,
    ZoteroResponse,
    get_zotero_oauth_client,
)

oauth_states = TTLCache(maxsize=1000, ttl=180)


def get_oauth_router_zotero(
    zotero_repo: ZoteroRepo,
    redirect_url: Optional[str] = None,
) -> APIRouter:
    from auth.helper import current_active_or_anonymous_user
    from auth.models import User

    """Generate a router with the OAuth routes."""
    router = APIRouter()
    callback_route_name = f"oauth:zotero.callback"

    @router.get(
        "/authorize",
        name=f"oauth:zotero.authorize",
        response_model=OAuth2AuthorizeResponse,
    )
    async def authorize(
        scopes: List[str] = Query(None),
        user: User = Depends(current_active_or_anonymous_user()),
        oauth_client=Depends(get_zotero_oauth_client),
    ) -> OAuth2AuthorizeResponse:
        user_id = str(user.id)
        fetch_response = oauth_client.fetch_request_token(REQUEST_ENDPOINT)
        await zotero_repo.save_one_time_cred(user_id, fetch_response)

        authorization_url = oauth_client.authorization_url(AUTHORIZE_ENDPOINT, scopes=scopes)
        return OAuth2AuthorizeResponse(authorization_url=authorization_url)

    @router.get(
        "/callback",
        name=callback_route_name,
        responses={
            status.HTTP_400_BAD_REQUEST: {
                "model": ErrorModel,
                "content": {
                    "application/json": {
                        "examples": {
                            "INVALID_STATE_TOKEN": {
                                "summary": "Invalid state token.",
                                "value": None,
                            },
                            ErrorCode.LOGIN_BAD_CREDENTIALS: {
                                "summary": "User is inactive.",
                                "value": {"detail": ErrorCode.LOGIN_BAD_CREDENTIALS},
                            },
                        }
                    }
                },
            },
        },
        response_model=ZoteroResponse,
    )
    async def callback(
        oauth_token: str,
        oauth_verifier: str,
        user: User = Depends(current_active_or_anonymous_user()),
        oauth_client=Depends(get_zotero_oauth_client),
    ):
        user_id = str(user.id)
        oauth_credentials = await zotero_repo.get_one_time_cred(user_id) or {}
        oauth_token_secret = oauth_client.validate_oauth(oauth_token=oauth_token, oauth_credentials=oauth_credentials)

        redirect_response = f"${redirect_url}?oauth_token={oauth_token}&oauth_verifier={oauth_verifier}&oauth_token_secret={oauth_token_secret}"
        oauth_client.parse_authorization_response(redirect_response)

        try:
            access_token_info = oauth_client.fetch_access_token(ACCESS_TOKEN_ENDPOINT)
        except Exception as e:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid OAuth token")

        token_info = ZoteroModel(zotero_user_id=access_token_info.pop('userID'), **access_token_info)
        await zotero_repo.save_access_token(user_id, token_info.dict())
        return ZoteroResponse(**token_info.dict())

    @router.get("/me", response_model=ZoteroResponse)
    async def zotero_auth_status(user: User = Depends(current_active_or_anonymous_user())):
        token_info = await zotero_repo.get_access_token(str(user.id))
        if token_info:
            return ZoteroResponse(access_key=str(token_info.get("_id")), **token_info)
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="No Zotero account associated with this user"
            )

    @router.delete("/me")
    async def zotero_disconnect(user: User = Depends(current_active_or_anonymous_user())):
        await zotero_repo.delete_user_cred(str(user.id))
        return {"message": "Zotero account disconnected"}

    return router
