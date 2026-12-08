"""Rincón de sabiduría: datos curiosos y Gaceta del Campamento."""
from __future__ import annotations

import random

from fastapi import APIRouter, HTTPException, Query, Request, status

from ..data.facts import FACTS
from ..schemas import Fact, FactCategory, NewsCategory, NewsEdition

router = APIRouter(tags=["rincon"])

FACT_LABELS = {"cuantica": "Física Cuántica", "universo": "Astronomía y Universo", "cultura": "Cultura General"}


@router.get("/api/facts", response_model=list[Fact])
def list_facts(category: FactCategory | None = None):
    return [f for f in FACTS if category is None or f["category"] == category]


@router.get("/api/facts/random", response_model=Fact)
def random_fact(category: FactCategory | None = None, exclude: int | None = Query(default=None, ge=1)):
    pool = [f for f in FACTS if (category is None or f["category"] == category) and f["id"] != exclude]
    if not pool:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No quedan fichas en ese cajón")
    return random.choice(pool)


@router.get("/api/news", response_model=NewsEdition)
async def news(request: Request, category: NewsCategory = "ciberseguridad", limit: int = Query(default=9, ge=1, le=30)):
    return await request.app.state.news.edition(category, limit)
