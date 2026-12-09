"""Cuaderno de notas de campo con búsqueda instantánea."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..security import current_user_id
from ..models import Note
from ..schemas import NoteCreate, NoteOut, NoteUpdate, TagCount

router = APIRouter(prefix="/api/notes", tags=["cuaderno"])


def _get(db: Session, note_id: int, uid: int) -> Note:
    note = db.get(Note, note_id)
    if note is None or note.user_id != uid:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Nota no encontrada")
    return note


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


@router.get("", response_model=list[NoteOut])
def list_notes(
    q: str | None = Query(default=None, max_length=120),
    tag: str | None = Query(default=None, max_length=40),
    db: Session = Depends(get_db), uid: int = Depends(current_user_id),
):
    stmt = select(Note).where(Note.user_id == uid).order_by(Note.updated_at.desc(), Note.id.desc())
    if tag:
        stmt = stmt.where(Note.tag == tag.strip().lower())
    if q and q.strip():
        for word in q.split():
            pattern = f"%{_escape_like(word.lower())}%"
            stmt = stmt.where(
                or_(
                    func.lower(Note.title).like(pattern, escape="\\"),
                    func.lower(Note.body).like(pattern, escape="\\"),
                    func.lower(Note.tag).like(pattern, escape="\\"),
                )
            )
    return list(db.scalars(stmt))


@router.get("/tags", response_model=list[TagCount])
def list_tags(db: Session = Depends(get_db), uid: int = Depends(current_user_id)):
    rows = db.execute(
        select(Note.tag, func.count(Note.id), func.min(Note.color)).where(Note.user_id == uid).group_by(Note.tag).order_by(Note.tag)
    )
    return [TagCount(tag=tag, count=count, color=color) for tag, count, color in rows]


@router.post("", response_model=NoteOut, status_code=status.HTTP_201_CREATED)
def create_note(payload: NoteCreate, db: Session = Depends(get_db), uid: int = Depends(current_user_id)):
    note = Note(**payload.model_dump(), user_id=uid)
    db.add(note)
    db.commit()
    db.refresh(note)
    return note


@router.get("/{note_id}", response_model=NoteOut)
def get_note(note_id: int, db: Session = Depends(get_db), uid: int = Depends(current_user_id)):
    return _get(db, note_id, uid)


@router.patch("/{note_id}", response_model=NoteOut)
def update_note(note_id: int, payload: NoteUpdate, db: Session = Depends(get_db), uid: int = Depends(current_user_id)):
    note = _get(db, note_id, uid)
    for key, value in payload.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(note, key, value)
    db.commit()
    db.refresh(note)
    return note


@router.delete("/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(note_id: int, db: Session = Depends(get_db), uid: int = Depends(current_user_id)):
    db.delete(_get(db, note_id, uid))
    db.commit()
