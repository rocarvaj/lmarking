import qrcode
import fitz  # PyMuPDF
from pathlib import Path

def generar_qr(id_alumno, carpeta_qrs):
    qr = qrcode.make(id_alumno)
    qr_path = carpeta_qrs / f"{id_alumno}.png"
    qr.save(qr_path)
    return qr_path

def agregar_qr_a_pdf(pdf_base_path, qr_path, output_path):
    doc = fitz.open(pdf_base_path)
    qr_img = open(qr_path, "rb").read()

    for page in doc:
        rect = fitz.Rect(page.rect.width - 100, 0, page.rect.width, 100)  # esquina sup. der.
        page.insert_image(rect, stream=qr_img)

    doc.save(output_path)

def generar_pdfs_por_alumno(lista_alumnos, pdf_base_path, carpeta_salida):
    Path(carpeta_salida).mkdir(exist_ok=True)
    carpeta_qrs = Path("qrs")
    carpeta_qrs.mkdir(exist_ok=True)

    for alumno in lista_alumnos:
        id_alumno = alumno["id"]
        qr_path = generar_qr(id_alumno, carpeta_qrs)
        output_path = Path(carpeta_salida) / f"{id_alumno}.pdf"
        agregar_qr_a_pdf(pdf_base_path, qr_path, output_path)

# Ejemplo de uso
lista_alumnos = [{"id": "A123"}, {"id": "B456"}, {"id": "C789"}]
generar_pdfs_por_alumno(lista_alumnos, "formulario_base.pdf", "salida_pdfs")