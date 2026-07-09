from __future__ import annotations

import argparse
import json
from pathlib import Path

from .pipeline import ingest_folder, watch_folder
from .storage import JsonlStore, SqliteStore


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest local evidence into a Master Data Management Operations Brain.")
    parser.add_argument("folder", type=Path, help="OneDrive Screenshots/evidence folder to scan or watch")
    parser.add_argument("--jsonl", type=Path, default=Path("data/mdm_records.jsonl"), help="JSONL output path")
    parser.add_argument("--sqlite", type=Path, help="Optional SQLite database output path")
    parser.add_argument("--sidecar-text-dir", type=Path, help="Optional directory of .txt files keyed by source image stem")
    parser.add_argument("--watch", action="store_true", help="Continuously watch for new or changed source images")
    parser.add_argument("--interval", type=float, default=5.0, help="Polling interval in seconds when --watch is set")
    args = parser.parse_args()

    folder = args.folder.expanduser().resolve()
    if not folder.exists() or not folder.is_dir():
        raise SystemExit(f"Evidence folder does not exist or is not a directory: {folder}")

    stores = [JsonlStore(args.jsonl)]
    if args.sqlite:
        stores.append(SqliteStore(args.sqlite))

    store = MultiplexStore(stores)
    if args.watch:
        print(f"Watching {folder} for MDM source images. Press Ctrl+C to stop.")
        watch_folder(folder, store, sidecar_text_dir=args.sidecar_text_dir, interval=args.interval)
        return

    results = ingest_folder(folder, store, sidecar_text_dir=args.sidecar_text_dir)
    print(json.dumps({"ingested": len(results), "output": str(args.jsonl)}, indent=2))


class MultiplexStore:
    def __init__(self, stores: list[object]) -> None:
        self.stores = stores

    def write(self, item) -> None:  # noqa: ANN001 - keeps protocol lightweight for CLI composition
        for store in self.stores:
            store.write(item)


if __name__ == "__main__":
    main()
