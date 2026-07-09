const GRAPH_PATH = '../graph/mdm_operations_graph.json';
const COLORS = {
  System: '#38bdf8',
  Workflow: '#a78bfa',
  Object: '#34d399',
  Rule: '#f59e0b',
  Evidence: '#f472b6',
  Exception: '#fb7185',
  Screen: '#60a5fa',
  Person: '#2dd4bf',
  Process: '#e879f9',
  Other: '#94a3b8',
};
const TRACKED_METRICS = ['total nodes', 'edges', 'workflows', 'systems', 'rules', 'evidence', 'exceptions'];
const EXCEPTION_TERMS = ['exception', 'manual review', 'contradict', 'conflict', 'mismatch', 'failed', 'error', 'unable'];

const state = {
  graph: null,
  nodes: [],
  relationships: [],
  selectedNodeId: null,
  graphSearch: '',
  graphType: 'all',
};

const byId = (id) => document.getElementById(id);

init().catch((error) => {
  byId('graph-status').textContent = 'Graph failed to load';
  byId('graph-status').classList.add('error');
  document.querySelector('main').insertAdjacentHTML(
    'afterbegin',
    `<section class="card load-error"><h2>Unable to load graph</h2><p>Start a local web server from the repository root and reload this page.</p><pre>${escapeHtml(error.message)}</pre></section>`
  );
});

async function init() {
  const response = await fetch(GRAPH_PATH);
  if (!response.ok) throw new Error(`Unable to fetch ${GRAPH_PATH}: HTTP ${response.status}`);
  state.graph = await response.json();
  state.nodes = state.graph.nodes.map((node) => ({ ...node, color: COLORS[node.type] || COLORS.Other }));
  state.relationships = state.graph.relationships;

  byId('graph-status').textContent = `${state.nodes.length} nodes · ${state.relationships.length} edges`;
  setupTabs();
  setupGraphControls();
  setupTicketAnalysis();
  renderDashboard();
  renderGraphTypeOptions();
  renderGraphLegend();
  renderGraph();
  renderStatistics();
}

function setupTabs() {
  document.querySelectorAll('.tab').forEach((tab) => {
    tab.addEventListener('click', () => {
      document.querySelectorAll('.tab').forEach((candidate) => candidate.classList.remove('active'));
      document.querySelectorAll('.tab-panel').forEach((panel) => panel.classList.remove('active'));
      tab.classList.add('active');
      byId(tab.dataset.tab).classList.add('active');
      if (tab.dataset.tab === 'graph') renderGraph();
    });
  });
}

function setupGraphControls() {
  byId('graph-search').addEventListener('input', (event) => {
    state.graphSearch = event.target.value.trim().toLowerCase();
    renderGraph();
  });
  byId('graph-type-filter').addEventListener('change', (event) => {
    state.graphType = event.target.value;
    renderGraph();
  });
  byId('graph-reset').addEventListener('click', () => {
    state.selectedNodeId = null;
    state.graphSearch = '';
    state.graphType = 'all';
    byId('graph-search').value = '';
    byId('graph-type-filter').value = 'all';
    byId('node-panel').innerHTML = '<p class="empty-state">Click a node to view details, connected nodes, and relationship types.</p>';
    renderGraph();
  });
  window.addEventListener('resize', renderGraph);
}

function setupTicketAnalysis() {
  byId('analyze-ticket').addEventListener('click', () => {
    renderTicketAnalysis(byId('ticket-text').value);
  });
}

function renderDashboard() {
  const metrics = {
    'total nodes': state.nodes.length,
    edges: state.relationships.length,
    workflows: countType('Workflow'),
    systems: countType('System'),
    rules: countType('Rule'),
    evidence: countType('Evidence'),
    exceptions: countType('Exception'),
  };

  byId('dashboard-metrics').innerHTML = TRACKED_METRICS.map(
    (label) => `<article class="metric-card"><span>${label}</span><strong>${metrics[label]}</strong></article>`
  ).join('');

  renderList('latest-items', latestUpdatedNodes().slice(0, 5), itemMarkup);
  renderList('connected-items', topConnectedNodes().slice(0, 5), connectedMarkup);
  renderList('evidence-items', highestEvidenceNodes().slice(0, 5), evidenceMarkup);
}

function renderGraphTypeOptions() {
  const select = byId('graph-type-filter');
  const types = [...new Set(state.nodes.map((node) => node.type))].sort();
  for (const type of types) {
    const option = document.createElement('option');
    option.value = type;
    option.textContent = type;
    select.append(option);
  }
}

