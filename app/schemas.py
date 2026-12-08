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


class NewsEdition(BaseModel):
    category: NewsCategory
    label: str
    live: bool
    items: list[NewsItem]
