from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from .classifier import WORKFLOW_RULES

NODE_TYPES = {
    "System",
    "Process",
    "Workflow",
    "Screen",
    "Rule",
    "Object",
    "Person",
    "Exception",
    "Evidence",
}

RELATIONSHIP_TYPES = {
    "BELONGS_TO",
    "USES",
    "UPDATES",
    "VALIDATES",
    "SHOWS",
    "RELATED_TO",
    "DEPENDS_ON",
    "EXAMPLE_OF",
    "CREATED_FROM",
    "SUPPORTS",
    "CONFIRMS",
    "CHANGES",
    "CONTRADICTS",
    "EXCEPTION_FOR",
    "IMPLEMENTS",
}

SYSTEMS = ("Workday", "TERP", "MyTime", "ServiceNow", "AD", "WebADI", "Email", "SQL")
OBJECTS = (
    "Employee",
    "Assignment",
    "Company",
    "Calendar",
    "Absence",
    "Access Responsibility",
    "Buyer Setup",
    "Position",
    "Exception Queue",
)
DOCUMENTS = ("MDM SOP", "Workflow Runbook", "SQL QC Checklist", "Exception Handling Guide")
SCREENS = ("Workday Worker Profile", "TERP Employee Form", "ServiceNow Ticket", "MyTime Calendar", "WebADI Upload")
SQL_SCRIPTS = ("Employee Lifecycle QC", "Workday TERP Reconciliation", "Access Responsibility Audit")
PEOPLE = ("MDM Analyst", "Data Steward", "HR Partner", "Approver")
EVIDENCE_TYPES = {"Screenshot", "Ticket", "SQL Script", "Email", "Document", "Note"}
EVIDENCE_RELATIONSHIPS = {"SUPPORTS", "CONFIRMS", "CHANGES", "CONTRADICTS", "EXCEPTION_FOR", "IMPLEMENTS"}
TRACKED_NODE_TYPES = {"Workflow", "Rule", "Object"}
DEFAULT_LAST_UPDATED = "1970-01-01T00:00:00+00:00"

WORKFLOW_SYSTEMS: dict[str, tuple[str, ...]] = {
    "Employee Lifecycle": ("Workday", "TERP", "ServiceNow"),
    "Hiring": ("Workday", "TERP", "ServiceNow"),
    "Assignment": ("Workday", "TERP"),
    "Company Change": ("Workday", "TERP"),
    "Calendar Change": ("Workday", "MyTime", "TERP"),
    "Absence": ("Workday", "MyTime"),
    "Suspension": ("Workday", "AD", "ServiceNow"),
    "Termination": ("Workday", "TERP", "AD", "ServiceNow"),
    "Access / Responsibilities": ("TERP", "AD", "ServiceNow"),
    "DMA": ("TERP", "ServiceNow"),
    "Buyer": ("TERP", "WebADI"),
    "Position": ("Workday", "TERP"),
    "WebADI": ("WebADI", "TERP"),
    "Workday vs TERP Mismatch": ("Workday", "TERP", "SQL", "ServiceNow"),
    "SQL QC": ("SQL", "TERP", "Workday"),
    "Email Processing": ("Email", "ServiceNow"),
    "Documentation": ("Email", "ServiceNow"),
    "Exception": ("ServiceNow", "Email"),
}

WORKFLOW_OBJECTS: dict[str, tuple[str, ...]] = {
    "Employee Lifecycle": ("Employee",),
    "Hiring": ("Employee", "Assignment"),
    "Assignment": ("Assignment", "Position"),
    "Company Change": ("Company", "Employee"),
    "Calendar Change": ("Calendar", "Assignment"),
    "Absence": ("Absence", "Employee"),
    "Suspension": ("Employee", "Access Responsibility"),
    "Termination": ("Employee", "Access Responsibility"),
    "Access / Responsibilities": ("Access Responsibility", "Employee"),
    "DMA": ("Employee", "Assignment"),
    "Buyer": ("Buyer Setup", "Employee"),
    "Position": ("Position",),
    "WebADI": ("Employee", "Assignment", "Buyer Setup"),
    "Workday vs TERP Mismatch": ("Employee", "Assignment", "Exception Queue"),
    "SQL QC": ("Employee", "Assignment", "Exception Queue"),
    "Email Processing": ("Exception Queue",),
    "Documentation": ("Exception Queue",),
    "Exception": ("Exception Queue",),
}