function renderGraphLegend() {
  byId('graph-legend').innerHTML = Object.entries(COLORS)
    .filter(([type]) => type !== 'Other' && state.nodes.some((node) => node.type === type))
    .map(([type, color]) => `<span class="legend-item"><span class="swatch" style="background:${color}"></span>${type}</span>`)
    .join('');
}

function renderGraph() {
  const svg = byId('graph-svg');
  if (!svg || !state.nodes.length) return;
  const width = svg.clientWidth || 1100;
  const height = svg.clientHeight || 720;
  const visibleNodes = filteredGraphNodes();
  const visibleIds = new Set(visibleNodes.map((node) => node.id));
  const visibleRelationships = state.relationships.filter((edge) => visibleIds.has(edge.source) && visibleIds.has(edge.target));
  const positions = layoutNodes(visibleNodes, width, height);
  const connectedIds = state.selectedNodeId ? connectedNodeIds(state.selectedNodeId) : null;

  svg.replaceChildren();
  const edgeLayer = svgEl('g');
  const nodeLayer = svgEl('g');
  const labelLayer = svgEl('g');
  svg.append(edgeLayer, nodeLayer, labelLayer);

  for (const edge of visibleRelationships) {
    const source = positions.get(edge.source);
    const target = positions.get(edge.target);
    if (!source || !target) continue;
    edgeLayer.append(
      svgEl('line', {
        x1: source.x,
        y1: source.y,
        x2: target.x,
        y2: target.y,
        class: classNames('edge', isSelectedEdge(edge) && 'active', shouldDimEdge(edge, connectedIds) && 'dimmed'),
      })
    );
  }

  for (const node of visibleNodes) {
    const point = positions.get(node.id);
    const circle = svgEl('circle', {
      cx: point.x,
      cy: point.y,
      r: radiusFor(node),
      fill: node.color,
      class: classNames('node', state.selectedNodeId === node.id && 'selected', shouldDimNode(node, connectedIds) && 'dimmed'),
      tabindex: 0,
    });
    circle.addEventListener('click', () => selectNode(node.id));
    circle.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' || event.key === ' ') selectNode(node.id);
    });
    nodeLayer.append(circle);

    const label = svgEl('text', {
      x: point.x + radiusFor(node) + 5,
      y: point.y + 4,
      class: classNames('node-label', shouldDimNode(node, connectedIds) && 'dimmed'),
    });
    label.textContent = truncate(node.label, 30);
    labelLayer.append(label);
  }
}

function filteredGraphNodes() {
  return state.nodes.filter((node) => {
    const matchesType = state.graphType === 'all' || node.type === state.graphType;
    const label = node.label.toLowerCase();
    const matchesSearch = !state.graphSearch || label.includes(state.graphSearch);
    return matchesType && matchesSearch;
  });
}

function layoutNodes(nodes, width, height) {
  const positions = new Map();
  const groups = [...new Set(nodes.map((node) => node.type))];
  const centerX = width / 2;
  const centerY = height / 2;
  const ringRadius = Math.max(140, Math.min(width, height) * 0.32);

  groups.forEach((type, groupIndex) => {
    const groupNodes = nodes.filter((node) => node.type === type);
    const groupAngle = (2 * Math.PI * groupIndex) / Math.max(groups.length, 1) - Math.PI / 2;
    const groupX = centerX + Math.cos(groupAngle) * ringRadius;
    const groupY = centerY + Math.sin(groupAngle) * ringRadius;
    const localRadius = Math.max(34, Math.min(130, groupNodes.length * 2.4 + 20));
    groupNodes.forEach((node, nodeIndex) => {
      const nodeAngle = (2 * Math.PI * nodeIndex) / Math.max(groupNodes.length, 1);
      positions.set(node.id, {
        x: clamp(groupX + Math.cos(nodeAngle) * localRadius, 32, width - 180),
        y: clamp(groupY + Math.sin(nodeAngle) * localRadius, 34, height - 34),
      });
    });
  });
  return positions;
}

function selectNode(nodeId) {
  state.selectedNodeId = nodeId;
  renderNodePanel(nodeId);
  renderGraph();
}

function renderNodePanel(nodeId) {
  const node = nodeById(nodeId);
  const connections = connectionsFor(nodeId);
  const properties = Object.entries(node.properties || {})
    .map(([key, value]) => `<dt>${escapeHtml(key)}</dt><dd>${escapeHtml(formatValue(value))}</dd>`)
    .join('');

  byId('node-panel').innerHTML = `
    <h2>${escapeHtml(node.label)}</h2>
    <p class="node-type-pill" style="--pill:${node.color}">${escapeHtml(node.type)}</p>
    <dl><dt>ID</dt><dd>${escapeHtml(node.id)}</dd>${properties}</dl>
    <h3>Connected nodes (${connections.length})</h3>
    <div class="connection-list">
      ${connections.map(connectionMarkup).join('') || '<p class="empty-state">No connected nodes.</p>'}
    </div>`;
}

