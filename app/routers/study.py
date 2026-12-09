"""Mi IA: guía de estudio con la API key del usuario o en modo local."""
from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..data.facts import FACTS
from ..database import get_db
from ..models import AIProfile, Event, Note, User
from ..schemas import AIAnswer, AIAskIn, AIConfigIn, AIStatus
from ..security import current_user
from ..services.study import (
    DEFAULT_MODELS, ExamPin, NoteText, StudyError, ask_provider, build_user_message, local_answer, related_notes,
)

router = APIRouter(prefix="/api/ai", tags=["mi ia"])


def _profile(db: Session, user: User) -> AIProfile | None:
    return db.scalar(select(AIProfile).where(AIProfile.user_id == user.id))


def _status(profile: AIProfile | None, request: Request) -> AIStatus:
    if profile is None:
        return AIStatus(provider="local", model=DEFAULT_MODELS["local"], has_key=False)
    hint = ""
    if profile.secret:
        key = request.app.state.secret_box.decrypt(profile.secret)
        hint = f"…{key[-4:]}" if len(key) >= 8 else "…"
    return AIStatus(provider=profile.provider, model=profile.model or DEFAULT_MODELS[profile.provider],
                    has_key=bool(profile.secret), key_hint=hint)


@router.get("", response_model=AIStatus)
def ai_status(request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return _status(_profile(db, user), request)


@router.put("", response_model=AIStatus)
def configure_ai(payload: AIConfigIn, request: Request, db: Session = Depends(get_db),
                 user: User = Depends(current_user)):
    profile = _profile(db, user)
    if profile is None:
        profile = AIProfile(user_id=user.id)
        db.add(profile)
    switching = profile.provider != payload.provider
    profile.provider = payload.provider
    profile.model = payload.model
    if payload.provider == "local":
        profile.secret = None
    elif payload.api_key:
        profile.secret = request.app.state.secret_box.encrypt(payload.api_key)
    elif switching or not profile.secret:
        # Una key de otro proveedor no sirve: hay que escribir la nueva.
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Escribe la API key de ese proveedor")
    db.commit()
    return _status(profile, request)


def _user_notes(db: Session, user: User, payload: AIAskIn) -> list[NoteText]:
    stmt = select(Note).where(Note.user_id == user.id).order_by(Note.updated_at.desc())
    if payload.note_ids:
        stmt = stmt.where(Note.id.in_(payload.note_ids))
    elif payload.tag:
        stmt = stmt.where(Note.tag == payload.tag.strip().lower())
    return [NoteText(n.title, n.body, n.tag) for n in db.scalars(stmt.limit(60))]


def _upcoming_exams(db: Session, user: User) -> list[ExamPin]:
    today = date.today()
    rows = db.scalars(select(Event).where(
        Event.user_id == user.id, Event.date >= today, Event.date <= today + timedelta(days=45),
        Event.kind == "examen",
    ).order_by(Event.date))
    return [ExamPin(e.title, e.date, e.kind) for e in rows]


@router.post("/ask", response_model=AIAnswer)
async def ask(payload: AIAskIn, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    profile = _profile(db, user)
    notes = _user_notes(db, user, payload)
    if profile is None or profile.provider == "local" or not profile.secret:
        answer, sources = local_answer(payload.mode, payload.prompt, notes, _upcoming_exams(db, user), FACTS)
        return AIAnswer(provider="local", model=DEFAULT_MODELS["local"], answer=answer, sources=sources)

    context = notes if payload.mode == "resumir" else related_notes(notes, payload.prompt)
    if payload.mode == "resumir" and not context:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No hay hojas en tu cuaderno para resumir")
    key = request.app.state.secret_box.decrypt(profile.secret)
    model = profile.model or DEFAULT_MODELS[profile.provider]
    try:
        text = await ask_provider(profile.provider, model, key, build_user_message(payload.mode, payload.prompt, context),
                                  transport=request.app.state.ai_transport)
    except StudyError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc
    return AIAnswer(provider=profile.provider, model=model, answer=text, sources=[n.title for n in context])
