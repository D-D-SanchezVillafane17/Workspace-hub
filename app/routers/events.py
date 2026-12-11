"""Almanaque de pared: eventos y pines (incluye cumpleaños de la bitácora)."""
from __future__ import annotations

import calendar as pycal
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..security import current_user_id
from ..models import Event, Person
from ..schemas import CalendarPin, EventCreate, EventOut, EventUpdate
from ..services.birthdays import birthday_in_year

router = APIRouter(tags=["almanaque"])

EMOJI = {"cumple": "🎂", "actividad": "⛺", "examen": "📚", "libre": "🎸"}


def _get(db: Session, event_id: int, uid: int) -> Event:
    event = db.get(Event, event_id)
    if event is None or event.user_id != uid:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Evento no encontrado")
    return event


def _pins_between(db: Session, start: date, end: date, uid: int, today: date | None = None) -> list[CalendarPin]:
    """Pines de eventos y cumpleaños con fecha en [start, end].

    Los cumpleaños se derivan de la ficha de cada persona en cada consulta: crear,
    editar o borrar el contacto actualiza su pin anual sin copias guardadas. Un
    evento manual de cumpleaños que repite el de una ficha se omite (sin duplicados).
    """
    today = today or date.today()
    pins: list[CalendarPin] = []
    people = list(db.scalars(select(Person).where(Person.user_id == uid, Person.birthday.is_not(None))))
    events = db.scalars(
        select(Event).where(Event.user_id == uid, Event.date >= start, Event.date <= end).order_by(Event.date, Event.time)
    )
    for ev in events:
        if ev.kind == "cumple" and any(
            birthday_in_year(p.birthday, ev.date.year) == ev.date and p.name.lower() in ev.title.lower() for p in people
        ):
            continue
        pins.append(
            CalendarPin(
                date=ev.date, kind=ev.kind, title=ev.title, time=ev.time, location=ev.location,
                description=ev.description, source="event", ref_id=ev.id, emoji=EMOJI[ev.kind],
                days_until=(ev.date - today).days,
            )
        )
    for person in people:
        for year in range(start.year, end.year + 1):
            when = birthday_in_year(person.birthday, year)
            if start <= when <= end:
                age = year - person.birthday.year
                pins.append(
                    CalendarPin(
                        date=when, kind="cumple", title=f"Cumpleaños de {person.name}",
                        description=f"Cumple {age} años. {person.emblem} {person.likes}".strip(),
                        source="person", ref_id=person.id, emoji=EMOJI["cumple"], days_until=(when - today).days,
                    )
                )
    pins.sort(key=lambda p: (p.date, p.time or "99:99"))
    return pins


@router.get("/api/calendar", response_model=list[CalendarPin])
def month_pins(
    year: int = Query(ge=1900, le=2200),
    month: int = Query(ge=1, le=12),
    db: Session = Depends(get_db), uid: int = Depends(current_user_id),
):
    last = pycal.monthrange(year, month)[1]
    return _pins_between(db, date(year, month, 1), date(year, month, last), uid)


@router.get("/api/calendar/upcoming", response_model=list[CalendarPin])
def upcoming(days: int = Query(default=30, ge=1, le=366), db: Session = Depends(get_db), uid: int = Depends(current_user_id)):
    today = date.today()
    return _pins_between(db, today, today + timedelta(days=days), uid)


@router.get("/api/events", response_model=list[EventOut])
def list_events(
    year: int | None = Query(default=None, ge=1900, le=2200),
    month: int | None = Query(default=None, ge=1, le=12),
    db: Session = Depends(get_db), uid: int = Depends(current_user_id),
):
    stmt = select(Event).where(Event.user_id == uid).order_by(Event.date, Event.time)
    if year is not None and month is not None:
        last = pycal.monthrange(year, month)[1]
        stmt = stmt.where(Event.date >= date(year, month, 1), Event.date <= date(year, month, last))
    return list(db.scalars(stmt))


@router.post("/api/events", response_model=EventOut, status_code=status.HTTP_201_CREATED)
def create_event(payload: EventCreate, db: Session = Depends(get_db), uid: int = Depends(current_user_id)):
    event = Event(**payload.model_dump(), user_id=uid)
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


@router.get("/api/events/{event_id}", response_model=EventOut)
def get_event(event_id: int, db: Session = Depends(get_db), uid: int = Depends(current_user_id)):
    return _get(db, event_id, uid)


@router.patch("/api/events/{event_id}", response_model=EventOut)
def update_event(event_id: int, payload: EventUpdate, db: Session = Depends(get_db), uid: int = Depends(current_user_id)):
    event = _get(db, event_id, uid)
    for key, value in payload.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(event, key, value)
    db.commit()
    db.refresh(event)
    return event


@router.delete("/api/events/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_event(event_id: int, db: Session = Depends(get_db), uid: int = Depends(current_user_id)):
    db.delete(_get(db, event_id, uid))
    db.commit()
