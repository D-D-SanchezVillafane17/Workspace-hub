"""Almanaque de pared: eventos y pines (incluye cumpleaños de la bitácora)."""
from __future__ import annotations

import calendar as pycal
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Event, Person
from ..schemas import CalendarPin, EventCreate, EventOut, EventUpdate
from ..services.birthdays import birthday_in_year

router = APIRouter(tags=["almanaque"])

EMOJI = {"cumple": "🎂", "actividad": "⛺", "examen": "📚", "libre": "🎸"}


def _get(db: Session, event_id: int) -> Event:
    event = db.get(Event, event_id)
    if event is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Evento no encontrado")
    return event


def _pins_between(db: Session, start: date, end: date) -> list[CalendarPin]:
    """Pines de eventos y cumpleaños con fecha en [start, end]."""
    pins: list[CalendarPin] = []
    events = db.scalars(
        select(Event).where(Event.date >= start, Event.date <= end).order_by(Event.date, Event.time)
    )
    for ev in events:
        pins.append(
            CalendarPin(
                date=ev.date, kind=ev.kind, title=ev.title, time=ev.time, location=ev.location,
                description=ev.description, source="event", ref_id=ev.id, emoji=EMOJI[ev.kind],
            )
        )
    for person in db.scalars(select(Person).where(Person.birthday.is_not(None))):
        for year in range(start.year, end.year + 1):
            when = birthday_in_year(person.birthday, year)
            if start <= when <= end:
                age = year - person.birthday.year
                pins.append(
                    CalendarPin(
                        date=when, kind="cumple", title=f"Cumpleaños de {person.name}",
                        description=f"Cumple {age} años. {person.emblem} {person.likes}".strip(),
                        source="person", ref_id=person.id, emoji=EMOJI["cumple"],
                    )
                )
    pins.sort(key=lambda p: (p.date, p.time or "99:99"))
    return pins


@router.get("/api/calendar", response_model=list[CalendarPin])
def month_pins(
    year: int = Query(ge=1900, le=2200),
    month: int = Query(ge=1, le=12),
    db: Session = Depends(get_db),
):
    last = pycal.monthrange(year, month)[1]
    return _pins_between(db, date(year, month, 1), date(year, month, last))


@router.get("/api/calendar/upcoming", response_model=list[CalendarPin])
def upcoming(days: int = Query(default=30, ge=1, le=366), db: Session = Depends(get_db)):
    today = date.today()
    return _pins_between(db, today, today + timedelta(days=days))


@router.get("/api/events", response_model=list[EventOut])
def list_events(
    year: int | None = Query(default=None, ge=1900, le=2200),
    month: int | None = Query(default=None, ge=1, le=12),
    db: Session = Depends(get_db),
):
    stmt = select(Event).order_by(Event.date, Event.time)
    if year is not None and month is not None:
        last = pycal.monthrange(year, month)[1]
        stmt = stmt.where(Event.date >= date(year, month, 1), Event.date <= date(year, month, last))
    return list(db.scalars(stmt))


@router.post("/api/events", response_model=EventOut, status_code=status.HTTP_201_CREATED)
def create_event(payload: EventCreate, db: Session = Depends(get_db)):
    event = Event(**payload.model_dump())
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


@router.get("/api/events/{event_id}", response_model=EventOut)
def get_event(event_id: int, db: Session = Depends(get_db)):
    return _get(db, event_id)


@router.patch("/api/events/{event_id}", response_model=EventOut)
def update_event(event_id: int, payload: EventUpdate, db: Session = Depends(get_db)):
    event = _get(db, event_id)
    for key, value in payload.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(event, key, value)
    db.commit()
    db.refresh(event)
    return event


@router.delete("/api/events/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_event(event_id: int, db: Session = Depends(get_db)):
    db.delete(_get(db, event_id))
    db.commit()
