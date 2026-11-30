"""Generación del PDF para imprimir: una copia del enunciado por alumno, con QR, nombre e ID."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Callable

import pymupdf as fitz
import qrcode

from .moodle_csv import Alumno, leer_alumnos

MARGEN = 20.0
TAM_QR = 100.0
ANCHO_TEXTO = 160.0
TAM_FUENTE = 10.0


def _qr_png(contenido: str) -> bytes:
    buf = io.BytesIO()
    qrcode.make(contenido).save(buf, format="PNG")
    return buf.getvalue()


def _estampar(pagina: fitz.Page, qr: bytes, alumno: Alumno) -> None:
    """Inserta el QR en la esquina superior derecha y el nombre/ID a su izquierda.

    El lector (escanear.py) busca el QR en el 25 % superior derecho y la etiqueta
    'ID: <número>' a su izquierda: no cambiar esta disposición sin ajustar ambos.
    """
    ancho, alto = pagina.rect.width, pagina.rect.height
    tam = min(TAM_QR, ancho - 2 * MARGEN, alto - 2 * MARGEN)
    x0, y0 = ancho - tam - MARGEN, MARGEN
    pagina.insert_image(fitz.Rect(x0, y0, x0 + tam, y0 + tam), stream=qr)

    der = x0 - 5
    izq = max(MARGEN, der - ANCHO_TEXTO)
    caja = fitz.Rect(izq, y0, der, y0 + tam)
    if der - izq < 40:  # no cabe a la izquierda: va debajo del QR
        caja = fitz.Rect(x0, y0 + tam + 5, min(ancho - MARGEN, x0 + tam), y0 + tam * 1.6)

    texto = "\n".join(t for t in (alumno.nombre, f"ID: {alumno.id}") if t)
    pagina.insert_textbox(caja, texto, fontsize=TAM_FUENTE, fontname="helv", color=(0, 0, 0))


def copia_para_alumno(base: fitz.Document, alumno: Alumno, paginas_blanco: bool) -> fitz.Document:
    doc = fitz.open()
    doc.insert_pdf(base)
    if paginas_blanco:
        for i in range(len(doc) - 1, -1, -1):
            r = doc[i].rect
            doc.new_page(pno=i + 1, width=r.width, height=r.height)
    qr = _qr_png(alumno.id)
    for pagina in doc:
        _estampar(pagina, qr, alumno)
    return doc


def generar_impresion(
    csv_path: str | Path,
    pdf_base: str | Path,
    salida: str | Path,
    *,
    paginas_blanco: bool = False,
    carpeta_individuales: str | Path | None = None,
    progreso: Callable[[int, int], None] | None = None,
) -> tuple[Path, list[str], int]:
    """
    Genera un único PDF con una copia personalizada del enunciado por alumno.

    Devuelve (ruta del PDF, advertencias, número de alumnos).
    Si `carpeta_individuales` se indica, guarda además un PDF por alumno.
    """
    lista = leer_alumnos(csv_path)
    if not lista.alumnos:
        raise ValueError("El CSV no contiene alumnos válidos.")

    salida = Path(salida)
    salida.parent.mkdir(parents=True, exist_ok=True)
    if carpeta_individuales:
        Path(carpeta_individuales).mkdir(parents=True, exist_ok=True)

    base = fitz.open(str(pdf_base))
    unido = fitz.open()
    total = len(lista.alumnos)
    try:
        for i, alumno in enumerate(lista.alumnos, start=1):
            copia = copia_para_alumno(base, alumno, paginas_blanco)
            unido.insert_pdf(copia)
            if carpeta_individuales:
                copia.save(str(Path(carpeta_individuales) / f"{alumno.id}.pdf"))
            copia.close()
            if progreso:
                progreso(i, total)
        unido.save(str(salida), garbage=3, deflate=True)
    finally:
        unido.close()
        base.close()

    return salida, lista.advertencias, total
