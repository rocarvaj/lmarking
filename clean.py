#!/usr/bin/env -S uv run --script
# /// script
# dependencies = [
# ]
# ///

"""
Limpia el contenido de las carpetas de trabajo del repositorio.
"""

import argparse
from pathlib import Path


TARGET_FOLDERS = {
    "salida_pdfs": "salida_pdfs",
    "qrs": "qrs",
    "pdfs_por_alumno": "pdfs_por_alumno",
}


def delete_path_contents(directory: Path) -> tuple[list[Path], list[Path]]:
    """
    Elimina recursivamente el contenido de `directory` sin borrar la carpeta raíz.

    Devuelve dos listas:
    - archivos eliminados
    - subdirectorios eliminados
    """
    deleted_files: list[Path] = []
    deleted_dirs: list[Path] = []

    for entry in directory.iterdir():
        if entry.is_symlink() or entry.is_file():
            entry.unlink()
            deleted_files.append(entry)
            continue

        if entry.is_dir():
            nested_files, nested_dirs = delete_path_contents(entry)
            deleted_files.extend(nested_files)
            deleted_dirs.extend(nested_dirs)
            entry.rmdir()
            deleted_dirs.append(entry)

    return deleted_files, deleted_dirs


def clean_directories(base_dir: Path, targets: list[str]) -> dict[str, dict[str, object]]:
    """
    Limpia las carpetas indicadas relativas a `base_dir`.
    """
    summary: dict[str, dict[str, object]] = {}

    for target in targets:
        directory = base_dir / TARGET_FOLDERS[target]
        if not directory.exists():
            summary[target] = {
                "path": directory,
                "status": "missing",
                "deleted_files": [],
                "deleted_dirs": [],
            }
            continue

        if not directory.is_dir():
            raise NotADirectoryError(f"'{directory}' exists but is not a directory")

        deleted_files, deleted_dirs = delete_path_contents(directory)
        summary[target] = {
            "path": directory,
            "status": "cleaned",
            "deleted_files": deleted_files,
            "deleted_dirs": deleted_dirs,
        }

    return summary


def print_summary(summary: dict[str, dict[str, object]]) -> None:
    total_deleted_files = 0
    total_deleted_dirs = 0

    print("Resumen de limpieza:")
    for target in TARGET_FOLDERS:
        target_summary = summary.get(target)
        if target_summary is None:
            print(f"- {target}: omitido")
            continue

        path = Path(target_summary["path"])
        status = str(target_summary["status"])

        if status == "missing":
            print(f"- {target}: no existe ({path})")
            continue

        deleted_files = list(target_summary["deleted_files"])
        deleted_dirs = list(target_summary["deleted_dirs"])
        total_deleted_files += len(deleted_files)
        total_deleted_dirs += len(deleted_dirs)

        print(
            f"- {target}: {len(deleted_files)} archivo(s) eliminado(s), "
            f"{len(deleted_dirs)} carpeta(s) eliminada(s)"
        )
        for deleted_file in deleted_files:
            print(f"  * {deleted_file.relative_to(path.parent)}")

    print(
        f"Total: {total_deleted_files} archivo(s) eliminado(s), "
        f"{total_deleted_dirs} carpeta(s) eliminada(s)"
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Limpia el contenido de salida_pdfs, qrs y pdfs_por_alumno."
    )
    parser.add_argument(
        "--keep-salida-pdfs",
        action="store_true",
        help="No limpiar la carpeta salida_pdfs.",
    )
    parser.add_argument(
        "--keep-qrs",
        action="store_true",
        help="No limpiar la carpeta qrs.",
    )
    parser.add_argument(
        "--keep-pdfs-por-alumno",
        action="store_true",
        help="No limpiar la carpeta pdfs_por_alumno.",
    )
    args = parser.parse_args()

    targets = [
        target
        for target in TARGET_FOLDERS
        if not (
            (target == "salida_pdfs" and args.keep_salida_pdfs)
            or (target == "qrs" and args.keep_qrs)
            or (target == "pdfs_por_alumno" and args.keep_pdfs_por_alumno)
        )
    ]

    base_dir = Path(__file__).resolve().parent
    summary = clean_directories(base_dir, targets)
    print_summary(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
