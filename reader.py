#!/usr/bin/env -S uv run --script
# /// script
# dependencies = [
#   "pathlib",
#   "opencv-python-headless",
#   "pyzbar",
#   "pymupdf",
#   "numpy",
#   "rapidocr-onnxruntime"
# ]
# ///

"""
Módulo para escanear documentos PDF, leer códigos QR de las páginas y
separar el documento en archivos individuales por alumno.
"""

import argparse
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import cv2
import fitz
import numpy as np
from pyzbar.pyzbar import ZBarSymbol, decode
from rapidocr_onnxruntime import RapidOCR


@lru_cache(maxsize=1)
def _get_lector_ocr():
    """Crea (una sola vez) el lector OCR, ya que su carga es costosa."""
    return RapidOCR()


def leer_qr_en_pagina(pagina):
    """
    Intenta leer un código QR en la esquina superior derecha de una página PDF.

    Utiliza un recorte del 25% superior derecho para optimizar la lectura. Si
    falla, aplica técnicas de binarización y, como último recurso, escanea la
    página completa.

    Devuelve el contenido decodificado del QR (usualmente el ID del alumno) o
    None si no encuentra nada.
    """
    # 1. Define global page dimensions
    rect_pagina = pagina.rect  # Total width and height of the PDF page
    w = rect_pagina.width
    h = rect_pagina.height

    # 2. Define the upper-right bounding box (top 25% high, right-most 25% wide)
    # Adjust coordinates if the QR code is placed closer to the margins
    roi_rect = fitz.Rect(w * 0.75, 0, w, h * 0.25)

    # 3. Render ONLY the cropped area at 300 DPI
    pix_roi = pagina.get_pixmap(dpi=300, clip=roi_rect)
    img_roi = cv2.imdecode(
        np.frombuffer(pix_roi.tobytes("png"), np.uint8), cv2.IMREAD_COLOR
    )

    # 4. Attempt a clean scan on the cropped image
    decoded = decode(img_roi, symbols=[ZBarSymbol.QRCODE])
    if decoded:
        return decoded[0].data.decode("utf-8")

    # --- FALLBACK LOGIC (Just in case the page is tilted or slightly misplaced) ---

    # Fallback 1: Apply binarization to the crop to clean up shadows or faint prints
    gray = cv2.cvtColor(img_roi, cv2.COLOR_BGR2GRAY)
    thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]
    decoded = decode(thresh, symbols=[ZBarSymbol.QRCODE])
    if decoded:
        return decoded[0].data.decode("utf-8")

    # Fallback 2: Scan the entire page if the code wasn't found in the corner
    pix_full = pagina.get_pixmap(dpi=300)
    img_full = cv2.imdecode(
        np.frombuffer(pix_full.tobytes("png"), np.uint8), cv2.IMREAD_COLOR
    )
    decoded = decode(img_full, symbols=[ZBarSymbol.QRCODE])
    if decoded:
        return decoded[0].data.decode("utf-8")

    # Fallback 3: OCR the printed "ID: <número>" label to the left of the QR code
    return leer_id_impreso(pagina, roi_rect)


def leer_id_impreso(pagina, roi_qr):
    """
    Busca y extrae el número impreso junto al QR (formato "ID: 2132690"),
    útil cuando el propio código QR no puede ser decodificado.

    `roi_qr` es el rectángulo donde se buscó el QR; el texto se asume
    ubicado inmediatamente a su izquierda.
    """
    ancho_etiqueta = roi_qr.width * 1.5
    roi_texto = fitz.Rect(
        max(roi_qr.x0 - ancho_etiqueta, 0), roi_qr.y0, roi_qr.x0, roi_qr.y1
    )

    pix_texto = pagina.get_pixmap(dpi=300, clip=roi_texto)
    img_texto = cv2.imdecode(
        np.frombuffer(pix_texto.tobytes("png"), np.uint8), cv2.IMREAD_COLOR
    )

    resultados, _ = _get_lector_ocr()(img_texto)
    texto = " ".join(linea[1] for linea in resultados) if resultados else ""
    match = re.search(r"ID\s*:?\s*(\d+)", texto, re.IGNORECASE)
    if match:
        return match.group(1)

    return None


def separar_por_alumno(pdf_entrada, carpeta_salida):
    """
    Abre el documento PDF indicado y escanea el QR en cada página.
    Agrupa las páginas por el ID extraído y genera un archivo PDF separado
    para cada alumno en la `carpeta_salida`.

    Si alguna página no puede ser identificada, se agrupará en un archivo
    llamado '_revisar_manualmente.pdf'.
    """
    doc = fitz.open(pdf_entrada)
    paginas_por_alumno = defaultdict(list)
    # We keep track of pages where no QR could be resolved
    paginas_anonimas = []

    for i, page in enumerate(doc):
        id_alumno = leer_qr_en_pagina(page)
        if id_alumno:
            paginas_por_alumno[id_alumno].append(i)
        else:
            paginas_anonimas.append(i)

    Path(carpeta_salida).mkdir(exist_ok=True)

    # Save standard identified documents
    for alumno_id, paginas in paginas_por_alumno.items():
        nuevo_doc = fitz.open()
        for i in paginas:
            nuevo_doc.insert_pdf(doc, from_page=i, to_page=i)
        nuevo_doc.save(Path(carpeta_salida) / f"{alumno_id}.pdf")

    # Save pages that failed to scan into a review folder so they don't get lost
    if paginas_anonimas:
        print(
            f"⚠️ Warning: {len(paginas_anonimas)} pages couldn't be scanned automatically."
        )
        nuevo_doc = fitz.open()
        for i in paginas_anonimas:
            nuevo_doc.insert_pdf(doc, from_page=i, to_page=i)
        nuevo_doc.save(Path(carpeta_salida) / "_revisar_manualmente.pdf")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Lee códigos QR en un PDF y separa las páginas por alumno."
    )
    parser.add_argument("pdf_entrada", help="Ruta al archivo PDF escaneado a procesar.")
    parser.add_argument(
        "-o",
        "--output-dir",
        default="pdfs_por_alumno",
        help="Carpeta de salida para los PDFs separados (por defecto: pdfs_por_alumno).",
    )

    args = parser.parse_args()

    print(f"Procesando el documento: {args.pdf_entrada}")
    print(f"Carpeta de salida: {args.output_dir}")
    separar_por_alumno(args.pdf_entrada, args.output_dir)
    print("¡Proceso finalizado!")
