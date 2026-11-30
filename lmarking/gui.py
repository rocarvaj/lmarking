"""Interfaz gráfica (Gradio). Corre localmente: los datos no salen del computador."""

from __future__ import annotations

import tempfile
from pathlib import Path

import gradio as gr

from .escanear import procesar_escaneo
from .imprimir import generar_impresion
from .moodle_csv import nombre_evaluacion, nombre_tarea_por_defecto

AYUDA_CSV = (
    "En Moodle: Tarea → **Ver todas las entregas** → Acción sobre las calificaciones → "
    "**Descargar hoja de calificaciones**."
)


def _carpeta_trabajo() -> Path:
    return Path(tempfile.mkdtemp(prefix="lmarking_"))


def _nombre_original(archivo) -> str:
    # Gradio entrega una ruta temporal; conservamos el nombre que subió el usuario.
    return Path(getattr(archivo, "orig_name", None) or str(archivo)).name


def accion_imprimir(csv_file, pdf_file, paginas_blanco, progress=gr.Progress()):
    if not csv_file or not pdf_file:
        raise gr.Error("Sube el CSV de Moodle y el PDF del enunciado.")
    evaluacion = nombre_evaluacion(_nombre_original(csv_file))
    salida = _carpeta_trabajo() / f"{evaluacion}_imprimir.pdf"
    try:
        ruta, advertencias, n = generar_impresion(
            csv_file, pdf_file, salida,
            paginas_blanco=paginas_blanco,
            progreso=lambda i, t: progress(i / t, desc=f"Alumno {i} de {t}"),
        )
    except ValueError as e:
        raise gr.Error(str(e))
    texto = f"✅ {n} copias generadas."
    if advertencias:
        texto += "\n\n⚠️ Advertencias:\n" + "\n".join(f"- {a}" for a in advertencias)
    return str(ruta), texto


def autocompletar_tarea(csv_file):
    return nombre_tarea_por_defecto(_nombre_original(csv_file)) if csv_file else ""


def accion_escanear(csv_file, escaneos, tarea, progress=gr.Progress()):
    if not csv_file or not escaneos:
        raise gr.Error("Sube el CSV de Moodle y al menos un PDF escaneado.")
    nombre_csv = _nombre_original(csv_file)
    evaluacion = nombre_evaluacion(nombre_csv)
    try:
        res = procesar_escaneo(
            csv_file, list(escaneos), _carpeta_trabajo(),
            tarea=(tarea or "").strip() or nombre_tarea_por_defecto(nombre_csv),
            zip_nombre=f"{evaluacion}_retroalimentacion.zip",
            progreso=lambda i, t: progress(i / t, desc=f"Página {i} de {t}"),
        )
    except ValueError as e:
        raise gr.Error(str(e))
    archivos = [str(p) for p in (res.zip_path, res.revisar_path) if p]
    return archivos, res.resumen().replace(str(res.zip_path), res.zip_path.name if res.zip_path else "")


def construir_app() -> gr.Blocks:
    with gr.Blocks(title="lmarking") as app:
        gr.Markdown(
            "# lmarking\nEvaluaciones impresas con QR y retroalimentación para Moodle. "
            "Todo se procesa en este computador."
        )
        with gr.Tab("1. Imprimir"):
            gr.Markdown("Genera un PDF con una copia del enunciado por alumno, con su QR, nombre e ID.\n\n" + AYUDA_CSV)
            with gr.Row():
                csv_i = gr.File(label="CSV de calificaciones (Moodle)", file_types=[".csv"])
                pdf_i = gr.File(label="PDF del enunciado", file_types=[".pdf"])
            blanco = gr.Checkbox(label="Intercalar páginas en blanco (para imprimir a doble cara y responder atrás)")
            btn_i = gr.Button("Generar PDF para imprimir", variant="primary")
            out_i = gr.File(label="PDF para imprimir")
            msg_i = gr.Markdown()
            btn_i.click(accion_imprimir, [csv_i, pdf_i, blanco], [out_i, msg_i])

        with gr.Tab("2. Escanear y subir a Moodle"):
            gr.Markdown(
                "Sube el escaneo de las pruebas corregidas (puede ser en varios PDFs, en cualquier orden). "
                "Se genera un ZIP para subir en Moodle: Tarea → Ver todas las entregas → "
                "Acción sobre las calificaciones → **Subir varios archivos de retroalimentación en un ZIP**."
            )
            with gr.Row():
                csv_e = gr.File(label="El mismo CSV usado para imprimir", file_types=[".csv"])
                pdf_e = gr.File(label="PDF(s) escaneado(s)", file_types=[".pdf"], file_count="multiple")
            tarea = gr.Textbox(label="Nombre de la tarea (aparece en los nombres de archivo)")
            csv_e.change(autocompletar_tarea, csv_e, tarea)
            btn_e = gr.Button("Procesar escaneo", variant="primary")
            out_e = gr.File(label="Resultados", file_count="multiple")
            msg_e = gr.Textbox(label="Resumen", lines=12, interactive=False)
            btn_e.click(accion_escanear, [csv_e, pdf_e, tarea], [out_e, msg_e])

        gr.Markdown("<div style='text-align:center;opacity:0.7'>Desarrollado por <a href='https://github.com/rocarvaj' target='_blank'>Rodolfo Carvajal</a></div>")
    return app


def lanzar(puerto: int = 7860, abrir_navegador: bool = True) -> None:
    # server_name="127.0.0.1": solo accesible desde este computador.
    construir_app().queue().launch(
        server_name="127.0.0.1", server_port=puerto, inbrowser=abrir_navegador
    )
