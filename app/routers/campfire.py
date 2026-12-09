"""Fogata: amigos, chat por polling ligero y archivos/apuntes compartidos.

También sirve /uploads/{archivo} con control de acceso: las fotos de la
bitácora solo las ve su dueño y los archivos de la fogata solo quien los
envió o los recibió.
"""
from __future__ import annotations

import re
import secrets
import unicodedata
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import ChatMessage, Friendship, Note, Person, SharedFile, User
from ..schemas import (
    CamperOut, ChatIn, ChatMessageOut, FriendRequestIn, FriendsOut, NoteOut, SharedFileOut, SharedNoteOut,
)
from ..security import current_user

router = APIRouter(tags=["fogata"])

HISTORY_LIMIT = 100

# Tipos permitidos: se decide por los bytes (y la extensión solo para formatos de texto/Office).
_OFFICE = {
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
}
_TEXT = {".txt": "text/plain; charset=utf-8", ".md": "text/markdown; charset=utf-8", ".csv": "text/csv; charset=utf-8"}
_IMAGES = [
    (b"\xff\xd8\xff", ".jpg", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", ".png", "image/png"),
    (b"GIF87a", ".gif", "image/gif"),
    (b"GIF89a", ".gif", "image/gif"),
]


def classify_upload(data: bytes, filename: str) -> tuple[str, str] | None:
    """Devuelve (extensión, media type) si el archivo es de un tipo permitido."""
    ext = Path(filename).suffix.lower()
    for magic, img_ext, media in _IMAGES:
        if data.startswith(magic):
            return img_ext, media
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp", "image/webp"
    if data.startswith(b"%PDF-"):
        return ".pdf", "application/pdf"
    if data.startswith(b"PK\x03\x04") and ext in _OFFICE:
        return ext, _OFFICE[ext]
    if ext in _TEXT and b"\x00" not in data:
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            return None
        return ext, _TEXT[ext]
    return None


def clean_filename(name: str | None, fallback_ext: str) -> str:
    base = Path(name or "").name
    base = unicodedata.normalize("NFC", base)
    base = re.sub(r"[\x00-\x1f\x7f/\\:*?\"<>|]+", "", base).strip(" .")
    if not base:
        base = f"archivo{fallback_ext}"
    return base[:120]


# ---------------------------------------------------------------- amigos
def _link(db: Session, a: int, b: int) -> Friendship | None:
    return db.scalar(select(Friendship).where(or_(
        and_(Friendship.requester_id == a, Friendship.addressee_id == b),
        and_(Friendship.requester_id == b, Friendship.addressee_id == a),
    )))


def _relation(link: Friendship | None, me: int) -> str:
    if link is None:
        return "ninguna"
    if link.accepted:
        return "amigos"
    return "enviada" if link.requester_id == me else "recibida"


def _camper(user: User, relation: str = "ninguna", unread: int = 0) -> CamperOut:
    return CamperOut(id=user.id, username=user.username, display_name=user.display_name or user.username,
                     relation=relation, unread=unread)


def _require_friend(db: Session, me: User, friend_id: int) -> User:
    link = _link(db, me.id, friend_id)
    friend = db.get(User, friend_id)
    if friend is None or link is None or not link.accepted:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo puedes hablar con tus amigos de la fogata")
    return friend


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


@router.get("/api/campers", response_model=list[CamperOut])
def search_campers(q: str = Query(min_length=2, max_length=24), db: Session = Depends(get_db),
                   me: User = Depends(current_user)):
    term = _escape_like(q.strip().lstrip("@").lower())
    pattern = f"%{term}%"
    users = db.scalars(
        select(User)
        .where(User.id != me.id, or_(User.username.like(pattern, escape="\\"),
                                     func.lower(User.display_name).like(pattern, escape="\\")))
        .order_by(User.username).limit(12)
    )
    return [_camper(u, _relation(_link(db, me.id, u.id), me.id)) for u in users]


@router.get("/api/friends", response_model=FriendsOut)
def list_friends(db: Session = Depends(get_db), me: User = Depends(current_user)):
    links = db.scalars(select(Friendship).where(
        or_(Friendship.requester_id == me.id, Friendship.addressee_id == me.id)))
    unread = dict(db.execute(
        select(ChatMessage.sender_id, func.count(ChatMessage.id))
        .where(ChatMessage.recipient_id == me.id, ChatMessage.read.is_(False))
        .group_by(ChatMessage.sender_id)
    ).all())
    out = FriendsOut(friends=[], incoming=[], outgoing=[])
    for link in links:
        other_id = link.addressee_id if link.requester_id == me.id else link.requester_id
        other = db.get(User, other_id)
        if other is None:
            continue
        relation = _relation(link, me.id)
        camper = _camper(other, relation, unread.get(other.id, 0) if relation == "amigos" else 0)
        {"amigos": out.friends, "recibida": out.incoming, "enviada": out.outgoing}[relation].append(camper)
    for group in (out.friends, out.incoming, out.outgoing):
        group.sort(key=lambda c: c.display_name.lower())
    return out


@router.post("/api/friends", response_model=CamperOut, status_code=status.HTTP_201_CREATED)
def add_friend(payload: FriendRequestIn, db: Session = Depends(get_db), me: User = Depends(current_user)):
    other = db.scalar(select(User).where(User.username == payload.username))
    if other is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No hay ninguna cabaña con ese nombre")
    if other.id == me.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Ya eres tu propio mejor amigo 🔥")
    link = _link(db, me.id, other.id)
    if link is None:
        db.add(Friendship(requester_id=me.id, addressee_id=other.id))
    elif not link.accepted and link.addressee_id == me.id:
        link.accepted = True  # los dos se invitaron: amistad confirmada
    else:
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya enviaste esa invitación o ya son amigos")
    db.commit()
    return _camper(other, _relation(_link(db, me.id, other.id), me.id))


@router.post("/api/friends/{user_id}/accept", response_model=CamperOut)
def accept_friend(user_id: int, db: Session = Depends(get_db), me: User = Depends(current_user)):
    link = _link(db, me.id, user_id)
    if link is None or link.accepted or link.addressee_id != me.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No tienes una invitación de ese campista")
    link.accepted = True
    db.commit()
    return _camper(db.get(User, user_id), "amigos")


@router.delete("/api/friends/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_friend(user_id: int, db: Session = Depends(get_db), me: User = Depends(current_user)):
    link = _link(db, me.id, user_id)
    if link is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No hay ningún lazo con ese campista")
    db.delete(link)
    db.commit()


# ---------------------------------------------------------------- chat
def _message_out(db: Session, msg: ChatMessage, me: int) -> ChatMessageOut:
    file_out = None
    if msg.file_id:
        f = db.get(SharedFile, msg.file_id)
        if f is not None:
            file_out = SharedFileOut(id=f.id, name=f.original_name, media_type=f.media_type, size=f.size,
                                     url=f"/uploads/{f.stored_name}", is_image=f.media_type.startswith("image/"))
    note_out = None
    if msg.note_title is not None:
        note_out = SharedNoteOut(title=msg.note_title, body=msg.note_body or "", tag=msg.note_tag or "general")
    return ChatMessageOut(id=msg.id, sender_id=msg.sender_id, recipient_id=msg.recipient_id, mine=msg.sender_id == me,
                          body=msg.body, file=file_out, note=note_out, created_at=msg.created_at)


def _post(db: Session, me: User, friend: User, **fields) -> ChatMessageOut:
    msg = ChatMessage(sender_id=me.id, recipient_id=friend.id, **fields)
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return _message_out(db, msg, me.id)


@router.get("/api/chat/{friend_id}", response_model=list[ChatMessageOut])
def conversation(friend_id: int, after: int = Query(default=0, ge=0), db: Session = Depends(get_db),
                 me: User = Depends(current_user)):
    friend = _require_friend(db, me, friend_id)
    between = or_(
        and_(ChatMessage.sender_id == me.id, ChatMessage.recipient_id == friend.id),
        and_(ChatMessage.sender_id == friend.id, ChatMessage.recipient_id == me.id),
    )
    stmt = select(ChatMessage).where(between, ChatMessage.id > after).order_by(ChatMessage.id.desc()).limit(HISTORY_LIMIT)
    messages = list(reversed(list(db.scalars(stmt))))
    db.execute(update(ChatMessage).where(
        ChatMessage.sender_id == friend.id, ChatMessage.recipient_id == me.id, ChatMessage.read.is_(False)
    ).values(read=True))
    db.commit()
    return [_message_out(db, m, me.id) for m in messages]


@router.post("/api/chat/{friend_id}", response_model=ChatMessageOut, status_code=status.HTTP_201_CREATED)
def send_message(friend_id: int, payload: ChatIn, db: Session = Depends(get_db), me: User = Depends(current_user)):
    friend = _require_friend(db, me, friend_id)
    return _post(db, me, friend, body=payload.body)


@router.post("/api/chat/{friend_id}/file", response_model=ChatMessageOut, status_code=status.HTTP_201_CREATED)
async def send_file(friend_id: int, request: Request, file: UploadFile = File(...),
                    caption: str = Form(default="", max_length=500),
                    db: Session = Depends(get_db), me: User = Depends(current_user)):
    friend = _require_friend(db, me, friend_id)
    limit: int = request.app.state.settings.max_share_bytes
    data = await file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "El archivo es demasiado pesado para la fogata")
    if not data:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "El archivo está vacío")
    kind = classify_upload(data, file.filename or "")
    if kind is None:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                            "Solo imágenes, PDF, Word/Excel/PowerPoint o texto (.txt, .md, .csv)")
    ext, media = kind
    folder: Path = request.app.state.settings.upload_dir
    folder.mkdir(parents=True, exist_ok=True)
    stored = f"f{me.id}-{secrets.token_hex(12)}{ext}"
    (folder / stored).write_bytes(data)
    shared = SharedFile(owner_id=me.id, stored_name=stored, original_name=clean_filename(file.filename, ext),
                        media_type=media, size=len(data))
    db.add(shared)
    db.flush()
    return _post(db, me, friend, body=caption.strip(), file_id=shared.id)