@dataclass(frozen=True, slots=True)
class EvidenceInput:
    evidence_type: str
    source_id: str
    label: str
    text: str = ""
    target_ids: tuple[str, ...] = ()
    relationship: str = "SUPPORTS"
    observed_at: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class GraphNode:
    id: str
    label: str
    type: str
    properties: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class GraphRelationship:
    id: str
    source: str
    target: str
    type: str
    properties: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class KnowledgeGraph:
    nodes: list[GraphNode] = field(default_factory=list)
    relationships: list[GraphRelationship] = field(default_factory=list)

    def add_node(self, node_id: str, label: str, node_type: str, **properties: Any) -> None:
        if node_type not in NODE_TYPES:
            raise ValueError(f"Unsupported node type: {node_type}")
        existing = self.get_node(node_id)
        if existing is None:
            self.nodes.append(GraphNode(node_id, label, node_type, properties))
            return
        existing.properties.update(properties)

    def get_node(self, node_id: str) -> GraphNode | None:
        return next((node for node in self.nodes if node.id == node_id), None)

    def add_relationship(self, source: str, target: str, rel_type: str, **properties: Any) -> None:
        if rel_type not in RELATIONSHIP_TYPES:
            raise ValueError(f"Unsupported relationship type: {rel_type}")
        rel_id = f"{source}-{rel_type}-{target}"
        if rel_id not in {relationship.id for relationship in self.relationships}:
            self.relationships.append(GraphRelationship(rel_id, source, target, rel_type, properties))

    def ingest_evidence(self, evidence: EvidenceInput) -> GraphNode:
        """Add or update an evidence node and refresh connected workflow knowledge."""
        if evidence.evidence_type not in EVIDENCE_TYPES:
            raise ValueError(f"Unsupported evidence type: {evidence.evidence_type}")
        if evidence.relationship not in EVIDENCE_RELATIONSHIPS:
            raise ValueError(f"Unsupported evidence relationship: {evidence.relationship}")

        observed_at = evidence.observed_at or _now()
        evidence_id = f"evidence:{_slug(evidence.evidence_type)}:{_slug(evidence.source_id)}"
        self.add_node(
            evidence_id,
            evidence.label,
            "Evidence",
            evidence_type=evidence.evidence_type,
            source_id=evidence.source_id,
            text=evidence.text,
            observed_at=observed_at,
            **evidence.metadata,
        )
        evidence_node = self.get_node(evidence_id)
        assert evidence_node is not None

        target_ids = evidence.target_ids or _infer_targets(self, evidence.text)
        detected_relationship = _detected_relationship(evidence)
        for target_id in target_ids:
            target = self.get_node(target_id)
            if target is None:
                continue
            relationship_type = detected_relationship if target.type in TRACKED_NODE_TYPES else evidence.relationship
            self.add_relationship(evidence_id, target_id, relationship_type, observed_at=observed_at)
            if target.type in TRACKED_NODE_TYPES:
                _refresh_tracked_node(target, evidence_id, relationship_type, observed_at)
            if relationship_type in {"CONTRADICTS", "EXCEPTION_FOR"}:
                self._record_exception(evidence_id, target_id, relationship_type, observed_at)
        return evidence_node

    def _record_exception(self, evidence_id: str, target_id: str, relationship_type: str, observed_at: str) -> None:
        exception_id = f"exception:{_slug(evidence_id)}:{_slug(target_id)}"
        if self.get_node(exception_id) is None:
            self.add_node(
                exception_id,
                f"Exception for {target_id}",
                "Exception",
                confidence=0.75 if relationship_type == "CONTRADICTS" else 0.65,
                evidence_count=1,
                last_updated=observed_at,
                related_evidence=[evidence_id],
            )
        self.add_relationship(evidence_id, exception_id, "EXCEPTION_FOR", observed_at=observed_at)
        self.add_relationship(exception_id, target_id, "EXCEPTION_FOR", observed_at=observed_at)

    def to_dict(self) -> dict[str, Any]:
        return {
            "metadata": {
                "name": "MDM Operations Knowledge Graph",
                "node_types": sorted(NODE_TYPES),
                "relationship_types": sorted(RELATIONSHIP_TYPES),
            },
            "nodes": [node.to_dict() for node in self.nodes],
            "relationships": [relationship.to_dict() for relationship in self.relationships],
        }


