"""Build dist/project.zip in the layout the assignment asks for:

    project.zip
      |--- report.pdf
      |--- source_code/   (every file tracked by git, minus junk)

Usage:
    python -m scripts.package_submission --report path/to/report.pdf
    python -m scripts.package_submission --report report.pdf --no-data   # leave out data/*.jsonl
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
JUNK_NAMES = {".DS_Store", "Thumbs.db"}
JUNK_PARTS = {"__pycache__", ".pytest_cache", ".venv", ".idea", ".vscode", "dist"}


def tracked_files() -> list:
    output = subprocess.run(
        ["git", "ls-files"], cwd=PROJECT_ROOT, check=True, capture_output=True, text=True
    ).stdout
    return [Path(line) for line in output.splitlines() if line]


def is_junk(path: Path) -> bool:
    return path.name in JUNK_NAMES or path.suffix in {".pyc", ".class"} or bool(JUNK_PARTS & set(path.parts))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--report", type=Path, required=True, help="the final report.pdf")
    parser.add_argument("--no-data", action="store_true", help="leave out data/*.jsonl")
    parser.add_argument("--out", type=Path, default=PROJECT_ROOT / "dist" / "project.zip")
    args = parser.parse_args()

    if not args.report.is_file():
        sys.exit(f"Report not found: {args.report}")
    files = [f for f in tracked_files() if not is_junk(f)]
    if args.no_data:
        files = [f for f in files if f.parts[0] != "data"]

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.out, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.write(args.report, "report.pdf")
        for relative in files:
            archive.write(PROJECT_ROOT / relative, str(Path("source_code") / relative))
    size_mb = args.out.stat().st_size / 1_000_000
    print(f"Wrote {args.out} ({len(files)} source files + report.pdf, {size_mb:.1f} MB)")


if __name__ == "__main__":
    main()
