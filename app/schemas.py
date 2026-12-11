"""Esquemas Pydantic v2 de entrada/salida."""
from __future__ import annotations

import datetime as dt
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator, model_validator

HHMM = Annotated[str, Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$", examples=["08:00"])]
OptHHMM = Annotated[str, Field(pattern=r"^(([01]\d|2[0-3]):[0-5]\d)?$")]

ScheduleKind = Literal["clase", "tarea", "examen", "laboratorio", "otro"]
PostitColor = Literal["amarillo", "rosa", "celeste", "verde", "naranja"]
EventKind = Literal["cumple", "actividad", "examen", "libre"]
TabColor = Literal["musgo", "arcilla", "mostaza", "lago", "ciruela"]
PaperKind = Literal["rayado", "cuadriculado"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


def _strip(v: object) -> object:
    return v.strip() if isinstance(v, str) else v


# ---------- Horario / post-its ----------
class ScheduleBase(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    detail: str = Field(default="", max_length=2000)
    kind: ScheduleKind = "clase"
    day_of_week: int = Field(ge=0, le=6)
    start_time: HHMM
    end_time: HHMM
    location: str = Field(default="", max_length=120)
    color: PostitColor = "amarillo"

    _s = field_validator("title", "detail", "location", mode="before")(_strip)

    @model_validator(mode="after")
    def _check_times(self):
        if self.end_time <= self.start_time:
            raise ValueError("La hora de fin debe ser posterior a la de inicio")
        return self


class ScheduleCreate(ScheduleBase):
    pass


class ScheduleUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    detail: str | None = Field(default=None, max_length=2000)
    kind: ScheduleKind | None = None
    day_of_week: int | None = Field(default=None, ge=0, le=6)
    start_time: HHMM | None = None
    end_time: HHMM | None = None
    location: str | None = Field(default=None, max_length=120)
    color: PostitColor | None = None


class ScheduleOut(ORM, ScheduleBase):
    id: int
    stack_order: int

    @model_validator(mode="after")
    def _check_times(self):  # no revalidar al serializar
        return self


# ---------- Almanaque ----------
class EventBase(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    date: dt.date
    kind: EventKind = "actividad"
    time: OptHHMM = ""
    location: str = Field(default="", max_length=120)
    description: str = Field(default="", max_length=4000)

    _s = field_validator("title", "location", "description", mode="before")(_strip)


class EventCreate(EventBase):
    pass


class EventUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    date: dt.date | None = None
    kind: EventKind | None = None
    time: OptHHMM | None = None
    location: str | None = Field(default=None, max_length=120)
    description: str | None = Field(default=None, max_length=4000)


class EventOut(ORM, EventBase):
    id: int


class CalendarPin(BaseModel):
    date: dt.date
    kind: EventKind
    title: str
    time: str = ""
    location: str = ""
    description: str = ""
    source: Literal["event", "person"]
    ref_id: int
    emoji: str
    days_until: int | None = None


# ---------- Cuaderno ----------
class NoteBase(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    body: str = Field(default="", max_length=50_000)
    tag: str = Field(default="general", min_length=1, max_length=40)
    color: TabColor = "musgo"
    paper: PaperKind = "rayado"

    _s = field_validator("title", "tag", mode="before")(_strip)

    @field_validator("tag")
    @classmethod
    def _lower_tag(cls, v: str) -> str:
        return v.lower()


class NoteCreate(NoteBase):
    pass


class NoteUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    body: str | None = Field(default=None, max_length=50_000)
    tag: str | None = Field(default=None, min_length=1, max_length=40)
    color: TabColor | None = None
    paper: PaperKind | None = None

    @field_validator("tag")
    @classmethod
    def _lower_tag(cls, v: str | None) -> str | None:
        return v.strip().lower() if v else v


class NoteOut(ORM, NoteBase):
    id: int
    created_at: dt.datetime
    updated_at: dt.datetime

    @field_serializer("created_at", "updated_at")
    def _as_utc(self, value: dt.datetime) -> str:
        # SQLite no guarda la zona horaria: los valores se escribieron en UTC.
        if value.tzinfo is None:
            value = value.replace(tzinfo=dt.timezone.utc)
        return value.isoformat()


class TagCount(BaseModel):
    tag: str
    count: int
    color: TabColor


# ---------- Bitácora de personas ----------
class PersonBase(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    nickname: str = Field(default="", max_length=60)
    birthday: dt.date | None = None
    likes: str = Field(default="", max_length=4000)
    facts: str = Field(default="", max_length=4000)
    emblem: str = Field(default="🌲", min_length=1, max_length=16)
    emblem_label: str = Field(default="", max_length=60)

    _s = field_validator("name", "nickname", "likes", "facts", "emblem", "emblem_label", mode="before")(_strip)


class PersonCreate(PersonBase):
    pass


class PersonUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    nickname: str | None = Field(default=None, max_length=60)
    birthday: dt.date | None = None
    likes: str | None = Field(default=None, max_length=4000)
    facts: str | None = Field(default=None, max_length=4000)
    emblem: str | None = Field(default=None, min_length=1, max_length=16)
    emblem_label: str | None = Field(default=None, max_length=60)


class PersonOut(ORM, PersonBase):
    id: int
    photo_url: str | None = None
    next_birthday: dt.date | None = None
    days_until_birthday: int | None = None
    turning_age: int | None = None


# ---------- Rincón de sabiduría ----------
FactCategory = Literal["cuantica", "universo", "cultura"]
NewsCategory = Literal["ciberseguridad", "ciencia", "actualidad"]


class Fact(BaseModel):
    id: int
    category: FactCategory
    title: str
    text: str
    source: str


class NewsItem(BaseModel):
    title: str
    link: str
    summary: str
    source: str
    published: str = ""
    image: str = ""


class NewsEdition(BaseModel):
    category: NewsCategory
    label: str
    live: bool
    items: list[NewsItem]


def _utc(value: dt.datetime) -> str:
    """SQLite pierde la zona horaria: las fechas se guardaron en UTC."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=dt.timezone.utc)
    return value.isoformat()


# ---------- Fase 2: cabañas multiusuario ----------
Username = Annotated[str, Field(min_length=3, max_length=24, pattern=r"^[A-Za-z0-9_.-]+$")]


def _password_bytes(v: str) -> str:
    if len(v.encode("utf-8")) > 72:
        raise ValueError("La contraseña no puede superar 72 bytes")
    return v


class RegisterIn(BaseModel):
    username: Username
    password: str = Field(min_length=8, max_length=72)
    display_name: str = Field(default="", max_length=40)

    _s = field_validator("display_name", mode="before")(_strip)
    _p = field_validator("password")(_password_bytes)

    @field_validator("username", mode="before")
    @classmethod
    def _lower(cls, v: object) -> object:
        return v.strip().lower() if isinstance(v, str) else v


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=24)
    password: str = Field(min_length=1, max_length=72)

    _p = field_validator("password")(_password_bytes)

    @field_validator("username", mode="before")
    @classmethod
    def _lower(cls, v: object) -> object:
        return v.strip().lower() if isinstance(v, str) else v


class UserOut(ORM):
    id: int
    username: str
    display_name: str


# ---------- Mi Correo (IMAP) ----------
MailProvider = Literal["gmail", "outlook"]
MailFilter = Literal["todos", "universidad", "importantes", "no_leidos"]


class MailConnectIn(BaseModel):
    provider: MailProvider
    email: str = Field(min_length=5, max_length=160, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    app_password: str = Field(min_length=4, max_length=200)
    keywords: str = Field(default="universidad, .edu, curso, examen, profesor, matrícula", max_length=300)

    _s = field_validator("email", "keywords", mode="before")(_strip)

    @field_validator("app_password", mode="before")
    @classmethod
    def _nospaces(cls, v: object) -> object:
        # Google muestra la contraseña de aplicación en bloques: "abcd efgh ijkl mnop".
        return "".join(v.split()) if isinstance(v, str) else v


class MailStatus(BaseModel):
    connected: bool
    provider: MailProvider | None = None
    email: str | None = None
    keywords: str = ""


class MailMessage(BaseModel):
    uid: str
    sender: str
    sender_email: str
    subject: str
    date: dt.datetime | None
    unread: bool
    important: bool
    university: bool


class MailInbox(BaseModel):
    email: str
    filter: MailFilter
    total: int
    messages: list[MailMessage]


# ---------- Mi IA (guía de estudio) ----------
AIProvider = Literal["local", "anthropic", "openai", "gemini"]
AIMode = Literal["explicar", "resumir", "ayuda"]
ModelName = Annotated[str, Field(max_length=80, pattern=r"^[A-Za-z0-9._:-]*$")]


class AIConfigIn(BaseModel):
    provider: AIProvider
    model: ModelName = ""
    api_key: str | None = Field(default=None, max_length=300)

    @field_validator("api_key", mode="before")
    @classmethod
    def _blank(cls, v: object) -> object:
        if isinstance(v, str):
            v = v.strip()
            return v or None
        return v


class AIStatus(BaseModel):
    provider: AIProvider
    model: str
    has_key: bool
    key_hint: str = ""


class AIAskIn(BaseModel):
    mode: AIMode
    prompt: str = Field(default="", max_length=4000)
    tag: str | None = Field(default=None, max_length=40)
    note_ids: list[int] = Field(default_factory=list, max_length=30)

    _s = field_validator("prompt", mode="before")(_strip)

    @model_validator(mode="after")
    def _needs_prompt(self) -> "AIAskIn":
        if self.mode != "resumir" and not self.prompt:
            raise ValueError("Escribe tu pregunta para la guía")
        return self


class AIAnswer(BaseModel):
    provider: AIProvider
    model: str
    answer: str
    sources: list[str] = Field(default_factory=list)


# ---------- Fogata: amigos, chat y archivos ----------
FriendState = Literal["ninguna", "amigos", "enviada", "recibida"]


class CamperOut(BaseModel):
    id: int
    username: str
    display_name: str
    relation: FriendState = "ninguna"
    unread: int = 0


class FriendsOut(BaseModel):
    friends: list[CamperOut]
    incoming: list[CamperOut]
    outgoing: list[CamperOut]


class FriendRequestIn(BaseModel):
    username: str = Field(min_length=1, max_length=24)

    @field_validator("username", mode="before")
    @classmethod
    def _lower(cls, v: object) -> object:
        return v.strip().lstrip("@").lower() if isinstance(v, str) else v


class ChatIn(BaseModel):
    body: str = Field(min_length=1, max_length=2000)

    _s = field_validator("body", mode="before")(_strip)


class SharedFileOut(BaseModel):
    id: int
    name: str
    media_type: str
    size: int
    url: str
    is_image: bool


class SharedNoteOut(BaseModel):
    title: str
    body: str
    tag: str


class ChatMessageOut(BaseModel):
    id: int
    sender_id: int
    recipient_id: int
    mine: bool
    body: str
    file: SharedFileOut | None = None
    note: SharedNoteOut | None = None
    created_at: dt.datetime

    @field_serializer("created_at")
    def _ser_created(self, value: dt.datetime) -> str:
        return _utc(value)


# ---------- Calificaciones por curso ----------
Score = Annotated[float, Field(ge=0, le=20)]


class GradeItemIn(BaseModel):
    code: str = Field(min_length=1, max_length=12)
    label: str = Field(min_length=1, max_length=60)
    weight: float = Field(gt=0, le=100)
    score: Score | None = None

    _s = field_validator("code", "label", mode="before")(_strip)

    @field_validator("code")
    @classmethod
    def _upper(cls, v: str) -> str:
        return v.upper()


class GradeBookIn(BaseModel):
    course: str = Field(min_length=1, max_length=120)
    items: list[GradeItemIn] = Field(min_length=1, max_length=12)

    _s = field_validator("course", mode="before")(_strip)

    @model_validator(mode="after")
    def _check(self) -> "GradeBookIn":
        codes = [i.code for i in self.items]
        if len(set(codes)) != len(codes):
            raise ValueError("Cada rubro debe tener un código distinto")
        if abs(sum(i.weight for i in self.items) - 100) > 0.01:
            raise ValueError("Los pesos deben sumar 100%")
        return self


class GradeSummary(BaseModel):
    accumulated: float          # puntos ya asegurados sobre 20
    graded_weight: float        # % evaluado
    average: float | None       # promedio de lo evaluado
    final_code: str
    final_weight: float
    needed_final: float | None  # nota mínima en el examen final (None si ya está rendido)
    status: Literal["aprobado", "desaprobado", "en_curso", "imposible"]
    message: str


class GradeBookOut(BaseModel):
    course: str
    saved: bool
    pass_mark: float
    items: list[GradeItemIn]
    summary: GradeSummary


# ---------- Resumen de hoy ----------
class BriefingClass(BaseModel):
    id: int
    title: str
    start_time: str
    end_time: str
    location: str
    kind: str


class BriefingMail(BaseModel):
    connected: bool
    ok: bool = True
    unread: int = 0
    university_unread: int = 0
    important_unread: int = 0
    error: str | None = None


class Briefing(BaseModel):
    date: dt.date
    weekday: int
    classes: list[BriefingClass]
    today_pins: list[CalendarPin]
    birthdays: list[CalendarPin]
    mail: BriefingMail
