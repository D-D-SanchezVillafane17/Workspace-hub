"""Tablero de corcho: post-its del horario universitario."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..security import current_user_id
from ..models import ScheduleNote
from ..schemas import ScheduleCreate, ScheduleOut, ScheduleUpdate

router = APIRouter(prefix="/api/schedule", tags=["horario"])


def _get(db: Session, note_id: int, uid: int) -> ScheduleNote:
    note = db.get(ScheduleNote, note_id)
    if note is None or note.user_id != uid:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Post-it no encontrado")
    return note


def _slot(db: Session, day: int, start: str, uid: int) -> list[ScheduleNote]:
    stmt = (
        select(ScheduleNote)
        .where(ScheduleNote.user_id == uid, ScheduleNote.day_of_week == day, ScheduleNote.start_time == start)
        .order_by(ScheduleNote.stack_order, ScheduleNote.id)
    )
    return list(db.scalars(stmt))


def _next_order(db: Session, day: int, start: str, uid: int) -> int:
    current = db.scalar(
        select(func.max(ScheduleNote.stack_order)).where(
            ScheduleNote.user_id == uid, ScheduleNote.day_of_week == day, ScheduleNote.start_time == start
        )
    )
    return 0 if current is None else current + 1


@router.get("", response_model=list[ScheduleOut])
def list_notes(day: int | None = Query(default=None, ge=0, le=6), db: Session = Depends(get_db), uid: int = Depends(current_user_id)):
    stmt = select(ScheduleNote).where(ScheduleNote.user_id == uid).order_by(
        ScheduleNote.day_of_week, ScheduleNote.start_time, ScheduleNote.stack_order, ScheduleNote.id
    )
    if day is not None:
        stmt = stmt.where(ScheduleNote.day_of_week == day)
    return list(db.scalars(stmt))


@router.post("", response_model=ScheduleOut, status_code=status.HTTP_201_CREATED)
def create_note(payload: ScheduleCreate, db: Session = Depends(get_db), uid: int = Depends(current_user_id)):
    note = ScheduleNote(**payload.model_dump(), user_id=uid)
    # El post-it nuevo se pega encima de la pila: los demás bajan un puesto.
    for existing in _slot(db, payload.day_of_week, payload.start_time, uid):
        existing.stack_order += 1
    note.stack_order = 0
    db.add(note)
    db.commit()
    db.refresh(note)
    return note


@router.get("/{note_id}", response_model=ScheduleOut)
def get_note(note_id: int, db: Session = Depends(get_db), uid: int = Depends(current_user_id)):
    return _get(db, note_id, uid)


@router.patch("/{note_id}", response_model=ScheduleOut)
def update_note(note_id: int, payload: ScheduleUpdate, db: Session = Depends(get_db), uid: int = Depends(current_user_id)):
    note = _get(db, note_id, uid)
    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    start = changes.get("start_time", note.start_time)
    end = changes.get("end_time", note.end_time)
    if end <= start:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "La hora de fin debe ser posterior a la de inicio")
    moved = changes.get("day_of_week", note.day_of_week) != note.day_of_week or start != note.start_time
    for key, value in changes.items():
        setattr(note, key, value)
    if moved:
        note.stack_order = _next_order(db, note.day_of_week, note.start_time, uid)
    db.commit()
    db.refresh(note)
    return note


@router.post("/{note_id}/send-to-back", response_model=list[ScheduleOut])
def send_to_back(note_id: int, db: Session = Depends(get_db), uid: int = Depends(current_user_id)):
    """Levanta la hoja superior y la coloca al fondo de su pila."""
    note = _get(db, note_id, uid)
    stack = _slot(db, note.day_of_week, note.start_time, uid)
    stack.remove(note)
    stack.append(note)
    for index, item in enumerate(stack):
        item.stack_order = index
    db.commit()
    return _slot(db, note.day_of_week, note.start_time, uid)


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(note_id: int, db: Session = Depends(get_db), uid: int = Depends(current_user_id)):
    db.delete(_get(db, note_id, uid))
    db.commit()