function renderTicketAnalysis(text) {
  const normalized = text.trim().toLowerCase();
  const results = byId('ticket-results');
  if (!normalized) {
    results.innerHTML = '<p class="empty-state">Paste ticket text before analyzing.</p>';
    return;
  }

  const workflows = scoreNodes(normalized, 'Workflow').slice(0, 5);
  const systems = scoreNodes(normalized, 'System').slice(0, 5);
  const rules = scoreNodes(normalized, 'Rule').slice(0, 5);
  const exceptions = scoreNodes(normalized, 'Exception').slice(0, 5);
  const exceptionSignals = EXCEPTION_TERMS.filter((term) => normalized.includes(term));

  results.innerHTML = `
    <div class="analysis-summary">
      <strong>Likely workflow</strong>
      ${workflows[0] ? analysisRow(workflows[0]) : '<p class="empty-state">No workflow match found.</p>'}
    </div>
    ${analysisSection('Matched systems', systems)}
    ${analysisSection('Matched rules', rules)}
    ${analysisSection('Possible exceptions', exceptions)}
    <div class="analysis-summary">
      <strong>Exception signals</strong>
      <p>${exceptionSignals.length ? exceptionSignals.map(escapeHtml).join(', ') : 'None detected'}</p>
    </div>`;
}

function scoreNodes(text, type) {
  return state.nodes
    .filter((node) => node.type === type)
    .map((node) => {
      const terms = nodeTerms(node);
      const matches = terms.filter((term) => term && text.includes(term));
      const confidence = Math.min(0.98, matches.length ? 0.35 + matches.length * 0.18 : 0);
      return { node, matches, confidence };
    })
    .filter((result) => result.confidence > 0)
    .sort((a, b) => b.confidence - a.confidence || b.matches.length - a.matches.length);
}

function nodeTerms(node) {
  const terms = [node.label.toLowerCase()];
  if (node.properties?.keywords) terms.push(...node.properties.keywords.map((keyword) => String(keyword).toLowerCase()));
  if (node.properties?.evidence_type) terms.push(String(node.properties.evidence_type).toLowerCase());
  return [...new Set(terms)].filter((term) => term.length > 1);
}

function renderStatistics() {
  renderBars('type-counts', countBy(state.nodes, (node) => node.type));
  renderList('top-connected', topConnectedNodes().slice(0, 10), connectedMarkup);
  renderList('low-evidence', lowEvidenceAreas().slice(0, 10), lowEvidenceMarkup);
  renderBars('relationship-counts', countBy(state.relationships, (edge) => edge.type));
}

function renderBars(targetId, counts) {
  const entries = Object.entries(counts).sort((a, b) => b[1] - a[1]);
  const max = Math.max(...entries.map(([, count]) => count), 1);
  byId(targetId).innerHTML = entries
    .map(
      ([label, count]) => `<div class="bar-row"><span>${escapeHtml(label)}</span><div class="bar"><i style="width:${(count / max) * 100}%"></i></div><strong>${count}</strong></div>`
    )
    .join('');
}

function latestUpdatedNodes() {
  return state.nodes
    .filter((node) => node.properties?.last_updated)
    .sort((a, b) => String(b.properties.last_updated).localeCompare(String(a.properties.last_updated)));
}

function topConnectedNodes() {
  const counts = new Map();
  for (const edge of state.relationships) {
    counts.set(edge.source, (counts.get(edge.source) || 0) + 1);
    counts.set(edge.target, (counts.get(edge.target) || 0) + 1);
  }
  return state.nodes
    .map((node) => ({ node, count: counts.get(node.id) || 0 }))
    .sort((a, b) => b.count - a.count || a.node.label.localeCompare(b.node.label));
}

function highestEvidenceNodes() {
  return state.nodes
    .filter((node) => Number(node.properties?.evidence_count || 0) > 0)
    .sort((a, b) => Number(b.properties.evidence_count) - Number(a.properties.evidence_count));
}

function lowEvidenceAreas() {
  return state.nodes
    .filter((node) => ['Workflow', 'Rule', 'Object'].includes(node.type))
    .filter((node) => Number(node.properties?.evidence_count || 0) <= 1 || Number(node.properties?.confidence || 0) < 0.55)
    .sort((a, b) => Number(a.properties?.evidence_count || 0) - Number(b.properties?.evidence_count || 0));
}

