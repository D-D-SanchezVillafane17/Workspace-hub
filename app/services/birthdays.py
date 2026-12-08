"""Cálculo de cumpleaños (maneja el 29 de febrero)."""
from __future__ import annotations

import calendar
from datetime import date


def birthday_in_year(birthday: date, year: int) -> date:
    if birthday.month == 2 and birthday.day == 29 and not calendar.isleap(year):
        return date(year, 2, 28)
    return date(year, birthday.month, birthday.day)


def next_birthday(birthday: date, today: date) -> date:
    candidate = birthday_in_year(birthday, today.year)
    if candidate < today:
        candidate = birthday_in_year(birthday, today.year + 1)
    return candidate
