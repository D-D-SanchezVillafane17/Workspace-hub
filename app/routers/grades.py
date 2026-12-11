"""Calificaciones por curso del horario universitario."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import GradeItem
from ..schemas import GradeBookIn, GradeBookOut, GradeItemIn
from ..security import current_user_id
from ..services.grades import DEFAULT_ITEMS, PASS_MARK, summarize

router = APIRouter(prefix="/api/grades", tags=["calificaciones"])


def _key(course: str) -> str:
    return " ".join(course.split()).lower()


def _book(db: Session, uid: int, course: str) -> GradeBookOut:
    rows = list(db.scalars(
        select(GradeItem).where(GradeItem.user_id == uid, GradeItem.course == _key(course)).order_by(GradeItem.position)
    ))
    items = [GradeItemIn(code=r.code, label=r.label, weight=r.weight, score=r.score) for r in rows] or list(DEFAULT_ITEMS)
    return GradeBookOut(course=course.strip(), saved=bool(rows), pass_mark=PASS_MARK, items=items, summary=summarize(items))


@router.get("", response_model=GradeBookOut)
def get_grades(course: str = Query(min_length=1, max_length=120), db: Session = Depends(get_db),
               uid: int = Depends(current_user_id)):
    return _book(db, uid, course)


@router.put("", response_model=GradeBookOut)
def save_grades(payload: GradeBookIn, db: Session = Depends(get_db), uid: int = Depends(current_user_id)):
    key = _key(payload.course)
    db.execute(delete(GradeItem).where(GradeItem.user_id == uid, GradeItem.course == key))
    for pos, item in enumerate(payload.items):
        db.add(GradeItem(user_id=uid, course=key, position=pos, **item.model_dump()))
    db.commit()
    return _book(db, uid, payload.course)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def reset_grades(course: str = Query(min_length=1, max_length=120), db: Session = Depends(get_db),
                 uid: int = Depends(current_user_id)):
    db.execute(delete(GradeItem).where(GradeItem.user_id == uid, GradeItem.course == _key(course)))
    db.commit()
