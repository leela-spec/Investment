"""RUN-04: verify each highlight quote appears verbatim (whitespace-normalised) in the source,
and that quote_line is the line where the quote starts. Standard library only.
Usage: python -I verify_quotes.py   (paths are fixed below; Windows interpreter)"""
import json
import re
from pathlib import Path

ROOT = Path(r"C:\GitDev\Investment")
OUT = ROOT / "orchestration" / "machine-c-runs" / "runs-out" / "RUN-04"


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


def main():
    hl = json.loads((OUT / "highlights.json").read_text(encoding="utf-8"))
    src_path = ROOT / "Sources" / "The Elephant In The Room.md"
    lines = src_path.read_text(encoding="utf-8").split("\n")
    # normalised full text, with a map from normalised offset to source line
    parts, line_of = [], []
    pos = 0
    for n, ln in enumerate(lines, 1):
        t = norm(ln)
        if not t:
            continue
        sep = 1 if parts else 0
        pos += sep
        line_of.append((pos, n))
        parts.append(t)
        pos += len(t)
    full = " ".join(parts)

    def line_at(off):
        res = None
        for start, n in line_of:
            if start <= off:
                res = n
        return res

    results = []
    for r in hl["records"]:
        q = norm(r["quote"])
        off = full.find(q)
        found = off >= 0
        start_line = line_at(off) if found else None
        words = len(q.split())
        line_ok = found and start_line == r["quote_line"]
        results.append({
            "id": r["id"],
            "quote_found": found,
            "quote_line_claimed": r["quote_line"],
            "quote_line_computed": start_line,
            "quote_line_ok": line_ok,
            "words": words,
            "max_25_words_ok": words <= 25,
            "verified": bool(found and line_ok and words <= 25),
        })
    out = {
        "source": str(src_path),
        "method": "whitespace-normalised exact substring match; line = first source line of the match",
        "records": results,
        "verified_count": sum(1 for x in results if x["verified"]),
        "total": len(results),
    }
    (OUT / "verify_result.json").write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    for x in results:
        print(x["id"], "verified" if x["verified"] else "NOT VERIFIED", x)
    print(out["verified_count"], "/", out["total"])


main()
