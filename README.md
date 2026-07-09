# MDM Operations Brain MVP

A local-first Master Data Management (MDM) Operations Brain. The current input channel scans or watches a OneDrive `Screenshots` folder, but the core model is business-process intelligence: it extracts operational text, identifies MDM systems and identifiers, classifies work into Master Data Management workflow nodes, and stores normalized evidence with links back to source images.

## What it does

- Watches or scans a local OneDrive evidence directory as an ingestion source.
- Extracts text from images with local Tesseract OCR via `pytesseract`.
- Supports sidecar `.txt` files for demos, tests, or environments without OCR installed.
- Extracts MDM operations entities such as systems, tickets, SQL objects, employee IDs, user IDs, email addresses, and workflow relationships.
- Classifies records into Master Data Management workflow nodes: Employee Lifecycle, Hiring, Assignment, Company Change, Calendar Change, Absence, Suspension, Termination, Access / Responsibilities, DMA, Buyer, Position, WebADI, Workday vs TERP Mismatch, SQL QC, Email Processing, Documentation, and Exception.
- Writes append-only JSONL and optional SQLite rows containing `file://` links to source evidence.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
mdm-ops-brain "$HOME/OneDrive/Pictures/Screenshots" --jsonl data/mdm_records.jsonl --sqlite data/mdm_records.sqlite
```

Continuously watch for new or updated source images:

```bash
mdm-ops-brain "$HOME/OneDrive/Pictures/Screenshots" --watch --interval 5 --sqlite data/mdm_records.sqlite
```

If Tesseract is unavailable, provide sidecar text files with matching stems:

```bash
mdm-ops-brain ./sample-evidence --sidecar-text-dir ./sample-text --jsonl data/demo.jsonl
```

## Knowledge graph

The first living MDM Operations Knowledge Graph is included in `graph/mdm_operations_graph.json` and `graph/mdm_operations_graph.graphml`. It models business nodes for System, Process, Workflow, Screen, Rule, Object, Person, Exception, and Evidence. Screenshot, Ticket, SQL Script, Email, Document, and Note inputs are represented as Evidence nodes that connect to existing workflow nodes instead of replacing them. The graph includes structural relationships such as BELONGS_TO, USES, UPDATES, VALIDATES, SHOWS, RELATED_TO, DEPENDS_ON, EXAMPLE_OF, and CREATED_FROM, plus evidence relationships SUPPORTS, CONFIRMS, CHANGES, CONTRADICTS, EXCEPTION_FOR, and IMPLEMENTS.

Workflow, Rule, and Object nodes carry `confidence`, `evidence_count`, `last_updated`, and `related_evidence` fields. New evidence can update confidence, detect contradictions, create exception links, and avoid duplicate evidence nodes.

Regenerate both graph exports locally with:

```bash
mdm-ops-graph --json graph/mdm_operations_graph.json --graphml graph/mdm_operations_graph.graphml
```

## Local graph visualization

A dependency-free local web app is available in `web/index.html`. It uses `graph/mdm_operations_graph.json` as the only source of truth and does not change the graph schema, node types, or relationship types.

The UI includes four tabs:

- **Dashboard**: total nodes, edges, workflows, systems, rules, evidence, exceptions, latest updated items, most connected items, and highest-evidence items.
- **Interactive Graph**: SVG graph rendering with node colors by type, node-type filtering, label search, clickable node details, connected nodes, and edge types.
- **Ticket Analysis**: paste ticket text to compare against graph workflows, systems, rules, and exceptions without ingesting or persisting anything.
- **Knowledge Statistics**: counts by node type, top connected nodes, low-evidence areas, and relationship mix.

Run it from the repository root with a local static server:

```bash
python -m http.server 8000
```

Then open <http://localhost:8000/web/> in your browser.

On Windows:

1. Install Python 3 if `py --version` or `python --version` does not already work.
2. Open PowerShell.
3. Change to the repository folder, for example:

   ```powershell
   cd C:\path\to\codex-test
   ```

4. Start the local web server:

   ```powershell
   py -m http.server 8000
   ```

   If `py` is unavailable, run `python -m http.server 8000` instead.
5. Open <http://localhost:8000/web/> in Edge, Chrome, or Firefox.
6. Leave PowerShell open while using the app; press `Ctrl+C` in PowerShell to stop the server.

## Output shape

Each JSONL line and SQLite row includes:

- `source_path` and `source_uri` for the original evidence image.
- `sha256`, `file_name`, and `observed_at` for traceability.
- `extracted_text` from OCR or sidecar text.
- `entities` with recognized Master Data Management systems, tickets, employee/user identifiers, SQL references, and workflow relationships.
- `workflow_node`, `workflow_confidence`, and `workflow_signals` for downstream operations routing.

## Local architecture

```text
OneDrive Screenshots folder
  -> source watcher
  -> OCR or sidecar text loader
  -> MDM entity and relationship extractor
  -> Master Data Management workflow classifier
  -> JSONL and/or SQLite stores
```

The MVP intentionally uses simple local components so the operations model can be validated on an analyst workstation before connecting to ServiceNow, Workday, TERP, MyTime, AD, email, documentation, or SQL quality-control systems.
