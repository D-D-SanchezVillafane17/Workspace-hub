"""Entrada a la cabaña: registro, inicio y cierre de sesión."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User
from ..schemas import LoginIn, RegisterIn, UserOut
from ..security import current_user, end_session, hash_password, start_session, verify_password
from ..seed import claim_orphans, seed_database

router = APIRouter(prefix="/api/auth", tags=["cabañas"])


def _client_key(request: Request, username: str) -> str:
    host = request.client.host if request.client else "?"
    return f"{host}|{username}"


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterIn, request: Request, response: Response, db: Session = Depends(get_db)):
    if db.scalar(select(User.id).where(User.username == payload.username)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Ese nombre de campista ya tiene cabaña")
    first = not db.scalar(select(func.count()).select_from(User))
    user = User(
        username=payload.username,
        display_name=payload.display_name or payload.username,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    # La primera cabaña hereda lo que había en la Fase 1; las demás llegan amuebladas.
    inherited = first and claim_orphans(db, user.id)
    if not inherited and request.app.state.settings.seed:
        seed_database(db, user.id)
    start_session(db, request, response, user)
    return user


@router.post("/login", response_model=UserOut)
def login(payload: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    throttle = request.app.state.login_throttle
    key = _client_key(request, payload.username)
    if throttle.blocked(key):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Demasiados intentos. Espera unos minutos.")
    user = db.scalar(select(User).where(User.username == payload.username))
    if not verify_password(payload.password, user.password_hash if user else None):
        throttle.fail(key)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Nombre o contraseña incorrectos")
    throttle.clear(key)
    start_session(db, request, response, user)
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    end_session(db, request, response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user
