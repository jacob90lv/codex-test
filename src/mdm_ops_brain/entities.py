from __future__ import annotations

import re

SYSTEM_NAMES = ("TERP", "Workday", "MyTime", "ServiceNow", "AD", "Active Directory", "WebADI")

ENTITY_PATTERNS: dict[str, re.Pattern[str]] = {
    "systems": re.compile(r"\b(?:TERP|Workday|MyTime|ServiceNow|Active Directory|WebADI|AD)\b", re.I),
    "tickets": re.compile(r"\b(?:INC|REQ|RITM|TASK|CHG|SCTASK|MDM|SNOW)[- ]?\d{3,}\b", re.I),
    "employee_ids": re.compile(r"\b(?:employee id|emplid|ee id|person number|worker id)[:#\s-]*([A-Z0-9]{4,15})\b", re.I),
    "user_ids": re.compile(r"\b(?:user id|userid|login|network id|samaccountname)[:#\s-]*([A-Z][A-Z0-9._-]{2,30})\b", re.I),
    "emails": re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I),
    "sql_objects": re.compile(r"\b(?:FROM|JOIN|UPDATE|INTO)\s+([A-Z_][A-Z0-9_$.]*)(?=\s|$)", re.I),
    "sql_statements": re.compile(r"\b(?:SELECT|UPDATE|INSERT|DELETE|MERGE)\b", re.I),
    "workflow_relationships": re.compile(
        r"\b(?:manager|supervisor|reports to|approver|buyer|position|responsibility|role|cost center|department|legal employer)\b",
        re.I,
    ),
}


def extract_entities(text: str) -> dict[str, list[str]]:
    """Extract Master Data Management business entities from text."""
    entities: dict[str, list[str]] = {}
    for name, pattern in ENTITY_PATTERNS.items():
        matches = []
        for match in pattern.finditer(text):
            value = match.group(1) if match.lastindex else match.group(0)
            normalized = _normalize(name, value)
            if normalized not in matches:
                matches.append(normalized)
        if matches:
            entities[name] = matches
    return entities


def _normalize(name: str, value: str) -> str:
    cleaned = value.strip().rstrip(".,;:")
    if name == "systems":
        for system in SYSTEM_NAMES:
            if cleaned.lower() == system.lower():
                return system
    if name in {"tickets", "sql_statements"}:
        return cleaned.upper().replace(" ", "-") if name == "tickets" else cleaned.upper()
    return cleaned
