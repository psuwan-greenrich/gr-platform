"""User management and camera assignment (super-admin only)."""
import asyncio
import json
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from . import queries
from .access import require_admin
from .config import settings
from .db import get_db
from .models import Camera, User
from .security import hash_password

router = APIRouter(prefix="/api/v1", dependencies=[Depends(require_admin)])


class NewUser(BaseModel):
    username: str = Field(pattern=r"^[a-z0-9_.-]{3,32}$")
    password: str = Field(min_length=10, max_length=128)

    @field_validator("username")
    @classmethod
    def not_reserved(cls, value: str) -> str:
        if value in ("admin", settings.admin_user.lower(), settings.mediamtx_user.lower()):
            raise ValueError("that username is reserved")
        return value


class UserChange(BaseModel):
    enabled: bool | None = None
    password: str | None = Field(default=None, min_length=10, max_length=128)


class Assignment(BaseModel):
    camera_id: int
    role: Literal["viewer", "operator"]


async def get_user(user_id: int, db) -> User:
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(404, "user not found")
    return user


@router.get("/roles")
async def roles(db=Depends(get_db)):
    return [dict(row) for row in (await db.execute(text(queries.ROLES))).mappings()]


@router.get("/users")
async def list_users(db=Depends(get_db)):
    rows = [dict(row) for row in (await db.execute(text(queries.USER_LIST))).mappings()]
    for row in rows:
        if isinstance(row["cameras"], str):  # driver without a JSON codec
            row["cameras"] = json.loads(row["cameras"])
    return rows


@router.post("/users", status_code=201)
async def create_user(body: NewUser, db=Depends(get_db)):
    user = User(username=body.username, password_hash=await asyncio.to_thread(hash_password, body.password))
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:
        raise HTTPException(409, "that username already exists")
    return {"id": user.id, "username": user.username}


@router.patch("/users/{user_id}", status_code=204)
async def change_user(user_id: int, body: UserChange, db=Depends(get_db)):
    user = await get_user(user_id, db)
    if body.password:
        user.password_hash = await asyncio.to_thread(hash_password, body.password)
    if body.enabled is not None:
        user.enabled = body.enabled
    user.token_version += 1  # ends this user's sessions
    await db.commit()


@router.delete("/users/{user_id}", status_code=204)
async def delete_user(user_id: int, db=Depends(get_db)):
    await db.delete(await get_user(user_id, db))
    await db.commit()


@router.put("/users/{user_id}/cameras", status_code=204)
async def set_cameras(user_id: int, body: list[Assignment], db=Depends(get_db)):
    """Replace all of a user's camera assignments in one transaction."""
    await get_user(user_id, db)
    wanted = {a.camera_id: a.role for a in body}
    found = set(await db.scalars(select(Camera.id).where(Camera.id.in_(list(wanted)))))
    if found != set(wanted):
        raise HTTPException(422, "unknown camera id")
    await db.execute(text(queries.CLEAR_ASSIGNMENTS), {"user_id": user_id})
    for camera_id, role in wanted.items():
        await db.execute(text(queries.ASSIGN), {"user_id": user_id, "camera_id": camera_id, "role": role})
    await db.commit()