function connectionsFor(nodeId) {
  return state.relationships
    .flatMap((edge) => {
      if (edge.source === nodeId) return [{ direction: 'OUT', edge, node: nodeById(edge.target) }];
      if (edge.target === nodeId) return [{ direction: 'IN', edge, node: nodeById(edge.source) }];
      return [];
    })
    .filter((connection) => connection.node)
    .sort((a, b) => a.edge.type.localeCompare(b.edge.type) || a.node.label.localeCompare(b.node.label));
}

function connectedNodeIds(nodeId) {
  const ids = new Set([nodeId]);
  connectionsFor(nodeId).forEach((connection) => ids.add(connection.node.id));
  return ids;
}

function isSelectedEdge(edge) {
  return state.selectedNodeId && (edge.source === state.selectedNodeId || edge.target === state.selectedNodeId);
}

function shouldDimEdge(edge, connectedIds) {
  return connectedIds && (!connectedIds.has(edge.source) || !connectedIds.has(edge.target));
}

function shouldDimNode(node, connectedIds) {
  return connectedIds && !connectedIds.has(node.id);
}

function nodeById(nodeId) {
  return state.nodes.find((node) => node.id === nodeId);
}

function countType(type) {
  return state.nodes.filter((node) => node.type === type).length;
}

function countBy(items, getKey) {
  return items.reduce((accumulator, item) => {
    const key = getKey(item);
    accumulator[key] = (accumulator[key] || 0) + 1;
    return accumulator;
  }, {});
}

function renderList(targetId, items, renderItem) {
  byId(targetId).innerHTML = items.length ? items.map(renderItem).join('') : '<p class="empty-state">No items found.</p>';
}

function itemMarkup(node) {
  return `<div class="list-item"><strong>${escapeHtml(node.label)}</strong><span>${escapeHtml(node.type)} · ${escapeHtml(node.properties?.last_updated || 'No update date')}</span></div>`;
}

function connectedMarkup(item) {
  return `<div class="list-item"><strong>${escapeHtml(item.node.label)}</strong><span>${escapeHtml(item.node.type)} · ${item.count} connections</span></div>`;
}

function evidenceMarkup(node) {
  return `<div class="list-item"><strong>${escapeHtml(node.label)}</strong><span>${escapeHtml(node.type)} · ${node.properties.evidence_count} evidence links · confidence ${node.properties.confidence}</span></div>`;
}

function lowEvidenceMarkup(node) {
  return `<div class="list-item warning"><strong>${escapeHtml(node.label)}</strong><span>${escapeHtml(node.type)} · evidence ${node.properties?.evidence_count || 0} · confidence ${node.properties?.confidence || 'n/a'}</span></div>`;
}

function connectionMarkup(connection) {
  return `<div class="connection-card"><span>${escapeHtml(connection.direction)} · ${escapeHtml(connection.edge.type)}</span><strong>${escapeHtml(connection.node.label)}</strong><small>${escapeHtml(connection.node.type)} · ${escapeHtml(connection.node.id)}</small></div>`;
}

function analysisSection(title, results) {
  return `<div class="analysis-summary"><strong>${escapeHtml(title)}</strong>${results.length ? results.map(analysisRow).join('') : '<p class="empty-state">No matches.</p>'}</div>`;
}

function analysisRow(result) {
  return `<div class="analysis-row"><span>${escapeHtml(result.node.label)}</span><strong>${Math.round(result.confidence * 100)}%</strong><small>${escapeHtml(result.matches.slice(0, 4).join(', '))}</small></div>`;
}

function svgEl(name, attributes = {}) {
  const element = document.createElementNS('http://www.w3.org/2000/svg', name);
  for (const [key, value] of Object.entries(attributes)) {
    if (value !== false && value !== null && value !== undefined) element.setAttribute(key, value);
  }
  return element;
}

function radiusFor(node) {
  if (node.type === 'Workflow') return 9;
  if (node.type === 'System') return 8;
  if (node.type === 'Evidence') return 6;
  return 7;
}

function classNames(...names) {
  return names.filter(Boolean).join(' ');
}

function truncate(value, maxLength) {
  return value.length > maxLength ? `${value.slice(0, maxLength - 1)}…` : value;
}

function clamp(value, min, max) {
  return Math.max(min, Math.min(max, value));
}

function formatValue(value) {
  return Array.isArray(value) ? value.join(', ') : String(value);
}

function escapeHtml(value) {
  return String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#039;');
}
