from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class IngestedRecord:
    """Normalized result produced for each processed evidence item."""

    source_path: str
    source_uri: str
    sha256: str
    file_name: str
    observed_at: str
    extracted_text: str
    entities: dict[str, list[str]] = field(default_factory=dict)
    workflow_node: str = "unclassified"
    workflow_confidence: float = 0.0
    workflow_signals: list[str] = field(default_factory=list)

    @classmethod
    def empty_for_path(cls, path: Path, sha256: str) -> "IngestedRecord":
        absolute = path.expanduser().resolve()
        return cls(
            source_path=str(absolute),
            source_uri=absolute.as_uri(),
            sha256=sha256,
            file_name=path.name,
            observed_at=datetime.now(timezone.utc).isoformat(),
            extracted_text="",
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
