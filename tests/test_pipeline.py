from __future__ import annotations

import json
from pathlib import Path

from mdm_ops_brain.entities import extract_entities
from mdm_ops_brain.pipeline import ingest_folder, process_image
from mdm_ops_brain.storage import JsonlStore, SqliteStore


MINIMAL_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc````\x00\x00"
    b"\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)


def test_extract_entities_and_classify_with_sidecar(tmp_path: Path) -> None:
    image = tmp_path / "mismatch.png"
    image.write_bytes(MINIMAL_PNG)
    sidecars = tmp_path / "text"
    sidecars.mkdir()
    (sidecars / "mismatch.txt").write_text(
        "ServiceNow INC-12345 reports Workday vs TERP mismatch for Employee ID 123456. "
        "User ID jsmith has manager relationship conflict and needs manual review.",
        encoding="utf-8",
    )

    result = process_image(image, sidecar_text_dir=sidecars)

    assert result.workflow_node == "Workday vs TERP Mismatch"
    assert result.entities["systems"] == ["ServiceNow", "Workday", "TERP"]
    assert result.entities["tickets"] == ["INC-12345"]
    assert result.entities["employee_ids"] == ["123456"]
    assert result.entities["user_ids"] == ["jsmith"]
    assert "manager" in result.entities["workflow_relationships"]
    assert result.source_uri.startswith("file://")


def test_jsonl_and_sqlite_outputs(tmp_path: Path) -> None:
    image = tmp_path / "sql_qc.png"
    image.write_bytes(MINIMAL_PNG)
    sidecars = tmp_path / "text"
    sidecars.mkdir()
    (sidecars / "sql_qc.txt").write_text(
        "SQL QC: SELECT employee_id FROM HR_EMPLOYEE_DIM WHERE employee_id = 123456 in TERP",
        encoding="utf-8",
    )

    jsonl_path = tmp_path / "out" / "items.jsonl"
    sqlite_path = tmp_path / "out" / "items.sqlite"
    json_store = JsonlStore(jsonl_path)
    sqlite_store = SqliteStore(sqlite_path)

    class Both:
        def write(self, item) -> None:  # noqa: ANN001
            json_store.write(item)
            sqlite_store.write(item)

    results = ingest_folder(tmp_path, Both(), sidecar_text_dir=sidecars)

    assert len(results) == 1
    payload = json.loads(jsonl_path.read_text(encoding="utf-8").splitlines()[0])
    assert payload["workflow_node"] == "SQL QC"
    assert payload["entities"]["sql_objects"] == ["HR_EMPLOYEE_DIM"]
    assert sqlite_path.exists()


def test_extract_entities_deduplicates() -> None:
    assert extract_entities("INC-100 INC-100 Workday workday user@example.com") == {
        "systems": ["Workday"],
        "tickets": ["INC-100"],
        "emails": ["user@example.com"],
    }