@router.post("/api/chat/{friend_id}/note/{note_id}", response_model=ChatMessageOut, status_code=status.HTTP_201_CREATED)
def share_note(friend_id: int, note_id: int, db: Session = Depends(get_db), me: User = Depends(current_user)):
    friend = _require_friend(db, me, friend_id)
    note = db.get(Note, note_id)
    if note is None or note.user_id != me.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Nota no encontrada")
    return _post(db, me, friend, body="", note_title=note.title, note_body=note.body, note_tag=note.tag)


@router.post("/api/chat/messages/{message_id}/save-note", response_model=NoteOut, status_code=status.HTTP_201_CREATED)
def save_shared_note(message_id: int, db: Session = Depends(get_db), me: User = Depends(current_user)):
    msg = db.get(ChatMessage, message_id)
    if msg is None or me.id not in (msg.sender_id, msg.recipient_id) or msg.note_title is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Ese mensaje no trae ningún apunte")
    note = Note(user_id=me.id, title=msg.note_title[:160], body=msg.note_body or "",
                tag=(msg.note_tag or "fogata")[:40], color="arcilla", paper="rayado")
    db.add(note)
    db.commit()
    db.refresh(note)
    return note


# ---------------------------------------------------------------- archivos privados
_SAFE_NAME = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")


