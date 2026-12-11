"""Machine C research page loader: arguments, failure modes, regression counts."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
AGG = ROOT / "orchestration" / "machine-c-runs" / "runs-out" / "AGG" / "aggregate.py"
R1 = ROOT / "orchestration" / "machine-c-runs" / "runs-out" / "R1"
R2 = ROOT / "orchestration" / "machine-c-runs" / "runs-out" / "R2"
R3 = ROOT / "data" / "private" / "machine-c" / "orchestration" / "machine-c-runs" / "runs-out" / "R3"
SNAP = ROOT / "data" / "exports" / "snapshots" / "2026-12-04" / "snapshot.json"

needs_data = pytest.mark.skipif(not (R3.is_dir() and SNAP.is_file()), reason="private R3 or snapshot absent")


def run(*args):
    return subprocess.run([sys.executable, "-I", str(AGG), *map(str, args)], capture_output=True, text=True, cwd=ROOT)


def agg(tmp_path, folders, today="2026-12-10", name="out"):
    cmd = []
    for f in folders:
        cmd += ["--records", f]
    out = tmp_path / name
    p = run(*cmd, "--snapshot", SNAP, "--today", today, "--out", out)
    return p, out / "aggregate.json"


def test_help_resolves_defaults():
    p = run("--help")
    assert p.returncode == 0
    for flag in ("--records", "--snapshot", "--today", "--out"):
        assert flag in p.stdout


def test_missing_folder_fails(tmp_path):
    p = run("--records", tmp_path / "nope", "--snapshot", SNAP, "--out", tmp_path / "o")
    assert p.returncode != 0 and "missing" in p.stderr


def test_missing_snapshot_fails(tmp_path):
    p = run("--records", R1, "--snapshot", tmp_path / "nope.json", "--out", tmp_path / "o")
    assert p.returncode != 0 and "snapshot not found" in p.stderr


@needs_data
def test_duplicate_id_fails(tmp_path):
    dup = tmp_path / "R1copy"
    shutil.copytree(R1, dup)
    p, _ = agg(tmp_path, [R1, dup])
    assert p.returncode != 0 and "duplicate record id" in p.stderr


@needs_data
def test_regression_counts(tmp_path):
    p, out = agg(tmp_path, [R1, R2, R3])
    assert p.returncode == 0, p.stderr
    c = json.loads(out.read_text(encoding="utf-8"))["counts"]
    assert c["records_total"] == 18 and c["landings_total"] == 90
    assert c["landings_by_status"] == {"EXISTS": 38, "UNUSED": 3, "BUILD": 49}
    recs = json.loads(out.read_text(encoding="utf-8"))["records"]
    st = [r["expiry_status"] for r in recs]
    assert st.count("EXPIRED") == 8 and st.count("ACTIVE") == 0 and sum(r["expires_at"] is None for r in recs) == 10


@needs_data
def test_today_changes_expiry(tmp_path):
    def active(today, name):
        p, out = agg(tmp_path, [R1, R2, R3], today=today, name=name)
        assert p.returncode == 0, p.stderr
        return sum(r.get("expiry_status") == "ACTIVE" for r in json.loads(out.read_text(encoding="utf-8"))["records"])
    assert active("2000-01-01", "early") > active("2026-12-10", "late") == 0
