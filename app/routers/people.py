"""Bitácora de personas: fichas Polaroid con foto y cumpleaños."""
from __future__ import annotations

import secrets
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..security import current_user_id
from ..models import Person
from ..schemas import PersonCreate, PersonOut, PersonUpdate
from ..services.birthdays import next_birthday

router = APIRouter(prefix="/api/people", tags=["bitacora"])

# Firma de bytes -> extensión. No confiamos en el content-type del cliente.
_SIGNATURES: list[tuple[bytes, str]] = [
    (b"\xff\xd8\xff", ".jpg"),
    (b"\x89PNG\r\n\x1a\n", ".png"),
    (b"GIF87a", ".gif"),
    (b"GIF89a", ".gif"),
]


def _sniff(head: bytes) -> str | None:
    for magic, ext in _SIGNATURES:
        if head.startswith(magic):
            return ext
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return ".webp"
    return None


def _upload_dir(request: Request) -> Path:
    return request.app.state.settings.upload_dir


def _to_out(person: Person, today: date | None = None) -> PersonOut:
    today = today or date.today()
    out = PersonOut.model_validate(person)
    if person.photo_filename:
        out.photo_url = f"/uploads/{person.photo_filename}"
    if person.birthday:
        nxt = next_birthday(person.birthday, today)
        out.next_birthday = nxt
        out.days_until_birthday = (nxt - today).days
        out.turning_age = nxt.year - person.birthday.year
    return out


def _get(db: Session, person_id: int, uid: int) -> Person:
    person = db.get(Person, person_id)
    if person is None or person.user_id != uid:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Persona no encontrada")
    return person


def _remove_photo(request: Request, person: Person) -> None:
    if person.photo_filename:
        path = (_upload_dir(request) / person.photo_filename).resolve()
        if path.parent == _upload_dir(request).resolve() and path.exists():
            path.unlink()
        person.photo_filename = None


@router.get("", response_model=list[PersonOut])
def list_people(db: Session = Depends(get_db), uid: int = Depends(current_user_id)):
    people = db.scalars(select(Person).where(Person.user_id == uid).order_by(Person.name))
    today = date.today()
    result = [_to_out(p, today) for p in people]
    # Primero quien cumple antes: la bitácora mira hacia adelante.
    result.sort(key=lambda p: (p.days_until_birthday is None, p.days_until_birthday or 0, p.name))
    return result


@router.post("", response_model=PersonOut, status_code=status.HTTP_201_CREATED)
def create_person(payload: PersonCreate, db: Session = Depends(get_db), uid: int = Depends(current_user_id)):
    person = Person(**payload.model_dump(), user_id=uid)
    db.add(person)
    db.commit()
    db.refresh(person)
    return _to_out(person)


@router.get("/{person_id}", response_model=PersonOut)
def get_person(person_id: int, db: Session = Depends(get_db), uid: int = Depends(current_user_id)):
    return _to_out(_get(db, person_id, uid))


@router.patch("/{person_id}", response_model=PersonOut)
def update_person(person_id: int, payload: PersonUpdate, db: Session = Depends(get_db), uid: int = Depends(current_user_id)):
    person = _get(db, person_id, uid)
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        if value is None and key != "birthday":
            continue
        setattr(person, key, value)
    db.commit()
    db.refresh(person)
    return _to_out(person)


@router.post("/{person_id}/photo", response_model=PersonOut)
async def upload_photo(
    person_id: int, request: Request, photo: UploadFile = File(...), db: Session = Depends(get_db), uid: int = Depends(current_user_id)
):
    person = _get(db, person_id, uid)
    limit: int = request.app.state.settings.max_upload_bytes
    data = await photo.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "La foto supera el tamaño permitido")
    ext = _sniff(data[:16])
    if ext is None:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Solo se aceptan fotos JPG, PNG, GIF o WEBP")
    folder = _upload_dir(request)
    folder.mkdir(parents=True, exist_ok=True)
    filename = f"p{person.id}-{secrets.token_hex(8)}{ext}"
    (folder / filename).write_bytes(data)
    _remove_photo(request, person)
    person.photo_filename = filename
    db.commit()
    db.refresh(person)
    return _to_out(person)


@router.delete("/{person_id}/photo", response_model=PersonOut)
def delete_photo(person_id: int, request: Request, db: Session = Depends(get_db), uid: int = Depends(current_user_id)):
    person = _get(db, person_id, uid)
    _remove_photo(request, person)
    db.commit()
    return _to_out(person)


@router.delete("/{person_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_person(person_id: int, request: Request, db: Session = Depends(get_db), uid: int = Depends(current_user_id)):
    person = _get(db, person_id, uid)
    _remove_photo(request, person)
    db.delete(person)
    db.commit()
