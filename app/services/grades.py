"""Promedio ponderado con la fórmula Continental (escala vigesimal)."""
from __future__ import annotations

from ..schemas import GradeItemIn, GradeSummary

PASS_MARK = 10.5
DEFAULT_ITEMS = [
    GradeItemIn(code="C1", label="Consolidado 1", weight=20),
    GradeItemIn(code="EP", label="Evaluación Parcial", weight=25),
    GradeItemIn(code="C2", label="Consolidado 2", weight=20),
    GradeItemIn(code="EF", label="Examen Final", weight=35),
]


def _r(x: float) -> float:
    return round(x + 1e-9, 2)


def summarize(items: list[GradeItemIn], pass_mark: float = PASS_MARK) -> GradeSummary:
    final = next((i for i in items if i.code == "EF"), items[-1])
    accumulated = sum(i.score * i.weight / 100 for i in items if i.score is not None)
    graded = sum(i.weight for i in items if i.score is not None)
    average = _r(accumulated * 100 / graded) if graded else None
    label = f"{final.code} ({final.weight:g}%)"

    if final.score is not None:
        needed = None
        if graded >= 99.99:
            ok = accumulated >= pass_mark
            status = "aprobado" if ok else "desaprobado"
            message = f"Promedio final {_r(accumulated):.2f}: {'aprobaste' if ok else 'desaprobaste'} el curso."
        elif accumulated >= pass_mark:
            status, message = "aprobado", f"Ya aprobaste: llevas {_r(accumulated):.2f} puntos."
        else:
            status, message = "en_curso", f"Llevas {_r(accumulated):.2f} puntos; faltan rubros por registrar."
        return GradeSummary(accumulated=_r(accumulated), graded_weight=_r(graded), average=average,
                            final_code=final.code, final_weight=final.weight, needed_final=needed,
                            status=status, message=message)

    # Rubros pendientes distintos del final cuentan como 0 hasta que se registren.
    others = accumulated
    needed = _r(max(0.0, (pass_mark - others) * 100 / final.weight))
    if others >= pass_mark:
        status, message = "aprobado", f"Ya aprobaste: llevas {_r(others):.2f} puntos sin el {final.code}."
    elif needed > 20:
        status = "imposible"
        message = f"Nota mínima necesaria en {label} para aprobar ({pass_mark:g}): {needed:.2f} — no alcanza con el {final.code}."
    else:
        status = "en_curso"
        message = f"Nota mínima necesaria en {label} para aprobar ({pass_mark:g}): {needed:.2f}"
    return GradeSummary(accumulated=_r(accumulated), graded_weight=_r(graded), average=average,
                        final_code=final.code, final_weight=final.weight, needed_final=needed,
                        status=status, message=message)
