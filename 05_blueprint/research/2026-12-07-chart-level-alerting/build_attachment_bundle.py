"""Concatenate the chart-alert spec bundle and evidence into one Gemini attachment.

Deterministic: fixed file order, no content changes. Re-run after any spec edit:
    python -I build_attachment_bundle.py
Writes DEEP_RESEARCH_ATTACHMENT_BUNDLE.md next to this script.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPECS = HERE.parents[1] / "specs" / "chart-alerts"

FILES = [
    HERE / "findings" / "E0_claims_for_verification.md",
    SPECS / "index.md",
    SPECS / "INTERACTIONS.md",
    SPECS / "FLOWS.md",
    SPECS / "price-feed.md",
    SPECS / "line-source.md",
    SPECS / "line-evaluator.md",
    SPECS / "rule-evaluator.md",
    SPECS / "event-store.md",
    SPECS / "digest-sender.md",
    SPECS / "operations.md",
    HERE / "ASSUMPTIONS.md",
    HERE / "findings" / "C2_tickview_integration_surface.md",
    HERE / "findings" / "C3_shared_infrastructure.md",
]


def main() -> None:
    parts = [
        "# Attachment bundle: IPOS chart-alert pipeline specs (generated, do not edit)\n",
        "Files in order. Each section starts with its repository path.\n",
    ]
    for f in FILES:
        rel = f.relative_to(HERE.parents[2]).as_posix()
        parts.append(f"\n\n=============== FILE: {rel} ===============\n\n")
        parts.append(f.read_text(encoding="utf-8"))
    out = HERE / "DEEP_RESEARCH_ATTACHMENT_BUNDLE.md"
    out.write_text("".join(parts), encoding="utf-8")
    print(f"{out.name}: {len(FILES)} files, {out.stat().st_size} bytes")


if __name__ == "__main__":
    main()