def build_initial_graph() -> KnowledgeGraph:
    """Build the initial Master Data Management operations knowledge graph."""
    graph = KnowledgeGraph()
    graph.add_node("process:mdm-operations", "MDM Operations", "Process", description="Master Data Management operations process map")

    for system in SYSTEMS:
        graph.add_node(f"system:{_slug(system)}", system, "System")
        graph.add_relationship(f"system:{_slug(system)}", "process:mdm-operations", "BELONGS_TO")

    for obj in OBJECTS:
        graph.add_node(f"object:{_slug(obj)}", obj, "Object", **_tracked_properties())
        graph.add_relationship(f"object:{_slug(obj)}", "process:mdm-operations", "BELONGS_TO")

    for document in DOCUMENTS:
        evidence_id = f"evidence:document:{_slug(document)}"
        graph.add_node(evidence_id, document, "Evidence", evidence_type="Document", source_id=_slug(document), text="", observed_at=DEFAULT_LAST_UPDATED)
        graph.add_relationship(evidence_id, "process:mdm-operations", "BELONGS_TO")

    for screen in SCREENS:
        graph.add_node(f"screen:{_slug(screen)}", screen, "Screen")
        graph.add_relationship(f"screen:{_slug(screen)}", "process:mdm-operations", "BELONGS_TO")

    for script in SQL_SCRIPTS:
        evidence_id = f"evidence:sql-script:{_slug(script)}"
        graph.add_node(evidence_id, script, "Evidence", evidence_type="SQL Script", source_id=_slug(script), text="", observed_at=DEFAULT_LAST_UPDATED)
        graph.add_relationship(evidence_id, "system:sql", "BELONGS_TO")
        graph.add_relationship(evidence_id, "object:exception-queue", "VALIDATES")

    for person in PEOPLE:
        graph.add_node(f"person:{_slug(person)}", person, "Person")
        graph.add_relationship(f"person:{_slug(person)}", "process:mdm-operations", "BELONGS_TO")

    graph.add_node("exception:manual-review", "Manual Review Exception", "Exception", **_tracked_properties())
    graph.add_relationship("exception:manual-review", "process:mdm-operations", "BELONGS_TO")

    graph.ingest_evidence(EvidenceInput("Ticket", "servicenow-request", "ServiceNow Request", relationship="SUPPORTS"))
    graph.ingest_evidence(EvidenceInput("Screenshot", "source-evidence", "Source Evidence Screenshot", relationship="SUPPORTS"))
    graph.ingest_evidence(EvidenceInput("Email", "mdm-inbox", "MDM Shared Inbox Email", relationship="SUPPORTS"))
    graph.ingest_evidence(EvidenceInput("Note", "manual-review", "Manual Review Note", text="manual review exception", relationship="EXCEPTION_FOR"))
    graph.add_relationship("evidence:ticket:servicenow-request", "system:servicenow", "CREATED_FROM")
    graph.add_relationship("evidence:screenshot:source-evidence", "evidence:ticket:servicenow-request", "CREATED_FROM")

    for rule in WORKFLOW_RULES:
        workflow_id = f"workflow:{_slug(rule.node)}"
        rule_id = f"rule:{_slug(rule.node)}"
        graph.add_node(workflow_id, rule.node, "Workflow", keywords=list(rule.keywords), **_tracked_properties())
        graph.add_node(rule_id, f"{rule.node} Classification Rule", "Rule", keywords=list(rule.keywords), **_tracked_properties())
        graph.add_relationship(workflow_id, "process:mdm-operations", "BELONGS_TO")
        graph.add_relationship(rule_id, workflow_id, "VALIDATES")
        graph.add_relationship("evidence:ticket:servicenow-request", workflow_id, "SUPPORTS")
        graph.add_relationship("evidence:screenshot:source-evidence", workflow_id, "EXAMPLE_OF")

        for system in WORKFLOW_SYSTEMS.get(rule.node, ()):
            graph.add_relationship(workflow_id, f"system:{_slug(system)}", "USES")
        for obj in WORKFLOW_OBJECTS.get(rule.node, ()):
            graph.add_relationship(workflow_id, f"object:{_slug(obj)}", "UPDATES")
        if "SQL" in WORKFLOW_SYSTEMS.get(rule.node, ()):  # SQL-centered workflows depend on QC scripts.
            graph.add_relationship(workflow_id, "evidence:sql-script:workday-terp-reconciliation", "DEPENDS_ON")
        if rule.node in {"Documentation", "Exception"}:
            graph.add_relationship(workflow_id, "evidence:document:exception-handling-guide", "DEPENDS_ON")
        else:
            graph.add_relationship(workflow_id, "evidence:document:workflow-runbook", "DEPENDS_ON")

    graph.add_relationship("screen:workday-worker-profile", "system:workday", "SHOWS")
    graph.add_relationship("screen:terp-employee-form", "system:terp", "SHOWS")
    graph.add_relationship("screen:servicenow-ticket", "system:servicenow", "SHOWS")
    graph.add_relationship("screen:mytime-calendar", "system:mytime", "SHOWS")
    graph.add_relationship("screen:webadi-upload", "system:webadi", "SHOWS")
    graph.add_relationship("evidence:screenshot:source-evidence", "screen:servicenow-ticket", "SHOWS")
    graph.add_relationship("exception:manual-review", "workflow:exception", "RELATED_TO")
    graph.add_relationship("evidence:email:mdm-inbox", "workflow:email-processing", "CONFIRMS")
    graph.add_relationship("evidence:document:workflow-runbook", "workflow:documentation", "IMPLEMENTS")
    graph.add_relationship("evidence:note:manual-review", "workflow:exception", "EXCEPTION_FOR")
    graph.add_relationship("evidence:ticket:servicenow-request", "object:employee", "CHANGES")
    graph.add_relationship("evidence:note:manual-review", "workflow:workday-vs-terp-mismatch", "CONTRADICTS")
    _recompute_tracked_metadata(graph)
    return graph


