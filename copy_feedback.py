#!/usr/bin/env -S uv run --script
# /// script
# dependencies = [
# ]
# ///

"""
copy_feedback.py

Usage:
    python copy_feedback.py "/path/to/Calificaciones-....csv" \
        --source-dir "/path/to/submissions" \
        --output-dir "./feedback-files" \
        [--recursive] [--dry-run]

This script reads a semicolon-separated CSV with headers including:
- `id` (student id)
- `Nombre completo` (full name)

For each row it looks for a file whose basename (without extension) equals the id,
copies it to `output-dir` and renames it to:
    <sanitized_Nombre completo>_<id>_assignsubmission_file_Test1.pdf

Notes:
- By default, the script searches for files in the same directory as the CSV.
- Use --recursive to search subdirectories recursively.
- Use --dry-run to see what would be copied without actually copying.
"""

import argparse
import csv
import re
import shutil
import sys
from pathlib import Path

FORBIDDEN_RE = re.compile(r'[\\/:*?"<>|]')  # Windows forbidden + a few others


def sanitize_name(name: str) -> str:
    """Return a filesystem-safe version of the full name.
    Replaces whitespace with underscores, removes forbidden characters,
    and collapses multiple underscores.
    """
    if not name:
        return "UNKNOWN"
    # Normalize whitespace
    s = name.strip()
    # Remove forbidden characters
    s = FORBIDDEN_RE.sub("", s)
    # Replace any sequence of whitespace with underscore
    s = re.sub(r"\s+", "_", s)
    # Remove anything that's not a letter, number, underscore, hyphen, or dot
    s = re.sub(r"[^\w\-.]", "", s, flags=re.UNICODE)
    # Collapse multiple underscores
    s = re.sub(r"_+", "_", s)
    return s or "UNKNOWN"


def find_file_by_id(id_value: str, search_dir: Path, recursive: bool):
    """Find files whose stem equals id_value under search_dir.
    Returns list of Path results (possibly empty).
    """
    if recursive:
        pattern = "**/*"
    else:
        pattern = "*"
    matches = []
    for p in search_dir.glob(pattern):
        if p.is_file():
            if p.stem == id_value:
                matches.append(p)
    return sorted(matches)


def detect_csv_delimiter(csv_path: Path) -> str:
    """Detect the CSV delimiter from the first chunk of the file."""
    with csv_path.open(newline="", encoding="utf-8-sig") as f:
        sample = f.read(4096)
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=';,')
        return dialect.delimiter
    except csv.Error:
        return ';'


def main():
    parser = argparse.ArgumentParser(
        description="Copy and rename submission files based on CSV."
    )
    parser.add_argument(
        "csv_path", type=Path, help="Path to the CSV file (semicolon-delimited)."
    )
    parser.add_argument(
        "--source-dir",
        "-s",
        type=Path,
        help="Directory to search for submission files. Defaults to CSV directory.",
    )
    parser.add_argument(
        "--output-dir",
        "-o",
        type=Path,
        default=Path("feedback-files"),
        help="Directory to copy renamed files into. Default: ./feedback-files",
    )
    parser.add_argument(
        "--recursive",
        "-r",
        action="store_true",
        help="Search source-dir recursively for files named by id.",
    )
    parser.add_argument(
        "--task-name",
        "-t",
        type=str,
        default="Submission",
        help="Task name to use in the renamed filename. Defaults to 'Submission'.",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Show actions without copying files."
    )
    args = parser.parse_args()

    csv_path: Path = args.csv_path
    if not csv_path.exists():
        print(f"CSV file not found: {csv_path}", file=sys.stderr)
        sys.exit(2)

    source_dir: Path = args.source_dir or csv_path.parent
    if not source_dir.exists() or not source_dir.is_dir():
        print(
            f"Source directory does not exist or is not a directory: {source_dir}",
            file=sys.stderr,
        )
        sys.exit(2)

    output_dir: Path = args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    def parse_id_value(row: dict) -> str:
        raw_id = (row.get("Identificador") or row.get("id") or "").strip()
        if not raw_id:
            return ""
        match = re.match(r"^(?:Participante\s*)?(\d+)$", raw_id, flags=re.IGNORECASE)
        return match.group(1) if match else raw_id

    # Read CSV
    delimiter = detect_csv_delimiter(csv_path)
    rows = []
    with csv_path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f, delimiter=delimiter)
        # Ensure expected headers exist
        if not reader.fieldnames or "Nombre completo" not in reader.fieldnames:
            print(
                f"CSV must include header 'Nombre completo'. Found: {reader.fieldnames}",
                file=sys.stderr,
            )
            sys.exit(2)
        if "Identificador" not in reader.fieldnames and "id" not in reader.fieldnames:
            print(
                f"CSV must include header 'Identificador' or 'id'. Found: {reader.fieldnames}",
                file=sys.stderr,
            )
            sys.exit(2)
        for r in reader:
            rows.append(r)

    missing = []
    copied = []
    duplicates = {}
    for r in rows:
        id_value = parse_id_value(r)
        full_name = (r.get("Nombre completo") or "").strip()
        if not id_value:
            missing.append((id_value, full_name, "no-id"))
            continue

        matches = find_file_by_id(id_value, source_dir, args.recursive)
        if not matches:
            missing.append((id_value, full_name, "not_found"))
            print(
                f"[MISSING] id={id_value} name='{full_name}' -> no file found in {source_dir} (recursive={args.recursive})"
            )
            continue

        if len(matches) > 1:
            duplicates[id_value] = matches
            print(
                f"[DUPLICATE] id={id_value} name='{full_name}' -> {len(matches)} matches, using first: {matches[0]}"
            )

        src = matches[0]

        # We don't use the sanitize_name function, Moodle likes spaces and weird characters
        # sanitized = sanitize_name(full_name)
        sanitized = full_name
        task_name = args.task_name.strip() or "Submission"
        dest_name = f"{sanitized}_{id_value}_assignsubmission_file_{task_name}.pdf"
        dest = output_dir / dest_name

        print(f"[COPY] {src} -> {dest}")
        if not args.dry_run:
            try:
                shutil.copy2(src, dest)
                copied.append((src, dest))
            except Exception as e:
                print(f"[ERROR] Failed copying {src} -> {dest}: {e}", file=sys.stderr)

    print("\nSummary:")
    print(f"  Total rows processed: {len(rows)}")
    print(f"  Files copied: {len(copied)}")
    print(f"  Missing files: {len(missing)}")
    print(f"  Duplicates reported: {len(duplicates)}")
    if missing:
        print("\nMissing details (first 20):")
        for t in missing[:20]:
            print(f"  id={t[0]} name='{t[1]}' reason={t[2]}")
    if duplicates:
        print("\nDuplicate details (first 20 ids):")
        for i, (idv, paths) in enumerate(duplicates.items()):
            if i >= 20:
                break
            print(f"  id={idv} -> {len(paths)} matches; examples: {paths[:3]}")


if __name__ == "__main__":
    main()
