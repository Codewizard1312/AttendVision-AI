from __future__ import annotations

import uuid
from dataclasses import dataclass
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import decode_token
from app.models.identity import Role, User, UserRole

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass
class CurrentUserContext:
    user: User
    roles: set[str]
    institution_id: uuid.UUID | None
    request_id: str | None = None

    def has_role(self, *allowed: str) -> bool:
        return bool(self.roles.intersection(allowed))

    @property
    def is_super_admin(self) -> bool:
        return "super_admin" in self.roles


async def get_current_user(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> CurrentUserContext:
    if creds is None or not creds.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    try:
        payload = decode_token(creds.credentials, expected_type="access")
        user_id = uuid.UUID(payload["sub"])
    except (ValueError, KeyError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired access token")

    user = await db.get(User, user_id)
    if user is None or not user.is_active or user.status != "active":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account inactive or not found")

    stmt = (
        select(Role.code)
        .join(UserRole, UserRole.role_id == Role.id)
        .where(UserRole.user_id == user.id)
    )
    result = await db.execute(stmt)
    roles = {r for r in result.scalars().all()}

    return CurrentUserContext(
        user=user,
        roles=roles,
        institution_id=user.institution_id,
        request_id=getattr(request.state, "request_id", None),
    )


def require_roles(*allowed_roles: str):
    async def _guard(ctx: CurrentUserContext = Depends(get_current_user)) -> CurrentUserContext:
        if not ctx.has_role(*allowed_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this resource",
            )
        return ctx
    return _guard


def assert_same_tenant(ctx: CurrentUserContext, target_institution_id: uuid.UUID | None) -> None:
    if ctx.is_super_admin:
        return
    if ctx.institution_id is None or target_institution_id != ctx.institution_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cross-institution access denied",
        )