def export_graph_json(graph: KnowledgeGraph, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(graph.to_dict(), indent=2, sort_keys=True) + "\n", encoding="utf-8")


def export_graph_graphml(graph: KnowledgeGraph, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    graphml = ET.Element("graphml", xmlns="http://graphml.graphdrawing.org/xmlns")
    ET.SubElement(graphml, "key", id="label", **{"for": "node", "attr.name": "label", "attr.type": "string"})
    ET.SubElement(graphml, "key", id="type", **{"for": "node", "attr.name": "type", "attr.type": "string"})
    ET.SubElement(graphml, "key", id="relationship", **{"for": "edge", "attr.name": "relationship", "attr.type": "string"})
    graph_element = ET.SubElement(graphml, "graph", edgedefault="directed")

    for node in graph.nodes:
        node_element = ET.SubElement(graph_element, "node", id=node.id)
        ET.SubElement(node_element, "data", key="label").text = node.label
        ET.SubElement(node_element, "data", key="type").text = node.type

    for relationship in graph.relationships:
        edge_element = ET.SubElement(graph_element, "edge", id=relationship.id, source=relationship.source, target=relationship.target)
        ET.SubElement(edge_element, "data", key="relationship").text = relationship.type

    _indent(graphml)
    path.write_text(ET.tostring(graphml, encoding="unicode", xml_declaration=True), encoding="utf-8")


def export_initial_graph(json_path: Path, graphml_path: Path) -> KnowledgeGraph:
    graph = build_initial_graph()
    export_graph_json(graph, json_path)
    export_graph_graphml(graph, graphml_path)
    return graph


def _tracked_properties() -> dict[str, Any]:
    return {
        "confidence": 0.5,
        "evidence_count": 0,
        "last_updated": DEFAULT_LAST_UPDATED,
        "related_evidence": [],
    }


def _refresh_tracked_node(node: GraphNode, evidence_id: str, relationship_type: str, observed_at: str) -> None:
    properties = node.properties
    related_evidence = list(properties.get("related_evidence", []))
    if evidence_id not in related_evidence:
        related_evidence.append(evidence_id)
    properties["related_evidence"] = related_evidence
    properties["evidence_count"] = len(related_evidence)
    properties["last_updated"] = observed_at
    properties["confidence"] = _confidence_for(related_evidence, relationship_type, float(properties.get("confidence", 0.5)))


def _confidence_for(related_evidence: list[str], relationship_type: str, current: float) -> float:
    if relationship_type == "CONTRADICTS":
        return round(max(0.1, current - 0.2), 2)
    if relationship_type == "EXCEPTION_FOR":
        return round(max(0.2, current - 0.1), 2)
    if relationship_type in {"SUPPORTS", "CONFIRMS", "IMPLEMENTS"}:
        return round(min(0.99, 0.5 + (len(related_evidence) * 0.08)), 2)
    if relationship_type == "CHANGES":
        return round(min(0.95, current + 0.03), 2)
    return round(current, 2)


def _detected_relationship(evidence: EvidenceInput) -> str:
    lowered = evidence.text.lower()
    if evidence.relationship == "CONTRADICTS" or any(token in lowered for token in ("contradict", "mismatch", "conflict", "discrepancy")):
        return "CONTRADICTS"
    if evidence.relationship == "EXCEPTION_FOR" or any(token in lowered for token in ("exception", "manual review", "failed", "error")):
        return "EXCEPTION_FOR"
    return evidence.relationship


def _infer_targets(graph: KnowledgeGraph, text: str) -> tuple[str, ...]:
    lowered = text.lower()
    targets: list[str] = []
    for node in graph.nodes:
        if node.type not in TRACKED_NODE_TYPES:
            continue
        label = node.label.lower()
        keywords = [str(keyword).lower() for keyword in node.properties.get("keywords", [])]
        if label in lowered or any(keyword and keyword in lowered for keyword in keywords):
            targets.append(node.id)
    return tuple(targets)


def _recompute_tracked_metadata(graph: KnowledgeGraph) -> None:
    for node in graph.nodes:
        if node.type in TRACKED_NODE_TYPES:
            node.properties.update(_tracked_properties() | {"keywords": node.properties.get("keywords", [])})
    for relationship in graph.relationships:
        source = graph.get_node(relationship.source)
        target = graph.get_node(relationship.target)
        if source is None or source.type != "Evidence" or target is None or target.type not in TRACKED_NODE_TYPES:
            continue
        observed_at = str(relationship.properties.get("observed_at", DEFAULT_LAST_UPDATED))
        _refresh_tracked_node(target, source.id, relationship.type, observed_at)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _slug(value: str) -> str:
    return value.lower().replace(" / ", "-").replace(" ", "-").replace("_", "-")


def _indent(element: ET.Element, level: int = 0) -> None:
    spacer = "\n" + level * "  "
    if len(element):
        if not element.text or not element.text.strip():
            element.text = spacer + "  "
        for child in element:
            _indent(child, level + 1)
        if not child.tail or not child.tail.strip():
            child.tail = spacer
    if level and (not element.tail or not element.tail.strip()):
        element.tail = spacer
