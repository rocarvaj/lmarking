#!/usr/bin/env -S uv run --script
# /// script
# dependencies = [
#   "pathlib",
#   "typing",
#   "qrcode",
#   "pymupdf",
#   "pillow"
# ]
# ///

"""
Módulo para la generación de PDFs individualizados con QR.
"""

import argparse
import csv
from pathlib import Path
from typing import Iterable, List, Optional


def generar_qr(id_alumno: str, carpeta_qrs: Path) -> Path:
    """
    Genera un QR con el contenido `id_alumno` y lo guarda en `carpeta_qrs`.
    Devuelve la ruta al archivo PNG generado.
    """
    import qrcode

    carpeta_qrs.mkdir(parents=True, exist_ok=True)
    qr = qrcode.make(id_alumno)
    qr_path = carpeta_qrs / f"{id_alumno}.png"
    qr.save(qr_path)
    return qr_path


def agregar_qr_y_texto_a_pdf(
    pdf_base_path: str,
    qr_path: Path,
    output_path: Path,
    nombre: Optional[str] = None,
    id_alumno: Optional[str] = None,
    *,
    margin: float = 20.0,
    qr_size: float = 100.0,
    text_block_width: float = 160.0,
    texto_fontsize: float = 10.0,
    interleave_blank_pages: bool = False,
):
    """
    Abre `pdf_base_path`, inserta en cada página la imagen `qr_path` (esquina superior derecha)
    y añade un bloque de texto con `nombre` y `id_alumno` justo a la izquierda (o debajo) del QR.
    Guarda el resultado en `output_path`.

    Si `interleave_blank_pages` es True, inserta una página en blanco después de cada página
    original del documento. Las páginas en blanco también recibirán el QR y el nombre.

    Nota: `fitz` (PyMuPDF) se importa localmente para evitar efectos secundarios durante el
    import de este módulo.
    """
    import fitz  # PyMuPDF

    doc = fitz.open(pdf_base_path)

    # Intercalar páginas en blanco si la opción está activada
    if interleave_blank_pages:
        num_pages = len(doc)
        # Iteramos hacia atrás para no alterar los índices de las páginas que aún no procesamos
        for i in range(num_pages - 1, -1, -1):
            page = doc[i]
            # new_page(pno) inserta una página justo antes del índice pno.
            # pno=i+1 la inserta justo después de la página actual i.
            doc.new_page(pno=i + 1, width=page.rect.width, height=page.rect.height)

    qr_img_bytes = open(qr_path, "rb").read()

    # Recorrer todas las páginas (originales y las nuevas en blanco si se agregaron)
    for page in doc:
        page_width = page.rect.width
        page_height = page.rect.height

        # Ajusta tamaño y posición del QR según la página
        actual_qr_size = min(qr_size, page_width - 2 * margin, page_height - 2 * margin)
        qr_x0 = page_width - actual_qr_size - margin
        qr_y0 = margin
        qr_rect = fitz.Rect(
            qr_x0, qr_y0, qr_x0 + actual_qr_size, qr_y0 + actual_qr_size
        )

        # Inserta la imagen del QR
        page.insert_image(qr_rect, stream=qr_img_bytes)

        # Preparar líneas de texto: nombre e ID
        lines: List[str] = []
        if nombre:
            lines.append(str(nombre))
        if id_alumno:
            lines.append(f"ID: {id_alumno}")
        if not lines:
            # En caso extremo, intentar dejar la ID sola si existe
            if id_alumno:
                lines.append(str(id_alumno))

        texto = "\n".join(lines) if lines else ""

        if texto:
            # Caja de texto a la izquierda del QR (si no cabe, se coloca debajo del QR)
            text_box_right = qr_x0 - 5
            text_box_left = max(margin, text_box_right - text_block_width)
            text_box_top = qr_y0
            text_box_bottom = qr_y0 + actual_qr_size

            if text_box_right - text_box_left < 40:
                # Colocar debajo del QR
                text_box_left = qr_x0
                text_box_top = qr_y0 + actual_qr_size + 5
                text_box_right = min(page_width - margin, qr_x0 + actual_qr_size)
                text_box_bottom = text_box_top + (actual_qr_size * 0.6)

            text_rect = fitz.Rect(
                text_box_left, text_box_top, text_box_right, text_box_bottom
            )

            # Insertar texto (usar fuente estándar 'helv' si está disponible)
            page.insert_textbox(
                text_rect,
                texto,
                fontsize=texto_fontsize,
                fontname="helv",
                align=0,  # left
                color=(0, 0, 0),
            )

    # Asegurar que el directorio de salida existe y guardar
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output_path))
    doc.close()


