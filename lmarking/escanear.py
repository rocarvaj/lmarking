"""Procesamiento del escaneo: identifica cada página por QR (u OCR) y arma el ZIP para Moodle."""

from __future__ import annotations

import re
import zipfile
from collections import defaultdict
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Callable

import cv2
import pymupdf as fitz
import numpy as np

from .moodle_csv import leer_alumnos

ARCHIVO_REVISAR = "_revisar_manualmente.pdf"


@lru_cache(maxsize=1)
def _lector_ocr():
    """Carga el OCR una sola vez y solo si hace falta (es costoso)."""
    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR()


def _a_imagen(pagina: fitz.Page, clip: fitz.Rect | None = None) -> np.ndarray:
    pix = pagina.get_pixmap(dpi=300, clip=clip)
    return cv2.imdecode(np.frombuffer(pix.tobytes("png"), np.uint8), cv2.IMREAD_COLOR)


@lru_cache(maxsize=1)
def _detector_qr() -> cv2.QRCodeDetector:
    return cv2.QRCodeDetector()


def _decodificar(img: np.ndarray) -> str | None:
    try:
        texto, _, _ = _detector_qr().detectAndDecode(img)
    except cv2.error:
        return None
    return texto or None


def _leer_id_impreso(pagina: fitz.Page, roi_qr: fitz.Rect) -> str | None:
    """OCR de la etiqueta 'ID: 1234567' impresa a la izquierda del QR."""
    ancho = roi_qr.width * 1.5
    roi = fitz.Rect(max(roi_qr.x0 - ancho, 0), roi_qr.y0, roi_qr.x0, roi_qr.y1)
    resultados, _ = _lector_ocr()(_a_imagen(pagina, roi))
    texto = " ".join(linea[1] for linea in resultados) if resultados else ""
    m = re.search(r"ID\s*:?\s*(\d+)", texto, re.IGNORECASE)
    return m.group(1) if m else None


def identificar_pagina(pagina: fitz.Page) -> tuple[str | None, str]:
    """Devuelve (id, método) para una página escaneada. Método: 'qr', 'ocr' o 'ninguno'."""
    w, h = pagina.rect.width, pagina.rect.height
    roi = fitz.Rect(w * 0.75, 0, w, h * 0.25)

    img = _a_imagen(pagina, roi)
    if (v := _decodificar(img)):
        return v, "qr"
    gris = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    if (v := _decodificar(cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1])):
        return v, "qr"
    if (v := _decodificar(_a_imagen(pagina))):  # página completa (hoja torcida o corrida)
        return v, "qr"
    if (v := _leer_id_impreso(pagina, roi)):
        return v, "ocr"
    return None, "ninguno"


@dataclass
class ResultadoEscaneo:
    zip_path: Path | None
    revisar_path: Path | None
    entregados: list[tuple[str, str, int]] = field(default_factory=list)  # (id, nombre, páginas)
    sin_paginas: list[tuple[str, str]] = field(default_factory=list)
    ids_desconocidos: dict[str, int] = field(default_factory=dict)
    paginas_ocr: int = 0
    paginas_sin_id: int = 0
    advertencias: list[str] = field(default_factory=list)

    def resumen(self) -> str:
        l = [
            f"Alumnos con retroalimentación: {len(self.entregados)}",
            f"Páginas identificadas por OCR (sin QR legible): {self.paginas_ocr}",
            f"Páginas a revisar manualmente: {self.paginas_sin_id}"
            + (f" → revisar {self.revisar_path.name}" if self.revisar_path else ""),
        ]
        if self.ids_desconocidos:
            l.append("IDs leídos que NO están en el CSV (revisar):")
            l += [f"  - {i} ({n} pág.)" for i, n in self.ids_desconocidos.items()]
        if self.sin_paginas:
            l.append(f"Alumnos del CSV sin páginas en el escaneo: {len(self.sin_paginas)}")
            l += [f"  - {n} ({i})" for i, n in self.sin_paginas]
        if self.advertencias:
            l.append("Advertencias del CSV:")
            l += [f"  - {a}" for a in self.advertencias]
        if self.zip_path:
            l.append(f"ZIP para Moodle: {self.zip_path}")
        return "\n".join(l)


