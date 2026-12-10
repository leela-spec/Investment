"""Consistent copy of the TickView data directory for the weekly volume archive (RUN-11 B1).

`python sqlite_snapshot.py <src_dir> <dst_dir>`: every `*.db` is copied with the SQLite online backup API (the source
opens read-only, WAL included; a plain file copy would miss the uncheckpointed WAL), checked with
`PRAGMA integrity_check`, and reported as `<name> integrity=ok drawings=<n>`. `*-wal` and `*-shm` are skipped; other
regular files are copied unchanged. Exit 1 on any failure; no secrets are involved.
"""

import shutil
import sqlite3
import sys
from pathlib import Path
from urllib.parse import quote


def main(src: Path, dst: Path) -> int:
    dst.mkdir(parents=True, exist_ok=True)
    rc = 0
    for f in sorted(src.iterdir()):
        if not f.is_file() or f.name.endswith(("-wal", "-shm")):
            continue
        if not f.name.endswith(".db"):
            shutil.copy2(f, dst / f.name)
            continue
        try:
            a = sqlite3.connect(f"file:{quote(f.as_posix())}?mode=ro", uri=True, timeout=10)
            b = sqlite3.connect(dst / f.name)
            with b:
                a.backup(b)
            ok = b.execute("PRAGMA integrity_check").fetchone()[0]
            has = b.execute("SELECT 1 FROM sqlite_master WHERE name = 'drawings'").fetchone()
            n = b.execute("SELECT count(*) FROM drawings").fetchone()[0] if has else "-"
            a.close()
            b.close()
        except sqlite3.Error as exc:
            print(f"{f.name} FAILED {type(exc).__name__}: {exc}")
            rc = 1
            continue
        print(f"{f.name} integrity={ok} drawings={n}")
        rc = rc or (0 if ok == "ok" else 1)
    return rc


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
