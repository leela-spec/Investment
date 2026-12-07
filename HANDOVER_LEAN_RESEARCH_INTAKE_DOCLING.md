# Handover: Lean Research Intake Pipeline (IBM Docling + Trafilatura + Obsidian Clipper)

> **Role & Purpose**: Technical handover specification for an incoming AI Systems Engineer to implement the zero-container, 0 MB idle RAM research intake pipeline for IPOS, replacing Karakeep and standalone ingestion sidecars per **ADR-003**.  
> **Repository Root**: `C:\GitDev\Investment` on branch `main`.  
> **Status**: Approved Architecture Handover (replaces `HANDOVER_RESEARCH_INTAKE_BOOTSTRAP.md` Karakeep dependencies).  
> **Date**: 2026-11-03.  

---

## 1. Executive Summary: What We Are Building & Why

Per **ADR-003**, Karakeep (`M07`) and Activepieces (`M04`) are removed from the qualitative research custody critical path because:
1. They consumed ~1.2 GB to 2.0 GB of continuous RAM for 7 containers.
2. Karakeep cannot parse complex financial PDF tables, cannot transcribe seminar audio, and produces zero structured claims without manual JSON entry.
3. Activepieces was stripped of all investment/scoring logic, becoming a redundant cron/webhook forwarder.

