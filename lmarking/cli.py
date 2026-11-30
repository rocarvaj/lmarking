"""Línea de comandos: `lmarking imprimir`, `lmarking escanear`, `lmarking gui`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .moodle_csv import nombre_evaluacion, nombre_tarea_por_defecto


def _barra(prefijo: str):
    def f(i: int, n: int) -> None:
        print(f"\r{prefijo}: {i}/{n}", end="" if i < n else "\n", flush=True)

    return f


def cmd_imprimir(a: argparse.Namespace) -> int:
    from .imprimir import generar_impresion

    carpeta = Path(a.carpeta or nombre_evaluacion(a.csv))
    salida = carpeta / f"{nombre_evaluacion(a.csv)}_imprimir.pdf"
    ruta, advertencias, n = generar_impresion(
        a.csv,
        a.enunciado,
        salida,
        paginas_blanco=a.paginas_blanco,
        carpeta_individuales=carpeta / "individuales" if a.guardar_individuales else None,
        progreso=_barra("Generando copias"),
    )
    for adv in advertencias:
        print(f"⚠️  {adv}")
    print(f"✅ {n} copias en: {ruta}")
    return 0


def cmd_escanear(a: argparse.Namespace) -> int:
    from .escanear import procesar_escaneo

    evaluacion = nombre_evaluacion(a.csv)
    res = procesar_escaneo(
        a.csv,
        a.escaneos,
        a.carpeta or evaluacion,
        tarea=a.tarea or nombre_tarea_por_defecto(a.csv),
        zip_nombre=f"{evaluacion}_retroalimentacion.zip",
        previsualizar=a.previsualizar,
        progreso=_barra("Leyendo páginas"),
    )
    print(res.resumen())
    if a.previsualizar:
        print("(previsualización: no se escribió ningún archivo)")
    return 0


def cmd_gui(a: argparse.Namespace) -> int:
    from .gui import lanzar

    lanzar(puerto=a.puerto, abrir_navegador=not a.no_abrir)
    return 0


def construir_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="lmarking",
        description="Evaluaciones impresas personalizadas con QR y retroalimentación para Moodle.",
    )
    sub = p.add_subparsers(dest="comando", required=True)

    pi = sub.add_parser("imprimir", help="Genera el PDF para imprimir (una copia por alumno).")
    pi.add_argument("csv", help="CSV de calificaciones descargado desde la tarea de Moodle.")
    pi.add_argument("enunciado", help="PDF del enunciado/formulario base.")
    pi.add_argument("-b", "--paginas-blanco", action="store_true",
                    help="Intercala una página en blanco (con QR) tras cada página.")
    pi.add_argument("-c", "--carpeta", help="Carpeta de salida (por defecto: nombre del CSV).")
    pi.add_argument("--guardar-individuales", action="store_true",
                    help="Guarda además un PDF por alumno en <carpeta>/individuales.")
    pi.set_defaults(func=cmd_imprimir)

    pe = sub.add_parser("escanear", help="Procesa el escaneo y genera el ZIP para Moodle.")
    pe.add_argument("csv", help="El mismo CSV usado para imprimir.")
    pe.add_argument("escaneos", nargs="+", help="Uno o más PDFs escaneados.")
    pe.add_argument("-t", "--tarea",
                    help="Nombre de la tarea en los archivos (por defecto: inicio del nombre del CSV).")
    pe.add_argument("-c", "--carpeta", help="Carpeta de salida (por defecto: nombre del CSV).")
    pe.add_argument("-p", "--previsualizar", action="store_true",
                    help="Muestra el resumen sin escribir archivos.")
    pe.set_defaults(func=cmd_escanear)

    pg = sub.add_parser("gui", help="Abre la interfaz gráfica en el navegador.")
    pg.add_argument("--puerto", type=int, default=7860)
    pg.add_argument("--no-abrir", action="store_true", help="No abrir el navegador automáticamente.")
    pg.set_defaults(func=cmd_gui)
    return p


def main(argv: list[str] | None = None) -> int:
    a = construir_parser().parse_args(argv)
    try:
        return a.func(a)
    except (ValueError, FileNotFoundError, RuntimeError) as e:
        print(f"❌ {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