@router.get("/uploads/{filename}", include_in_schema=False)
def private_upload(filename: str, request: Request, db: Session = Depends(get_db), me: User = Depends(current_user)):
    if not _SAFE_NAME.match(filename):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Archivo no encontrado")
    folder: Path = request.app.state.settings.upload_dir
    path = (folder / filename).resolve()
    if path.parent != folder.resolve() or not path.is_file():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Archivo no encontrado")

    headers = {"Cache-Control": "private, max-age=3600",
               "Content-Security-Policy": "default-src 'none'; sandbox"}
    person = db.scalar(select(Person).where(Person.photo_filename == filename))
    if person is not None:
        if person.user_id != me.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Archivo no encontrado")
        return FileResponse(path, headers=headers)

    shared = db.scalar(select(SharedFile).where(SharedFile.stored_name == filename))
    allowed = shared is not None and (shared.owner_id == me.id or db.scalar(
        select(ChatMessage.id).where(ChatMessage.file_id == shared.id,
                                     or_(ChatMessage.recipient_id == me.id, ChatMessage.sender_id == me.id)).limit(1)
    ) is not None)
    if not allowed:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Archivo no encontrado")
    inline = shared.media_type.startswith("image/")
    return FileResponse(path, media_type=shared.media_type, filename=shared.original_name,
                        content_disposition_type="inline" if inline else "attachment", headers=headers)
