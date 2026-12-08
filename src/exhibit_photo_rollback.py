"""Apply a batch of exhibit photos with filesystem compensation."""
import argparse
import re
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from tempfile import NamedTemporaryFile


def filename(exhibit):
    """Derive a photo filename from a single exhibit identifier."""
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", exhibit):
        raise ValueError(f"invalid exhibit identifier: {exhibit}")
    return exhibit + ".svg"


def replace(path, content):
    """Replace one photo using a temporary file beside the destination."""
    with NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        staged = Path(temporary.name)
        try:
            temporary.write(content)
            temporary.close()
            staged.replace(path)
        finally:
            staged.unlink(missing_ok=True)


def apply(database, photos, entries):
    """Write all photo bytes and roll them back if catalog commit fails."""
    replacements = {}
    for entry in entries:
        exhibit, delimiter, source = entry.partition("=")
        if not delimiter or exhibit in replacements:
            raise ValueError("use distinct EXHIBIT=FILE assignments")
        target = photos / filename(exhibit)
        replacements[exhibit] = (target, Path(source).read_bytes())
    changed = []
    try:
        with database:
            database.execute("BEGIN IMMEDIATE")
            for target, content in replacements.values():
                original = target.read_bytes() if target.exists() else None
                replace(target, content)
                changed.append((target, original))
            database.executemany(
                "INSERT INTO photos VALUES (?, ?) ON CONFLICT(exhibit) DO UPDATE SET file=excluded.file",
                ((exhibit, target.name) for exhibit, (target, _) in replacements.items()),
            )
    except (OSError, sqlite3.Error) as error:
        failures = []
        for target, original in reversed(changed):
            try:
                if original is None:
                    target.unlink(missing_ok=True)
                else:
                    replace(target, original)
            except OSError as recovery_error:
                failures.append(str(recovery_error))
        if failures:
            raise OSError(f"{error}; restore failed: {', '.join(failures)}") from error
        raise


def main():
    """Initialize a catalog, update a photo batch, or print an exhibit photo."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init")
    update = commands.add_parser("apply")
    update.add_argument("entries", nargs="+")
    show = commands.add_parser("show")
    show.add_argument("exhibit")
    args = parser.parse_args()
    folder = args.root / "photos"
    catalog = args.root / "catalog.sqlite3"
    try:
        if args.command == "init":
            folder.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(catalog)) as database:
                database.execute("CREATE TABLE IF NOT EXISTS photos(exhibit TEXT PRIMARY KEY, file TEXT)")
        else:
            uri = catalog.resolve().as_uri() + ("?mode=ro" if args.command == "show" else "?mode=rw")
            with closing(sqlite3.connect(uri, uri=True)) as database:
                if args.command == "apply":
                    apply(database, folder, args.entries)
                else:
                    expected = filename(args.exhibit)
                    row = database.execute("SELECT file FROM photos WHERE exhibit=?", (args.exhibit,)).fetchone()
                    if row != (expected,):
                        raise ValueError(f"photo unavailable for {args.exhibit}")
                    sys.stdout.buffer.write((folder / expected).read_bytes())
    except (OSError, ValueError, sqlite3.Error) as error:
        print(error, file=sys.stderr)
        return 2
    return 0
