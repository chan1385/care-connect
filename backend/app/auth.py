"""Verify Supabase sign-in tokens and load the caller's role and care teams."""

from functools import lru_cache
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg import Connection

from .config import get_settings
from .db import get_db
from .permissions import Membership, Viewer

bearer = HTTPBearer(auto_error=False)


@lru_cache
def _jwks_client(url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(f"{url.rstrip('/')}/auth/v1/.well-known/jwks.json", cache_keys=True)


def decode_token(token: str) -> dict:
    settings = get_settings()
    try:
        if settings.supabase_jwt_secret:
            return jwt.decode(token, settings.supabase_jwt_secret, algorithms=["HS256"], audience=settings.jwt_audience)
        key = _jwks_client(settings.supabase_url).get_signing_key_from_jwt(token)
        return jwt.decode(token, key, algorithms=["ES256", "RS256"], audience=settings.jwt_audience)
    except jwt.PyJWTError as e:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Your sign-in has expired. Please sign in again.") from e


def get_viewer(
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: Annotated[Connection, Depends(get_db)],
) -> Viewer:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in to continue.")
    claims = decode_token(creds.credentials)
    user_id = claims.get("sub")
    profile = db.execute(
        """
        select p.id::text, p.role::text, pa.id::text as participant_id
        from public.profiles p
        left join public.participants pa on pa.account_id = p.id
        where p.id = %s
        """,
        (user_id,),
    ).fetchone()
    if profile is None or profile["role"] == "PENDING":
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Your account is waiting for an administrator to give you access."
        )
    team = db.execute(
        "select participant_id::text, role::text from public.care_team_members where user_id = %s", (user_id,)
    ).fetchall()
    return Viewer(
        id=profile["id"],
        role=profile["role"],
        participant_id=profile["participant_id"],
        care_team=tuple(Membership(r["participant_id"], r["role"]) for r in team),
    )


ViewerDep = Annotated[Viewer, Depends(get_viewer)]
DbDep = Annotated[Connection, Depends(get_db)]


def audit(db: Connection, viewer: Viewer, action: str, entity_type: str, entity_id: str) -> None:
    db.execute(
        "insert into public.audit_logs (user_id, action, entity_type, entity_id) values (%s, %s, %s, %s)",
        (viewer.id, action, entity_type, entity_id),
    )
