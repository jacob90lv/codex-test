from __future__ import annotations

import json
from pathlib import Path
from xml.etree import ElementTree as ET

from mdm_ops_brain.graph import (
    EVIDENCE_RELATIONSHIPS,
    EVIDENCE_TYPES,
    NODE_TYPES,
    RELATIONSHIP_TYPES,
    EvidenceInput,
    build_initial_graph,
    export_initial_graph,
)


def test_initial_graph_contains_required_node_and_relationship_types() -> None:
    graph = build_initial_graph()
    graph_node_types = {node.type for node in graph.nodes}
    graph_relationship_types = {relationship.type for relationship in graph.relationships}

    assert NODE_TYPES <= graph_node_types
    assert RELATIONSHIP_TYPES <= graph_relationship_types


def test_initial_graph_contains_evidence_sources_as_evidence_nodes() -> None:
    graph = build_initial_graph()
    evidence_types = {node.properties["evidence_type"] for node in graph.nodes if node.type == "Evidence"}

    assert EVIDENCE_TYPES <= evidence_types


def test_initial_graph_contains_mdm_workflow_categories_with_living_metadata() -> None:
    graph = build_initial_graph()
    workflows = {node.label: node for node in graph.nodes if node.type == "Workflow"}

    assert "Workday vs TERP Mismatch" in workflows
    assert "SQL QC" in workflows
    assert "Employee Lifecycle" in workflows
    assert "Exception" in workflows
    for node in workflows.values():
        assert "confidence" in node.properties
        assert "evidence_count" in node.properties
        assert "last_updated" in node.properties
        assert "related_evidence" in node.properties


def test_ingesting_evidence_updates_confidence_without_duplicate_nodes() -> None:
    graph = build_initial_graph()
    initial_node_count = len(graph.nodes)
    target_id = "workflow:workday-vs-terp-mismatch"

    evidence = EvidenceInput(
        "Ticket",
        "INC-9000",
        "INC-9000 Workday TERP mismatch",
        text="ServiceNow INC-9000 confirms reconciliation evidence for employee 12345",
        target_ids=(target_id,),
        relationship="CONFIRMS",
        observed_at="2026-07-08T00:00:00+00:00",
    )
    graph.ingest_evidence(evidence)
    graph.ingest_evidence(evidence)

    workflow = graph.get_node(target_id)
    assert workflow is not None
    assert workflow.properties["confidence"] > 0.5
    assert "evidence:ticket:inc-9000" in workflow.properties["related_evidence"]
    assert len(graph.nodes) == initial_node_count + 1


def test_ingesting_contradiction_creates_exception() -> None:
    graph = build_initial_graph()
    target_id = "workflow:assignment"

    graph.ingest_evidence(
        EvidenceInput(
            "Note",
            "assignment-conflict",
            "Assignment conflict note",
            text="Contradicts the Assignment workflow due to manager conflict and manual review exception",
            target_ids=(target_id,),
            observed_at="2026-07-08T00:00:00+00:00",
        )
    )

    relationship_types = {relationship.type for relationship in graph.relationships if relationship.source == "evidence:note:assignment-conflict"}
    exception_nodes = [node for node in graph.nodes if node.type == "Exception" and "assignment" in node.id]
    assert "CONTRADICTS" in relationship_types
    assert "EXCEPTION_FOR" in relationship_types
    assert exception_nodes


def test_export_initial_graph_json_and_graphml(tmp_path: Path) -> None:
    json_path = tmp_path / "mdm_graph.json"
    graphml_path = tmp_path / "mdm_graph.graphml"

    graph = export_initial_graph(json_path, graphml_path)

    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["metadata"]["name"] == "MDM Operations Knowledge Graph"
    assert set(payload["metadata"]["relationship_types"]) >= EVIDENCE_RELATIONSHIPS
    assert len(payload["nodes"]) == len(graph.nodes)
    assert len(payload["relationships"]) == len(graph.relationships)

    graphml_root = ET.fromstring(graphml_path.read_text(encoding="utf-8"))
    assert graphml_root.tag.endswith("graphml")
