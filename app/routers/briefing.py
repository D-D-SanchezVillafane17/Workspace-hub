"""Resumen de hoy: clases, pines, cumpleaños cercanos y correo sin leer."""
from __future__ import annotations

import asyncio
from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import MailAccount, ScheduleNote
from ..schemas import Briefing, BriefingClass, BriefingMail
from ..security import current_user_id
from ..services.mail import fetch_inbox, parse_keywords
from .events import _pins_between

router = APIRouter(prefix="/api/briefing", tags=["inicio"])
MAIL_TIMEOUT = 8


async def _mail(request: Request, db: Session, uid: int) -> BriefingMail:
    acc = db.scalar(select(MailAccount).where(MailAccount.user_id == uid))
    if acc is None:
        return BriefingMail(connected=False)
    try:
        password = request.app.state.secret_box.decrypt(acc.secret)
        envelopes = await asyncio.wait_for(asyncio.to_thread(
            fetch_inbox, request.app.state.imap_factory, acc.provider, acc.email, password, parse_keywords(acc.keywords),
        ), MAIL_TIMEOUT)
    except Exception as exc:  # el resumen nunca se bloquea por el correo (MailError, timeout…)
        return BriefingMail(connected=True, ok=False, error=str(exc) or "El buzón no respondió")
    unread = [e for e in envelopes if e.unread]
    return BriefingMail(
        connected=True, unread=len(unread),
        university_unread=sum(e.university for e in unread), important_unread=sum(e.important for e in unread),
    )


@router.get("", response_model=Briefing)
async def briefing(
    request: Request,
    day: date | None = Query(default=None, description="Fecha local del navegador"),
    mail: bool = Query(default=True),
    db: Session = Depends(get_db), uid: int = Depends(current_user_id),
):
    today = day or date.today()
    weekday = today.weekday()
    classes = db.scalars(
        select(ScheduleNote).where(ScheduleNote.user_id == uid, ScheduleNote.day_of_week == weekday)
        .order_by(ScheduleNote.start_time, ScheduleNote.stack_order)
    )
    pins = _pins_between(db, today, today + timedelta(days=7), uid, today)
    return Briefing(
        date=today, weekday=weekday,
        classes=[BriefingClass.model_validate(c, from_attributes=True) for c in classes],
        today_pins=[p for p in pins if p.date == today],
        birthdays=[p for p in pins if p.source == "person" or p.kind == "cumple"],
        mail=await _mail(request, db, uid) if mail else BriefingMail(connected=False),
    )
