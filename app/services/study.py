"""Guía de estudio: modo local integrado (sin red) y proveedores con la API key del usuario.

Cada usuario elige proveedor. Las llamadas van por HTTP directo (httpx) para
hablar igual con Anthropic, OpenAI y Gemini con una sola dependencia, y para
poder inyectar un transporte falso en las pruebas.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from datetime import date

import httpx

DEFAULT_MODELS = {
    "local": "estudio-local",
    "anthropic": "claude-opus-5-5",
    "openai": "gpt-4.1-mini",
    "gemini": "gemini-2.5-flash",
}

# Modelos de Claude que aceptan el respaldo automático del servidor ante un rechazo.
_FALLBACK_MODELS = {"claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5", "claude-fable-5-2", "claude-fable-5-1"}

SYSTEM_PROMPT = (
    "Eres la Guía de Estudio del Campamento Base, una tutora universitaria paciente y cálida. "
    "Respondes siempre en español, con explicaciones claras, ejemplos concretos y pasos ordenados. "
    "Cuando el estudiante comparte sus apuntes, te apoyas en ellos y señalas lo que falte o esté confuso. "
    "Si algo no se puede saber con certeza, lo dices. Usa listas cortas y termina con 2 o 3 preguntas de repaso."
)

MODE_TASKS = {
    "explicar": "Explícame este tema como si fuera la primera vez que lo veo, y luego con más profundidad:",
    "resumir": "Resume mis apuntes: ideas clave, conceptos que debo dominar y preguntas de repaso.",
    "ayuda": "Ayúdame con esta duda o tarea de la universidad (guíame paso a paso, sin hacerla por mí):",
}

MAX_CONTEXT_CHARS = 12000


class StudyError(Exception):
    """Fallo al consultar al proveedor (mensaje apto para el usuario)."""


@dataclass(slots=True)
class NoteText:
    title: str
    body: str
    tag: str


@dataclass(slots=True)
class ExamPin:
    title: str
    when: date
    kind: str


# ---------------------------------------------------------------- texto
_STOP = set("""
a al algo algunas algunos ante antes como con contra cual cuales cuando de del desde donde dos durante e el ella
ellas ellos en entre era es esa esas ese eso esos esta estas este esto estos fue fueron ha hace hacia han hasta hay
la las le les lo los mas más me mi mis muy no nos o para pero poco por porque que qué se ser si sí sin sobre su sus
tambien también tan te tiene tienen todo todos tu tus un una uno unos y ya yo cada otra otro puede pueden según
the of and to in is are for on with that this from by as be it an or at
""".split())


def _fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def _words(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-záéíóúüñ0-9]{3,}", text.lower()) if _fold(w) not in _STOP]


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [p.strip(" -•*\t") for p in parts if len(p.strip(" -•*\t")) > 3]


def key_terms(notes: list[NoteText], top: int = 8) -> list[str]:
    counts: Counter[str] = Counter()
    for n in notes:
        counts.update(_words(f"{n.title} {n.title} {n.body}"))
    return [w for w, _ in counts.most_common(top)]


def summarize_note(note: NoteText, max_sentences: int = 3) -> list[str]:
    sentences = _sentences(note.body)
    if len(sentences) <= max_sentences:
        return sentences
    freq = Counter(_words(f"{note.title} {note.body}"))
    title_words = set(_words(note.title))

    def score(s: str) -> float:
        ws = _words(s)
        if not ws:
            return 0.0
        return sum(freq[w] + (2 if w in title_words else 0) for w in ws) / (len(ws) ** 0.5)

    best = sorted(range(len(sentences)), key=lambda i: score(sentences[i]), reverse=True)[:max_sentences]
    return [sentences[i] for i in sorted(best)]


def related_notes(notes: list[NoteText], query: str, limit: int = 4) -> list[NoteText]:
    terms = {_fold(w) for w in _words(query)}
    if not terms:
        return []
    scored = []
    for n in notes:
        hay = _fold(f"{n.title} {n.title} {n.tag} {n.body}")
        hits = sum(hay.count(t) for t in terms)
        if hits:
            scored.append((hits, n))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [n for _, n in scored[:limit]]


def _snippet(note: NoteText, query: str, width: int = 160) -> str:
    flat = re.sub(r"\s+", " ", note.body).strip()
    folded = _fold(flat)
    for term in (_fold(w) for w in _words(query)):
        at = folded.find(term)
        if at >= 0:
            start = max(0, at - 50)
            return ("…" if start else "") + flat[start:start + width] + ("…" if start + width < len(flat) else "")
    return flat[:width] + ("…" if len(flat) > width else "")


# ---------------------------------------------------------------- modo local
def local_answer(mode: str, prompt: str, notes: list[NoteText], exams: list[ExamPin], facts: list[dict],
                 today: date | None = None) -> tuple[str, list[str]]:
    """Respuesta sin red: organiza lo que ya está en la cabaña del usuario."""
    today = today or date.today()
    lines: list[str] = []
    sources: list[str] = []

    if mode == "resumir":
        if not notes:
            return ("Tu cuaderno no tiene hojas que resumir todavía (o ninguna coincide con el filtro). "
                    "Escribe tus apuntes en el Cuaderno y vuelve a pedírmelo.", [])
        lines.append(f"📒 Resumen de {len(notes)} hoja(s) de tu cuaderno")
        for n in notes:
            sources.append(n.title)
            lines.append("")
            lines.append(f"■ {n.title}  #{n.tag}")
            for s in summarize_note(n):
                lines.append(f"  • {s}")
        terms = key_terms(notes)
        if terms:
            lines += ["", "🔑 Conceptos que conviene dominar: " + ", ".join(terms)]
        lines += ["", "❓ Preguntas de repaso:"]
        for n in notes[:3]:
            lines.append(f"  1. Sin mirar la hoja: ¿qué es lo esencial de «{n.title}»?")
        if len(terms) >= 2:
            lines.append(f"  2. ¿Cómo se relacionan «{terms[0]}» y «{terms[1]}»?")
        lines.append("  3. Escribe un ejemplo propio que no aparezca en tus apuntes.")
        return "\n".join(lines), sources

    found = related_notes(notes, prompt)
    sources = [n.title for n in found]
    terms = {_fold(w) for w in _words(prompt)}
    matching_facts = [f for f in facts if terms and any(t in _fold(f["title"] + " " + f["text"]) for t in terms)][:2]

    if mode == "explicar":
        lines.append(f"🔥 Tema: {prompt}")
        if found:
            lines += ["", "Lo que ya dicen tus apuntes:"]
            lines += [f"  • «{n.title}»: {_snippet(n, prompt)}" for n in found]
        else:
            lines += ["", "No encontré este tema en tu cuaderno. Es buen momento para abrir una hoja nueva."]
        if matching_facts:
            lines += ["", "Del Rincón de sabiduría:"]
            lines += [f"  • {f['title']}: {f['text']}" for f in matching_facts]
        lines += [
            "",
            "Método Feynman para dominarlo:",
            f"  1. Escribe «{prompt}» arriba de una hoja en blanco.",
            "  2. Explícalo con palabras simples, como a alguien de 12 años.",
            "  3. Marca dónde te trabaste: ahí está lo que falta estudiar.",
            "  4. Vuelve a la fuente (libro, clase, apuntes) solo para esas partes.",
            "  5. Simplifica otra vez y crea una analogía propia.",
            "",
            "❓ Para comprobarlo: ¿puedes dar un ejemplo, un contraejemplo y una aplicación real?",
        ]
    else:  # ayuda
        lines.append(f"🧭 Plan para: {prompt}")
        upcoming = sorted((e for e in exams if e.when >= today), key=lambda e: e.when)[:4]
        if upcoming:
            lines += ["", "En tu almanaque se acercan:"]
            for e in upcoming:
                days = (e.when - today).days
                lines.append(f"  • {e.title} — {'hoy' if days == 0 else f'en {days} día(s)'}")
        if found:
            lines += ["", "Hojas de tu cuaderno que te sirven:"]
            lines += [f"  • «{n.title}» (#{n.tag})" for n in found]
        lines += [
            "",
            "Paso a paso:",
            "  1. Divide la tarea en partes de 25 minutos (pomodoro) y anota cada una como post-it.",
            "  2. Empieza por lo que vale más puntos o lo que menos entiendes.",
            "  3. Después de cada bloque, resume en 3 líneas lo que hiciste.",
            "  4. Si te atascas más de 10 minutos, escribe la duda exacta y pásala a la fogata con un amigo.",
            "  5. Repasa al final del día: ¿qué quedó claro y qué no?",
        ]
    lines += ["", "(Modo de estudio local: ordena lo que ya hay en tu cabaña. Configura una API key para respuestas generadas por IA.)"]
    return "\n".join(lines), sources


# ---------------------------------------------------------------- proveedores
def build_user_message(mode: str, prompt: str, notes: list[NoteText]) -> str:
    parts = [MODE_TASKS[mode]]
    if prompt:
        parts.append(prompt)
    if notes:
        budget = MAX_CONTEXT_CHARS
        parts.append("\nMis apuntes del cuaderno:")
        for n in notes:
            chunk = f"\n### {n.title} (#{n.tag})\n{n.body}"
            if len(chunk) > budget:
                chunk = chunk[:budget] + "\n[…]"
            parts.append(chunk)
            budget -= len(chunk)
            if budget <= 0:
                break
    return "\n".join(parts)


def _raise_for(res: httpx.Response) -> None:
    if res.status_code in (401, 403):
        raise StudyError("El proveedor rechazó la API key. Revísala en Mi IA.")
    if res.status_code == 404:
        raise StudyError("El proveedor no reconoce ese modelo. Revisa el nombre en Mi IA.")
    if res.status_code == 429:
        raise StudyError("Se alcanzó el límite de uso de tu API key. Intenta en un rato.")
    if res.status_code >= 400:
        raise StudyError(f"El proveedor respondió con un error ({res.status_code}).")


async def ask_provider(provider: str, model: str, api_key: str, user_message: str,
                       transport: httpx.AsyncBaseTransport | None = None) -> str:
    timeout = httpx.Timeout(120.0, connect=10.0)
    try:
        async with httpx.AsyncClient(timeout=timeout, transport=transport) as client:
            if provider == "anthropic":
                body: dict = {
                    "model": model,
                    "max_tokens": 16000,
                    "system": SYSTEM_PROMPT,
                    "messages": [{"role": "user", "content": user_message}],
                }
                headers = {"x-api-key": api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
                if model in _FALLBACK_MODELS:
                    headers["anthropic-beta"] = "server-side-fallback-2026-07-01"
                    body["fallbacks"] = "default"
                res = await client.post("https://api.anthropic.com/v1/messages", headers=headers, json=body)
                _raise_for(res)
                data = res.json()
                if data.get("stop_reason") == "refusal":
                    raise StudyError("La guía prefirió no responder esa consulta. Prueba a formularla de otra forma.")
                text = "\n".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
            elif provider == "openai":
                res = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {api_key}"},
                    json={"model": model, "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_message},
                    ]},
                )
                _raise_for(res)
                choices = res.json().get("choices") or [{}]
                text = (choices[0].get("message") or {}).get("content") or ""
            elif provider == "gemini":
                res = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    headers={"x-goog-api-key": api_key},
                    json={
                        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
                        "contents": [{"role": "user", "parts": [{"text": user_message}]}],
                    },
                )
                _raise_for(res)
                candidates = res.json().get("candidates") or [{}]
                parts = (candidates[0].get("content") or {}).get("parts") or []
                text = "\n".join(p.get("text", "") for p in parts)
            else:  # pragma: no cover - validado por el esquema
                raise StudyError("Proveedor desconocido")
    except httpx.HTTPError as exc:
        raise StudyError("No se pudo contactar al proveedor de IA. Revisa tu conexión.") from exc
    except ValueError as exc:  # JSON inválido
        raise StudyError("El proveedor devolvió una respuesta ilegible.") from exc
    text = text.strip()
    if not text:
        raise StudyError("El proveedor devolvió una respuesta vacía.")
    return text
