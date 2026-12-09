"""Datos iniciales para que la cabaña se sienta habitada desde el primer día."""
from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from .models import Event, Note, Person, ScheduleNote


def _shift_birthday(base: date, offset_days: int, birth_year: int) -> date:
    target = base + timedelta(days=offset_days)
    day = 28 if (target.month == 2 and target.day == 29) else target.day
    return date(birth_year, target.month, day)


OWNED_MODELS = (ScheduleNote, Event, Note, Person)


def claim_orphans(db: Session, user_id: int) -> bool:
    """Entrega las filas de la Fase 1 (sin dueño) a la primera cabaña. True si había alguna."""
    claimed = False
    for model in OWNED_MODELS:
        result = db.execute(update(model).where(model.user_id.is_(None)).values(user_id=user_id))
        claimed = claimed or bool(result.rowcount)
    db.commit()
    return claimed


def seed_database(db: Session, user_id: int, today: date | None = None) -> bool:
    """Amuebla la cabaña de `user_id` solo si está vacía. Devuelve True si sembró."""
    today = today or date.today()
    if any(db.scalar(select(func.count()).select_from(t).where(t.user_id == user_id)) for t in OWNED_MODELS):
        return False

    postits = [
        # (día, inicio, fin, título, tipo, lugar, color, detalle)
        (0, "08:00", "09:40", "Cálculo II", "clase", "Aula B-204", "amarillo", "Integrales dobles y cambio de variable."),
        (0, "08:00", "09:40", "Entregar práctica 3", "tarea", "Aula virtual", "rosa", "Ejercicios 4 al 12. Subir PDF antes de la clase."),
        (0, "10:00", "11:40", "Programación OO", "laboratorio", "Lab. 3", "celeste", "Traer el proyecto de herencia y polimorfismo."),
        (1, "09:00", "10:40", "Física II", "clase", "Aula A-101", "verde", "Óptica geométrica."),
        (1, "09:00", "10:40", "Examen parcial Física II", "examen", "Aula A-101", "naranja", "Temas: ondas, óptica y termodinámica. Llevar calculadora."),
        (1, "09:00", "10:40", "Repasar óptica", "tarea", "Biblioteca", "amarillo", "Lentes delgadas y espejos: 10 problemas del capítulo 34."),
        (2, "14:00", "15:40", "Base de Datos", "clase", "Aula C-310", "celeste", "Normalización hasta 3FN."),
        (2, "16:00", "17:00", "Diseñar modelo E-R", "tarea", "Casa", "rosa", "Modelo del proyecto del campamento."),
        (3, "08:00", "09:40", "Estadística", "clase", "Aula B-112", "verde", "Distribuciones de probabilidad."),
        (4, "16:00", "18:00", "Taller de Ciberseguridad", "laboratorio", "Lab. Redes", "naranja", "CTF introductorio: criptografía clásica."),
        (4, "16:00", "18:00", "Leer OWASP Top 10", "tarea", "Casa", "amarillo", "Resumir los 3 riesgos que más me sorprendan."),
        (5, "07:00", "12:00", "Caminata al cerro", "otro", "Punto de encuentro: portón", "verde", "Llevar agua, gorra y la brújula de latón."),
    ]
    orders: dict[tuple[int, str], int] = {}
    for day, start, end, title, kind, loc, color, detail in postits:
        order = orders.get((day, start), 0)
        orders[(day, start)] = order + 1
        db.add(ScheduleNote(user_id=user_id, day_of_week=day, start_time=start, end_time=end, title=title, kind=kind,
                            location=loc, color=color, detail=detail, stack_order=order))

    events = [
        (-4, "Limpieza del campamento", "actividad", "09:00", "Zona de fogata", "Recoger leña seca y ordenar la cabaña."),
        (2, "Excursión al lago", "actividad", "07:30", "Lago del valle", "Llevar fiambre, bloqueador y cámara."),
        (6, "Examen parcial de Cálculo", "examen", "08:00", "Aula B-204", "Integrales dobles y triples."),
        (9, "Noche de guitarra y malvaviscos", "libre", "19:30", "Fogata central", "Cada quien trae una canción."),
        (13, "Fogata de observación de estrellas", "actividad", "20:00", "Claro del bosque", "Buscar Orión y las Pléyades."),
        (18, "Entrega del proyecto final de BD", "examen", "23:59", "Aula virtual", "Script SQL, modelo E-R e informe."),
        (24, "Proyecto: maqueta de la cabaña", "libre", "15:00", "Taller", "Cartón, palitos y pegamento caliente."),
    ]
    for offset, title, kind, time, loc, desc in events:
        db.add(Event(user_id=user_id, date=today + timedelta(days=offset), title=title, kind=kind, time=time, location=loc, description=desc))

    notes = [
        ("Constelaciones vistas desde el campamento", "estrellas", "lago", "cuadriculado",
         "Noche despejada, sin luna.\n\n- Orión: el cinturón apunta a Sirio.\n- Las Pléyades: conté 6 a simple vista.\n- Casiopea, su 'W' cerca del horizonte norte.\n\nPróxima vez: llevar la carta celeste plastificada."),
        ("Receta: chocolate caliente de fogata", "recetas", "arcilla", "rayado",
         "Para 4 tazas:\n- 1 litro de leche\n- 120 g de chocolate de taza\n- 1 rama de canela y 2 clavos de olor\n- Una pizca de sal\n\nCalentar a fuego bajo sin dejar de mover. Servir con malvaviscos tostados."),
        ("Ideas para el proyecto de Base de Datos", "universidad", "mostaza", "cuadriculado",
         "Sistema de reservas de cabañas:\n- Entidades: Campista, Cabaña, Reserva, Actividad.\n- Una reserva puede incluir varias actividades (N:M).\n- Revisar índices para buscar por fechas."),
        ("Lista de equipaje para la caminata", "salidas", "musgo", "rayado",
         "[x] Botella de agua (2 L)\n[x] Gorra y bloqueador\n[ ] Linterna frontal\n[ ] Brújula de latón\n[ ] Botiquín pequeño\n[ ] Chompa para la bajada"),
        ("Apuntes: efecto túnel", "universidad", "ciruela", "cuadriculado",
         "Una partícula puede atravesar una barrera de potencial mayor que su energía.\nLa probabilidad cae exponencialmente con el ancho de la barrera.\nAplicaciones: microscopio de efecto túnel, diodo túnel, fusión en el Sol."),
    ]
    for title, tag, color, paper, body in notes:
        db.add(Note(user_id=user_id, title=title, tag=tag, color=color, paper=paper, body=body))

    people = [
        ("Valeria Quispe", "Vale", 5, 2003, "🎸", "Su guitarra de viaje",
         "Café de olla, música folk, libros de ciencia ficción.", "Compañera de Física II. Alérgica a las nueces."),
        ("Mateo Rivas", "Teo", 19, 2002, "🔭", "Telescopio heredado del abuelo",
         "Astronomía, ajedrez, empanadas de queso.", "Organiza las noches de estrellas. Siempre llega temprano."),
        ("Lucía Fernández", "Lu", 47, 2004, "🌿", "Herbario de bolsillo",
         "Plantas, acuarela, té de muña.", "Sabe reconocer cada árbol del sendero."),
        ("Don Ernesto", "El guía", 120, 1968, "🧭", "Brújula de latón",
         "Historias junto al fuego, pan casero.", "Guía del campamento hace 20 años. Conoce todas las rutas."),
    ]
    for name, nick, offset, year, emblem, emblem_label, likes, facts in people:
        db.add(Person(user_id=user_id, name=name, nickname=nick, birthday=_shift_birthday(today, offset, year), emblem=emblem,
                      emblem_label=emblem_label, likes=likes, facts=facts))
    db.commit()
    return True
