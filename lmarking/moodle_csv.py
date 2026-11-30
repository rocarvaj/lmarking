"""Lectura del CSV de calificaciones exportado desde una tarea de Moodle."""

from __future__ import annotations

import csv
import re
from dataclasses import dataclass, field
from pathlib import Path

_ID_RE = re.compile(r"^(?:Participante\s*)?(\d+)$", re.IGNORECASE)


@dataclass
class Alumno:
    id: str
    nombre: str


@dataclass
class ListaAlumnos:
    alumnos: list[Alumno]
    advertencias: list[str] = field(default_factory=list)

    def por_id(self) -> dict[str, Alumno]:
        return {a.id: a for a in self.alumnos}


def detectar_separador(texto: str) -> str:
    """Detecta si el CSV usa ',' o ';' como separador."""
    try:
        return csv.Sniffer().sniff(texto[:4096], delimiters=";,").delimiter
    except csv.Error:
        return ";" if texto.count(";") > texto.count(",") else ","


def leer_alumnos(csv_path: str | Path) -> ListaAlumnos:
    """
    Lee el CSV de Moodle y devuelve la lista de alumnos.

    Requiere las columnas 'Identificador' (o 'id') y 'Nombre completo'.
    El ID se obtiene quitando el prefijo 'Participante'.
    Las filas inválidas se informan como advertencias, no se descartan en silencio.
    """
    texto = Path(csv_path).read_text(encoding="utf-8-sig")
    lector = csv.DictReader(texto.splitlines(), delimiter=detectar_separador(texto))
    columnas = lector.fieldnames or []

    col_id = next((c for c in ("Identificador", "id") if c in columnas), None)
    if col_id is None or "Nombre completo" not in columnas:
        raise ValueError(
            "El CSV debe tener las columnas 'Identificador' y 'Nombre completo' "
            f"(exportado desde Moodle: Tarea → Calificaciones → Descargar hoja de "
            f"calificaciones). Columnas encontradas: {columnas}"
        )

    alumnos: list[Alumno] = []
    advertencias: list[str] = []
    vistos: set[str] = set()
    for n, fila in enumerate(lector, start=2):
        crudo = (fila.get(col_id) or "").strip()
        nombre = (fila.get("Nombre completo") or "").strip()
        m = _ID_RE.match(crudo)
        if not m:
            advertencias.append(f"Fila {n}: identificador inválido '{crudo}' ({nombre}), se omite.")
            continue
        id_alumno = m.group(1)
        if id_alumno in vistos:
            advertencias.append(f"Fila {n}: ID {id_alumno} repetido, se omite.")
            continue
        vistos.add(id_alumno)
        alumnos.append(Alumno(id=id_alumno, nombre=nombre))

    return ListaAlumnos(alumnos, advertencias)


def nombre_evaluacion(csv_path: str | Path) -> str:
    """'Lab05-MAT214.csv' → 'Lab05-MAT214'."""
    return Path(csv_path).stem


def nombre_tarea_por_defecto(csv_path: str | Path) -> str:
    """'Lab05-MAT214.csv' → 'Lab05' (lo que va antes del primer guion)."""
    return re.split(r"[-_ ]", Path(csv_path).stem, maxsplit=1)[0] or "Submission"
