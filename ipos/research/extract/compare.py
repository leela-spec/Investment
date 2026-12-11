r"""Compare an automatic extraction with the hand-built golden set: found / missed / extra per chunk kind and per proposed type.

  .venv\Scripts\python.exe -I -m ipos.research.extract.compare <golden folder> <auto folder>
A golden record is 'found' when an automatic record's quote overlaps it (one contains the other, or token overlap >= 0.5).
"""
from __future__ import annotations

from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys


def _ns(s: str) -> str:
    return re.sub(r"\s+", "", s)


def _tokens(s: str) -> set[str]:
    return set(re.findall(r"\w+", s.lower()))


def _same(a: str, b: str) -> bool:
    na, nb = _ns(a), _ns(b)
    if na in nb or nb in na:
        return True
    ta, tb = _tokens(a), _tokens(b)
    return bool(ta and tb) and len(ta & tb) / min(len(ta), len(tb)) >= 0.5 and len(ta & tb) / len(ta | tb) >= 0.35


def _load(folder: Path):
    recs = json.loads((folder / "highlights.json").read_text(encoding="utf-8"))
    chunks = json.loads((folder / "chunks.json").read_text(encoding="utf-8"))
    kind = {c["id"]: c["kind"] for c in chunks["chunks"]}
    return recs, kind


def compare(golden: Path, auto: Path) -> dict:
    g, gk = _load(golden)
    a, ak = _load(auto)
    found, missed = [], []
    used: set[str] = set()
    for r in g:
        hits = [x for x in a if x["locator"].get("page") == r["locator"].get("page") and _same(r["quote"], x["quote"])] or \
               [x for x in a if _same(r["quote"], x["quote"])]
        (found if hits else missed).append((r, hits))
        used.update(h["id"] for h in hits)
    extra = [x for x in a if x["id"] not in used]
    by_kind: dict[str, Counter] = defaultdict(Counter)
    for r, _ in found:
        by_kind[gk[r["chunk_id"]]]["found"] += 1
    for r, _ in missed:
        by_kind[gk[r["chunk_id"]]]["missed"] += 1
    for x in extra:
        by_kind[ak.get(x["chunk_id"], "?")]["extra"] += 1
    by_type: dict[str, Counter] = defaultdict(Counter)
    for r, _ in found:
        by_type[r.get("proposed_type") or "(native 7)"]["found"] += 1
    for r, _ in missed:
        by_type[r.get("proposed_type") or "(native 7)"]["missed"] += 1
    return {"golden": len(g), "auto": len(a), "found": len(found), "missed": len(missed), "extra": len(extra),
            "by_kind": {k: dict(v) for k, v in sorted(by_kind.items())}, "by_type": {k: dict(v) for k, v in sorted(by_type.items())},
            "missed_records": [{"id": r["id"], "kind": gk[r["chunk_id"]], "type": r.get("proposed_type") or r["highlight_type"],
                                "entity": r["entity"], "quote": r["quote"][:90]} for r, _ in missed],
            "extra_records": [{"id": x["id"], "kind": ak.get(x["chunk_id"]), "type": x.get("proposed_type") or x["highlight_type"],
                               "entity": x["entity"], "quote": x["quote"][:90]} for x in extra]}


if __name__ == "__main__":
    res = compare(Path(sys.argv[1]), Path(sys.argv[2]))
    print(json.dumps({k: v for k, v in res.items() if k not in ("missed_records", "extra_records")}, indent=1))
    if "--detail" in sys.argv:
        print(json.dumps({"missed": res["missed_records"], "extra": res["extra_records"]}, ensure_ascii=False, indent=1))