def generar_pdfs_por_alumno(
    lista_alumnos: Iterable[dict],
    pdf_base_path: str,
    carpeta_salida: str,
    interleave_blank_pages: bool = False,
):
    """
    Para cada alumno en `lista_alumnos` (cada item es un dict que debe contener al menos 'id';
    puede contener 'nombre' o 'name'), genera un PDF basado en `pdf_base_path` con un QR
    (contiene el id) y con el nombre e ID impresos en la página.
    Los PDFs resultantes se guardan en `carpeta_salida`.

    Si `interleave_blank_pages` es True, inserta páginas en blanco entre cada página del documento.
    """
    salida_dir = Path(carpeta_salida)
    salida_dir.mkdir(parents=True, exist_ok=True)

    carpeta_qrs = Path("qrs")
    carpeta_qrs.mkdir(parents=True, exist_ok=True)

    for alumno in lista_alumnos:
        # Soportar distintas variantes de claves
        id_alumno = alumno.get("id") or alumno.get("ID") or alumno.get("Id")
        nombre = alumno.get("nombre") or alumno.get("name") or alumno.get("Nombre")

        if not id_alumno:
            # Saltar alumnos sin ID
            continue

        qr_path = generar_qr(id_alumno, carpeta_qrs)
        output_path = salida_dir / f"{id_alumno}.pdf"
        agregar_qr_y_texto_a_pdf(
            pdf_base_path,
            qr_path,
            output_path,
            nombre=nombre,
            id_alumno=id_alumno,
            interleave_blank_pages=interleave_blank_pages,
        )


def merge_pdfs_in_folder(
    carpeta_entrada: str = "salida_pdfs", output_filename: str = "merged.pdf"
) -> Path:
    """
    Une todos los archivos PDF en la carpeta `carpeta_entrada` en un único PDF llamado `output_filename`.

    - Los archivos se ordenan alfabéticamente por nombre de archivo antes de la fusión.
    - Devuelve la Path al PDF resultante.
    - Lanza FileNotFoundError si la carpeta no existe.
    - Lanza ValueError si no hay archivos PDF en la carpeta.
    """
    import fitz  # PyMuPDF

    carpeta = Path(carpeta_entrada)
    if not carpeta.exists() or not carpeta.is_dir():
        raise FileNotFoundError(
            f"Folder '{carpeta_entrada}' does not exist or is not a directory"
        )

    pdf_paths = sorted([p for p in carpeta.glob("*.pdf") if p.is_file()])
    if not pdf_paths:
        raise ValueError(f"No PDF files found in '{carpeta_entrada}'")

    merged = fitz.open()  # documento vacío que contendrá las páginas insertadas
    try:
        for pdf in pdf_paths:
            src = fitz.open(str(pdf))
            # Inserta todo el PDF de origen al final de 'merged'
            merged.insert_pdf(src)
            src.close()

        output_path = carpeta / output_filename
        output_path.parent.mkdir(parents=True, exist_ok=True)
        merged.save(str(output_path))
    finally:
        merged.close()

    return output_path


def leer_alumnos_desde_csv(csv_path: str) -> List[dict]:
    """
    Lee un archivo CSV con las calificaciones de alumnos y devuelve una lista de diccionarios
    con las claves 'id' y 'nombre' de cada alumno, listo para usar con `generar_pdfs_por_alumno`.

    - Extrae el ID de la columna 'Identificador', quitando la palabra 'Participante'.
    - Extrae el nombre de la columna 'Nombre completo'.
    """
    alumnos = []
    # Usamos utf-8-sig para eliminar automáticamente cualquier BOM (ej. \ufeff)
    with open(csv_path, mode="r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            identificador = row.get("Identificador", "")
            nombre = row.get("Nombre completo", "")

            # Extraemos el ID numérico eliminando la palabra 'Participante'
            if identificador.startswith("Participante"):
                id_alumno = identificador.replace("Participante", "").strip()
                alumnos.append({"id": id_alumno, "nombre": nombre.strip()})

    return alumnos


# Ejemplo de uso (solo cuando se ejecuta como script)
if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Genera PDFs individualizados con código QR y nombre de alumno."
    )
    parser.add_argument("csv_file", help="Ruta al archivo CSV con alumnos")
    parser.add_argument("pdf_base", help="Ruta al archivo PDF base")
    parser.add_argument(
        "-o", "--output-dir", default="salida_pdfs", help="Carpeta de salida"
    )
    parser.add_argument(
        "-m", "--merged", default="todos_alumnos.pdf", help="Nombre del PDF unificado"
    )
    parser.add_argument(
        "-b", "--blank-pages", action="store_true", help="Intercalar páginas en blanco"
    )

    args = parser.parse_args()
    alumnos = leer_alumnos_desde_csv(args.csv_file)
    print(f"Generando PDFs para {len(alumnos)} alumnos...")

    generar_pdfs_por_alumno(
        alumnos, args.pdf_base, args.output_dir, interleave_blank_pages=args.blank_pages
    )

    merged_path = merge_pdfs_in_folder(args.output_dir, args.merged)
    print(f"Merged PDF creado en: {merged_path}")