def nombre_archivo_moodle(nombre: str, id_alumno: str, tarea: str) -> str:
    """Nombre que Moodle reconoce al subir retroalimentación en ZIP.

    Moodle tolera espacios y tildes; solo se quitan caracteres prohibidos en sistemas de archivos.
    """
    limpio = re.sub(r'[\\/:*?"<>|]', "", nombre).strip() or "Alumno"
    return f"{limpio}_{id_alumno}_assignsubmission_file_{tarea}.pdf"


def procesar_escaneo(
    csv_path: str | Path,
    escaneos: list[str | Path] | str | Path,
    carpeta_salida: str | Path,
    *,
    tarea: str,
    zip_nombre: str,
    previsualizar: bool = False,
    progreso: Callable[[int, int], None] | None = None,
) -> ResultadoEscaneo:
    """
    Lee uno o más PDFs escaneados, agrupa las páginas por alumno y genera:
      - <carpeta_salida>/<zip_nombre>: ZIP listo para "Subir varios archivos de retroalimentación".
      - <carpeta_salida>/_revisar_manualmente.pdf: páginas que no se pudieron identificar.
    Con `previsualizar=True` no escribe archivos, solo calcula el resumen.
    """
    if isinstance(escaneos, (str, Path)):
        escaneos = [escaneos]
    lista = leer_alumnos(csv_path)
    alumnos = lista.por_id()
    salida = Path(carpeta_salida)

    docs = [fitz.open(str(p)) for p in escaneos]
    total = sum(len(d) for d in docs)
    por_id: dict[str, list[tuple[int, int]]] = defaultdict(list)
    sin_id: list[tuple[int, int]] = []
    res = ResultadoEscaneo(zip_path=None, revisar_path=None, advertencias=lista.advertencias)

    hechas = 0
    for di, doc in enumerate(docs):
        for pi, pagina in enumerate(doc):
            id_alumno, metodo = identificar_pagina(pagina)
            if id_alumno:
                por_id[id_alumno].append((di, pi))
                res.paginas_ocr += metodo == "ocr"
            else:
                sin_id.append((di, pi))
            hechas += 1
            if progreso:
                progreso(hechas, total)

    def armar(paginas: list[tuple[int, int]]) -> bytes:
        nuevo = fitz.open()
        for di, pi in paginas:
            nuevo.insert_pdf(docs[di], from_page=pi, to_page=pi)
        datos = nuevo.tobytes(garbage=3, deflate=True)
        nuevo.close()
        return datos

    for id_alumno, paginas in por_id.items():
        if id_alumno in alumnos:
            res.entregados.append((id_alumno, alumnos[id_alumno].nombre, len(paginas)))
        else:
            res.ids_desconocidos[id_alumno] = len(paginas)
            sin_id.extend(paginas)
    res.sin_paginas = [(a.id, a.nombre) for a in lista.alumnos if a.id not in por_id]
    res.paginas_sin_id = len(sin_id)

    if not previsualizar:
        salida.mkdir(parents=True, exist_ok=True)
        if res.entregados:
            res.zip_path = salida / zip_nombre
            with zipfile.ZipFile(res.zip_path, "w", zipfile.ZIP_DEFLATED) as z:
                for id_alumno, nombre, _ in res.entregados:
                    z.writestr(nombre_archivo_moodle(nombre, id_alumno, tarea), armar(por_id[id_alumno]))
        revisar = salida / ARCHIVO_REVISAR
        if sin_id:
            sin_id.sort()
            revisar.write_bytes(armar(sin_id))
            res.revisar_path = revisar
        elif revisar.exists():
            revisar.unlink()

    for d in docs:
        d.close()
    return res
