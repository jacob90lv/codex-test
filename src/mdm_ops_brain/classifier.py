from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class WorkflowRule:
    node: str
    keywords: tuple[str, ...]


WORKFLOW_RULES: tuple[WorkflowRule, ...] = (
    WorkflowRule("Employee Lifecycle", ("employee lifecycle", "associate lifecycle", "worker lifecycle", "onboarding", "offboarding")),
    WorkflowRule("Hiring", ("hire", "hiring", "new employee", "new hire", "pre-hire", "candidate", "start date")),
    WorkflowRule("Assignment", ("assignment", "assign", "reassignment", "supervisor", "manager", "cost center", "location assignment")),
    WorkflowRule("Company Change", ("company change", "legal employer", "company transfer", "business unit", "organization change")),
    WorkflowRule("Calendar Change", ("calendar change", "work schedule", "schedule change", "calendar", "shift pattern")),
    WorkflowRule("Absence", ("absence", "leave of absence", "loa", "pto", "time off", "mytime")),
    WorkflowRule("Suspension", ("suspension", "suspend", "suspended", "administrative leave")),
    WorkflowRule("Termination", ("termination", "terminate", "terminated", "end employment", "last day worked")),
    WorkflowRule("Access / Responsibilities", ("access", "responsibility", "responsibilities", "role", "provision", "deprovision", "security group", "active directory", "ad")),
    WorkflowRule("DMA", ("dma", "delegated maintenance", "data maintenance", "mass action")),
    WorkflowRule("Buyer", ("buyer", "purchasing", "procurement", "buyer setup", "buyer assignment")),
    WorkflowRule("Position", ("position", "position id", "job code", "job profile", "vacant position")),
    WorkflowRule("WebADI", ("webadi", "web adi", "adi upload", "spreadsheet upload", "oracle upload")),
    WorkflowRule("Workday vs TERP Mismatch", ("workday vs terp", "terp mismatch", "workday mismatch", "data mismatch", "wd mismatch", "compare workday", "compare terp")),
    WorkflowRule("SQL QC", ("sql", "select ", "where ", "join ", "query", "qc", "quality check", "data validation")),
    WorkflowRule("Email Processing", ("email", "inbox", "outlook", "mailbox", "distribution list", "request received")),
    WorkflowRule("Documentation", ("documentation", "sop", "job aid", "knowledge article", "runbook", "procedure")),
    WorkflowRule("Exception", ("exception", "error", "failed", "unable", "manual review", "fallback", "reject")),
)


def classify(text: str) -> tuple[str, float, list[str]]:
    """Classify text into a Master Data Management operations workflow node."""
    lowered = text.lower()
    scores: list[tuple[int, WorkflowRule, list[str]]] = []
    for rule in WORKFLOW_RULES:
        signals = [keyword for keyword in rule.keywords if keyword in lowered]
        scores.append((len(signals), rule, signals))

    best_score, best_rule, signals = max(scores, key=lambda item: item[0])
    if best_score == 0:
        return "Exception", 0.2, []

    confidence = min(0.95, 0.45 + (best_score * 0.15))
    return best_rule.node, round(confidence, 2), signals