### The Replacement Stack (0 MB Idle RAM)
Instead of 24/7 web apps, IPOS adopts a **pure-Python, on-demand batch intake architecture**:
1. **Web Articles**: [Obsidian Web Clipper](https://github.com/obsidianmd/obsidian-clipper) (browser extension) + [Trafilatura](https://trafilatura.readthedocs.io/) (pure-Python article extractor).
2. **Financial PDFs & Central Bank Reports**: [IBM Docling](https://github.com/DS4SD/docling) (`docling`), preserving multi-column layouts, tables, and page-level character spans.
3. **Seminar Videos/Audio**: Native toolchain (`yt-dlp` + `WhisperX` + `PySceneDetect` + `FFmpeg`) proven in `E05`.
4. **Structured Claim Extraction**: [Instructor](https://python.useinstructor.com/) + Pydantic calling low-cost OpenRouter models (Gemini Flash, DeepSeek-V3).
5. **Deterministic Grounding & FTS5 Custody**: Existing [`ipos/evidence/claims.py`](file:///c:/GitDev/Investment/ipos/evidence/claims.py) (`verify_quote_grounding()`), [`ipos/evidence/document_adapter.py`](file:///c:/GitDev/Investment/ipos/evidence/document_adapter.py) (`verify_pdf_quote()`), and [`ipos/evidence/ingest.py`](file:///c:/GitDev/Investment/ipos/evidence/ingest.py) (`evidence.db` SQLite FTS5).

---

## 2. End-to-End IPO Process Architecture

```mermaid
flowchart TD
    subgraph SOURCES["Research Sources"]
        URL["Web Article / Substack URL"]
        PDF["Institutional PDF / Research Report"]
        VIDEO["Seminar Video / Audio (Sources/)"]
    end

    subgraph INTAKE["Stage 1: Deterministic On-Demand Parsing"]
        TRAF["Trafilatura / Obsidian Clipper\nExtracts clean Markdown + metadata\n(0 MB server RAM)"]
        DOCLING["IBM Docling (Python)\nDocLayNet + TableFormer models\nPreserves tables, cell coordinates & pages"]
        WHISPER["WhisperX + PySceneDetect (E05)\nPhoneme-aligned transcript JSON\n+ SHA-256 chart slide JPGs"]
        URL --> TRAF
        PDF --> DOCLING
        VIDEO --> WHISPER
    end

    subgraph DROP["data/inbox/research/<drop_id>/"]
        RAW["Immutable Research Drop:\n• normalized.md\n• manifest.json\n• tables.json (from Docling)\n• slide_frames/*.jpg (from SceneDetect)"]
        TRAF --> RAW
        DOCLING --> RAW
        WHISPER --> RAW
    end

    subgraph EXTRACTION["Stage 2: Constrained LLM Extraction (Instructor)"]
        LLM["Instructor + Pydantic -> OpenRouter\nStrictly outputs ExtractedClaim & WatchItem schemas\n(Pennies per million tokens)"]
        RAW --> LLM
    end

    subgraph GROUNDING["Stage 3: Deterministic Anti-Hallucination Gate"]
        GATE["verify_quote_grounding() & verify_pdf_quote()\n• Whitespace-normalized exact substring match\n• Zero fuzzy matching; fail-closed\n• Rejects any hallucinated numbers/quotes"]
        LLM --> GATE
    end

    subgraph PERSISTENCE["Stage 4: Evidence Custody & FTS5 Search"]
        DB[("evidence.db\n(SQLite FTS5 - 0 MB Daemon RAM)")]
        REG["action_watch_register.json\n(Single-Writer FSM)"]
        GATE -->|Passed Quotes| DB
        GATE -->|Passed Claims| REG
    end

    subgraph DOWNSTREAM["Stage 5: Quantitative IPOS Decision Engine"]
        QUANT["ipos weekly run\n• 126 Seminar Rules (rule_engine.py)\n• Riskfolio-Lib 7.3.0 Optimizer\n• report.html & staged order tickets\n• telegram.py private alert"]
        REG --> QUANT
    end
```

---

## 3. Tool Specifications & Implementation Code

### Tool A: IBM Docling for Financial PDFs
IBM Docling uses layout analysis and table structure recognition models to convert complex PDFs into structured Markdown and JSON representations while preserving page numbers and cell coordinates.

#### Installation:
```powershell
uv add docling
```

#### Python Adapter Pattern (`ipos/evidence/docling_adapter.py`):
```python
"""IBM Docling adapter for financial PDF extraction."""
from pathlib import Path
from docling.document_converter import DocumentConverter

def parse_financial_pdf(pdf_path: Path) -> dict:
    """Parse PDF preserving tables, structural layout, and page coordinates."""
    converter = DocumentConverter()
    result = converter.convert(pdf_path)
    doc = result.document

    markdown_text = doc.export_to_markdown()
    tables_data = []
    for idx, table in enumerate(doc.tables):
        tables_data.append({
            "table_index": idx,
            "markdown": table.export_to_markdown(),
            "dataframe": table.export_to_dataframe().to_dict(orient="records"),
        })

    return {
        "text": markdown_text,
        "tables": tables_data,
        "page_count": len(doc.pages) if hasattr(doc, "pages") else None,
    }
```

### Tool B: Trafilatura for Web Articles & Newsletters
Trafilatura is a lightweight, battle-tested Python library that extracts clean text from HTML while discarding navigation, footers, advertisements, and legal boilerplate.

#### Installation:
```powershell
uv add trafilatura
```

#### Python Ingest Pattern:
```python
"""Trafilatura URL fetcher for clean market articles."""
import trafilatura

def fetch_web_article(url: str) -> dict | None:
    """Fetch URL and extract clean markdown content with metadata."""
    downloaded = trafilatura.fetch_url(url)
    if not downloaded:
        return None
    
    metadata = trafilatura.extract_metadata(downloaded)
    text = trafilatura.extract(
        downloaded,
        output_format="markdown",
        include_links=True,
        include_images=False,
        include_tables=True,
    )
    
    return {
        "title": metadata.title if metadata else None,
        "author": metadata.author if metadata else None,
        "date": metadata.date if metadata else None,
        "text": text,
        "url": url,
    }
```

### Tool C: Obsidian Web Clipper Template
When clipping from a desktop browser, configure Obsidian Web Clipper with this JSON template to drop files directly into `data/inbox/research/`:

```json
{
  "schema_version": "0.1.0",
  "name": "IPOS Research Drop",
  "behavior": "create",
  "noteContentFormat": "---\nsource_url: \"{{url}}\"\ntitle: \"{{title}}\"\nclipped_at: \"{{date:YYYY-MM-DDTHH:mm:ssZ}}\"\nauthor: \"{{author}}\"\nstatus: \"pending_extraction\"\n---\n\n# {{title}}\n\n{{content}}",
  "path": "C:/GitDev/Investment/data/inbox/research/clip_{{date:YYYYMMDD_HHmmss}}.md"
}
```

---

## 4. The Anti-Hallucination Grounding Rule (Mandatory)

Incoming engineers must strictly enforce the existing grounding verification functions in `ipos/evidence/`:
1. **Never match fuzzily**: Quotes extracted by LLMs must be verified by [`verify_quote_grounding()`](file:///c:/GitDev/Investment/ipos/evidence/claims.py#L71-L155) for audio/video transcripts and [`verify_pdf_quote()`](file:///c:/GitDev/Investment/ipos/evidence/document_adapter.py#L49-L65) for text/PDF documents.
2. **Whitespace-normalization only**: Strip trailing/leading spaces, normalize multiple spaces to one, but never tolerate word omissions or invented numbers.
3. **Fail-Closed**: If a candidate claim fails quote verification, it must be marked `REJECTED_UNGROUNDED` and quarantined. It must **never** enter `data/action_watch_register.json`.

---

## 5. Verification Commands for the Incoming Engineer

Before and after making changes, run:
```powershell
# 1. Verify reality battery (MUST pass 5/5)
uv run python 06_modular_pipeline_alignment/audit/verify_reality_battery.py

# 2. Run test suite (MUST pass 271+ tests)
uv run pytest

# 3. Verify repository QA
uv run python scripts/qa_repo.py
```
