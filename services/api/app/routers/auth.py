from __future__ import annotations

import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import create_token, decode_token, verify_password
from app.models.identity import Role, Student, Faculty, User, UserRole
from app.models.institution import Institution
from app.services.audit import log_audit, log_security_event
from app.services.deps import CurrentUserContext, get_current_user

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


@router.post("/login")
async def login(payload: LoginRequest, request: Request, db: AsyncSession = Depends(get_db)):
    req_id = getattr(request.state, "request_id", None)
    email = payload.email.strip().lower()
    user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()

    if user is None or not verify_password(payload.password, user.password_hash):
        await log_security_event(
            db,
            event_type="LOGIN_FAILED",
            description=f"Failed login attempt for email domain={email.split('@')[-1]}",
            severity="low",
            institution_id=user.institution_id if user else None,
            user_id=user.id if user else None,
            request_id=req_id,
        )
        await db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    if not user.is_active or user.status != "active":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is not active")

    roles = list(
        (
            await db.execute(
                select(Role.code).join(UserRole, UserRole.role_id == Role.id).where(UserRole.user_id == user.id)
            )
        ).scalars().all()
    )
    user.last_login_at = datetime.now(timezone.utc)
    claims = {"roles": roles, "institution_id": str(user.institution_id) if user.institution_id else None}
    access_token, _, access_exp = create_token(str(user.id), "access", extra_claims=claims)
    refresh_token, _, _ = create_token(str(user.id), "refresh", extra_claims={"roles": roles})

    await log_audit(
        db,
        action="AUTH_LOGIN",
        entity_type="user",
        actor_user_id=user.id,
        institution_id=user.institution_id,
        entity_id=str(user.id),
        request_id=req_id,
    )
    await db.commit()

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_at": access_exp.isoformat(),
        "user": {
            "id": str(user.id),
            "email": user.email,
            "full_name": user.full_name,
            "roles": roles,
            "institution_id": str(user.institution_id) if user.institution_id else None,
        },
    }


@router.post("/refresh")
async def refresh(payload: RefreshRequest, db: AsyncSession = Depends(get_db)):
    try:
        decoded = decode_token(payload.refresh_token, expected_type="refresh")
        user_id = uuid.UUID(decoded["sub"])
    except (ValueError, KeyError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token")

    user = await db.get(User, user_id)
    if user is None or not user.is_active or user.status != "active":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account inactive")

    roles = list(
        (
            await db.execute(
                select(Role.code).join(UserRole, UserRole.role_id == Role.id).where(UserRole.user_id == user.id)
            )
        ).scalars().all()
    )
    claims = {"roles": roles, "institution_id": str(user.institution_id) if user.institution_id else None}
    access_token, _, access_exp = create_token(str(user.id), "access", extra_claims=claims)
    new_refresh, _, _ = create_token(str(user.id), "refresh", extra_claims={"roles": roles})
    return {
        "access_token": access_token,
        "refresh_token": new_refresh,
        "token_type": "bearer",
        "expires_at": access_exp.isoformat(),
    }


@router.post("/logout")
async def logout(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    await log_audit(
        db,
        action="AUTH_LOGOUT",
        entity_type="user",
        actor_user_id=ctx.user.id,
        institution_id=ctx.institution_id,
        entity_id=str(ctx.user.id),
        request_id=ctx.request_id,
    )
    await db.commit()
    return {"status": "logged_out"}


@router.get("/me")
async def me(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    inst = await db.get(Institution, ctx.institution_id) if ctx.institution_id else None
    student = (await db.execute(select(Student).where(Student.user_id == ctx.user.id))).scalar_one_or_none()
    faculty = (await db.execute(select(Faculty).where(Faculty.user_id == ctx.user.id))).scalar_one_or_none()
    return {
        "id": str(ctx.user.id),
        "email": ctx.user.email,
        "full_name": ctx.user.full_name,
        "roles": sorted(ctx.roles),
        "institution": (
            {"id": str(inst.id), "name": inst.name, "code": inst.code, "timezone": inst.timezone}
            if inst else None
        ),
        "student_profile": (
            {
                "id": str(student.id),
                "roll_number": student.roll_number,
                "enrollment_number": student.enrollment_number,
                "admission_year": student.admission_year,
                "non_biometric_approved": student.non_biometric_approved,
            }
            if student else None
        ),
        "faculty_profile": (
            {
                "id": str(faculty.id),
                "employee_code": faculty.employee_code,
                "designation": faculty.designation,
            }
            if faculty else None
        ),
    }
