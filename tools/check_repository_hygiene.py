"""Keep research artifacts and special-character paths out of the Git index, and hand-written
sources small enough for GitHub to highlight them.

GitHub's file view stops highlighting a file above 512,000 bytes: runtime.py lost it at 515,461
bytes (v0.11.0) and was split into parts (tools/split_runtime.py). A tracked source file (by
suffix, SOURCE_SUFFIXES) above SOURCE_LIMIT fails the check unless GENERATED names it."""

import os
from pathlib import Path
import re
import subprocess
import sys

SOURCE_LIMIT = 512000
SOURCE_SUFFIXES = (".py", ".c", ".h", ".sh", ".lean", ".js", ".mjs", ".md", ".toml", ".yml")
# generated data files, which no one edits: what writes each
GENERATED = {
    "lib/_pystachy_unicodedata_names.py": "tools/unicodedata_tables.py",
}


def oversized(root: Path, paths) -> tuple[list[str], list[str]]:
    """(tracked sources above SOURCE_LIMIT that GENERATED does not name, tracked files that
    GENERATED names although they are no longer above it)."""
    big = []
    small = []
    for path in sorted(paths):
        if path.endswith(SOURCE_SUFFIXES):
            try:
                size = os.lstat(root / path).st_size
            except OSError:
                continue  # (a removal not yet staged: the index's other checks see it)
            if size > SOURCE_LIMIT:
                big.append(path)
            elif path in GENERATED:
                small.append(path)
    return [p for p in big if p not in GENERATED], small


def check(root: Path) -> int:
    """Check tracked/staged paths, including ignored files already in the index."""
    try:
        result = subprocess.run(
            ["git", "ls-files", "--cached", "--full-name", "-z"],
            cwd=root, capture_output=True, check=True,
        )
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"repository hygiene: cannot read Git index: {error}", file=sys.stderr)
        return 2
    paths = {path for path in result.stdout.split(b"\0") if path}
    forbidden = sorted({os.fsdecode(path) for path in paths
                        if path == b"research" or path.startswith(b"research/")})
    unusual = sorted(os.fsdecode(path) for path in paths
                     if not re.fullmatch(rb"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*", path))
    if forbidden:
        print("repository hygiene: research artifacts belong on a separate research branch; "
              "promote maintained tests/tools separately:", file=sys.stderr)
        for path in forbidden:
            print(f"  {path!r}", file=sys.stderr)
    if unusual:
        print("repository hygiene: tracked path components may contain only "
              "ASCII letters, digits, '.', '_' and '-'; generate special-character "
              "test paths in temporary directories:", file=sys.stderr)
        for path in unusual:
            print(f"  {path!r}", file=sys.stderr)
    big, stale = oversized(root, {os.fsdecode(path) for path in paths})
    if big:
        print(f"repository hygiene: hand-written sources above {SOURCE_LIMIT} bytes, past which GitHub "
              "shows a file without highlighting; split them (as tools/split_runtime.py splits "
              "runtime.py), or name a generated file in GENERATED:", file=sys.stderr)
        for path in big:
            print(f"  {path!r}: {os.lstat(root / path).st_size} bytes", file=sys.stderr)
    if stale:
        print(f"repository hygiene: GENERATED names files that are no longer above {SOURCE_LIMIT} "
              "bytes; remove them from it:", file=sys.stderr)
        for path in stale:
            print(f"  {path!r}", file=sys.stderr)
    if forbidden or unusual or big or stale:
        return 1
    print("repository hygiene: tracked paths are clean, and no hand-written source is above "
          f"{SOURCE_LIMIT} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(check(Path(__file__).resolve().parent.parent))
