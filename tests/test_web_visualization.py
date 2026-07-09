from __future__ import annotations

from pathlib import Path


def test_web_app_uses_existing_graph_as_source_of_truth() -> None:
    index = Path("web/index.html").read_text(encoding="utf-8")
    app = Path("web/app.js").read_text(encoding="utf-8")

    assert "app.js" in index
    assert "styles.css" in index
    assert "../graph/mdm_operations_graph.json" in app
    assert "fetch(GRAPH_PATH)" in app
    assert "nodes" in app
    assert "relationships" in app


def test_web_app_has_required_tabs_and_controls() -> None:
    index = Path("web/index.html").read_text(encoding="utf-8")
    app = Path("web/app.js").read_text(encoding="utf-8")

    assert 'data-tab="dashboard"' in index
    assert 'data-tab="graph"' in index
    assert 'data-tab="ticket"' in index
    assert 'data-tab="stats"' in index
    assert 'id="graph-search"' in index
    assert 'id="graph-type-filter"' in index
    assert 'id="node-panel"' in index
    assert 'id="ticket-text"' in index
    assert "function renderTicketAnalysis" in app
    assert "function renderStatistics" in app
    assert "function renderNodePanel" in app


def test_web_app_colors_required_node_types() -> None:
    app = Path("web/app.js").read_text(encoding="utf-8")

    for node_type in ["System", "Workflow", "Object", "Rule", "Evidence", "Exception"]:
        assert f"{node_type}:" in app
