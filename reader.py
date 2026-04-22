#!/usr/bin/env -S uv run --script
# /// script
# dependencies = [
#   "pathlib",
#   "opencv-python-headless",
#   "pyzbar",
#   "pymupdf",
#   "numpy"
# ]
# ///

from collections import defaultdict
from pathlib import Path

import cv2
import fitz
import numpy as np
from pyzbar.pyzbar import decode


def leer_qr_en_pagina(pagina):
    pix = pagina.get_pixmap(dpi=300)
    img = cv2.imdecode(np.frombuffer(pix.tobytes("png"), np.uint8), cv2.IMREAD_COLOR)
    decoded = decode(img)
    if decoded:
        return decoded[0].data.decode("utf-8")
    return None


def separar_por_alumno(pdf_entrada, carpeta_salida):
    doc = fitz.open(pdf_entrada)
    paginas_por_alumno = defaultdict(list)

    for i, page in enumerate(doc):
        id_alumno = leer_qr_en_pagina(page)
        if id_alumno:
            paginas_por_alumno[id_alumno].append(i)

    Path(carpeta_salida).mkdir(exist_ok=True)

    for alumno_id, paginas in paginas_por_alumno.items():
        nuevo_doc = fitz.open()
        for i in paginas:
            nuevo_doc.insert_pdf(doc, from_page=i, to_page=i)
        nuevo_doc.save(Path(carpeta_salida) / f"{alumno_id}.pdf")


# Ejemplo de uso
separar_por_alumno("formulario_escaneado.pdf", "pdfs_por_alumno")
