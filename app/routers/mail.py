"""Mi Correo: buzón IMAP propio de cada cabaña (Gmail / Outlook)."""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import MailAccount, User
from ..schemas import MailConnectIn, MailFilter, MailInbox, MailMessage, MailStatus
from ..security import current_user
from ..services.mail import MailError, apply_filter, check_login, fetch_inbox, parse_keywords

router = APIRouter(prefix="/api/mail", tags=["mi correo"])


def _account(db: Session, user: User) -> MailAccount | None:
    return db.scalar(select(MailAccount).where(MailAccount.user_id == user.id))


@router.get("", response_model=MailStatus)
def mail_status(db: Session = Depends(get_db), user: User = Depends(current_user)):
    acc = _account(db, user)
    if acc is None:
        return MailStatus(connected=False)
    return MailStatus(connected=True, provider=acc.provider, email=acc.email, keywords=acc.keywords)


@router.put("", response_model=MailStatus)
async def connect_mail(payload: MailConnectIn, request: Request, db: Session = Depends(get_db),
                       user: User = Depends(current_user)):
    factory = request.app.state.imap_factory
    try:
        await asyncio.to_thread(check_login, factory, payload.provider, payload.email, payload.app_password)
    except MailError as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
    secret = request.app.state.secret_box.encrypt(payload.app_password)
    acc = _account(db, user)
    if acc is None:
        acc = MailAccount(user_id=user.id, provider=payload.provider, email=payload.email,
                          secret=secret, keywords=payload.keywords)
        db.add(acc)
    else:
        acc.provider, acc.email, acc.secret, acc.keywords = payload.provider, payload.email, secret, payload.keywords
    db.commit()
    return MailStatus(connected=True, provider=acc.provider, email=acc.email, keywords=acc.keywords)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def disconnect_mail(db: Session = Depends(get_db), user: User = Depends(current_user)):
    acc = _account(db, user)
    if acc is not None:
        db.delete(acc)
        db.commit()


@router.get("/inbox", response_model=MailInbox)
async def inbox(request: Request, filter: MailFilter = "todos", db: Session = Depends(get_db),
                user: User = Depends(current_user)):
    acc = _account(db, user)
    if acc is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Aún no conectas tu buzón")
    password = request.app.state.secret_box.decrypt(acc.secret)
    try:
        envelopes = await asyncio.to_thread(
            fetch_inbox, request.app.state.imap_factory, acc.provider, acc.email, password,
            parse_keywords(acc.keywords),
        )
    except MailError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc
    chosen = apply_filter(envelopes, filter)
    return MailInbox(
        email=acc.email, filter=filter, total=len(envelopes),
        messages=[MailMessage(**{f: getattr(e, f) for f in MailMessage.model_fields}) for e in chosen],
    )
