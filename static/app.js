'use strict';

(async () => {
  const {setupCollections, renderCollection} = await import('./collection-ui.js');
  const {downloadBrief} = await import('./brief.js');
  const {graphView} = await import('./graph-view.js');
  const {evidenceContent} = await import('./evidence.js');
  const {placeGraphLabels} = await import('./graph-labels.js');
  const $ = (id) => document.getElementById(id);
  const svgNS = 'http://www.w3.org/2000/svg';
  const state = {
    records: new Map(), selected: null, relatedIds: new Set(), searchSequence: 0,
    graphSequence: 0, selectionSequence: 0, sourceSequence: 0, graph: null, graphScope: 'case',
    focusedNode: null, view: { x: 0, y: 0, scale: 1 }, nodeElements: new Map(),
    edgeElements: [], searchController: null, graphController: null, sourceController: null,
    collectionEpoch: 0, changing: false, health: null,
    recordContexts: new WeakMap(), layout: null,
  };

  // Move the existing section so reading order and keyboard order agree at
  // every breakpoint. Its content, handlers and disclosure remain the same.
  const mobileWorkspace = window.matchMedia('(max-width: 760px)');
  function placeRelatedCases() {
    const related = $('related-section'), active = document.activeElement;
    const restoreFocus = related.contains(active);
    if (mobileWorkspace.matches) $('workspace').insertBefore(related, document.querySelector('.graph-pane'));
    else document.querySelector('.results-pane').append(related);
    if (restoreFocus) active.focus({preventScroll:true});
  }
  mobileWorkspace.addEventListener('change', placeRelatedCases);
  placeRelatedCases();

  function element(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }
  function svgElement(tag, attributes = {}) {
    const node = document.createElementNS(svgNS, tag);
    for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, String(value));
    return node;
  }
  function icon(path) {
    const node = svgElement('svg', { viewBox: '0 0 24 24', 'aria-hidden': 'true' });
    node.append(svgElement('path', { d: path }));
    return node;
  }
  function button(label, className, action) {
    const node = element('button', className, label);
    node.type = 'button';
    node.addEventListener('click', action);
    return node;
  }
  function errorMessage(error) {
    if (error.name === 'AbortError') return 'The local engine took too long to respond.';
    return error.message || 'The local engine could not be reached.';
  }
  async function api(path, signal, payload, fingerprint = state.health?.collection.fingerprint) {
    if (!payload && fingerprint && path.split('?')[0] !== '/api/health') {
      path += `${path.includes('?') ? '&' : '?'}_collection=${encodeURIComponent(fingerprint)}`;
    }
    if (window.ManualGraphBrowser) return window.ManualGraphBrowser.request(path, { signal, payload });
    const timeout = new AbortController();
    const abort = () => timeout.abort();
    if (signal) {
      if (signal.aborted) timeout.abort();
      else signal.addEventListener('abort', abort, { once: true });
    }
    const timer = setTimeout(abort, 15000);
    try {
      const response = await fetch(path, { signal: timeout.signal, headers: { Accept: 'application/json', ...(payload ? {'Content-Type':'application/json'} : {}) },
        method:payload ? 'POST' : 'GET', body:payload ? JSON.stringify(payload) : undefined, cache: 'no-store' });
      let data;
      try { data = await response.json(); }
      catch { throw new Error('The local engine returned an unreadable response.'); }
      if (!response.ok) throw Object.assign(new Error(data.error || `Request failed (${response.status}).`), {status:response.status});
      return data;
    } catch (error) {
      if (error instanceof TypeError) throw new Error('Cannot reach the local engine. Check that ManualGraph is running.');
      throw error;
    } finally {
      clearTimeout(timer);
      if (signal) signal.removeEventListener('abort', abort);
    }
  }

  function displayHealth(health) {
    state.health = health;
    $('engine-status').className = 'engine-status';
    $('engine-label').textContent = `${health.engine} ${health.version} · live`;
    $('engine-status').title = `Health confirmed ${new Date().toLocaleTimeString()}`;
    renderCollection(health);
    $('dataset-summary').textContent = `${health.equipment_count} equipment / scopes · ${health.case_count} cases · ${health.node_count} nodes`;
    $('health-retry').hidden = true;
    $('health-retry').disabled = false;
  }

  async function loadHealth() {
    if (state.changing) return;
    const epoch = state.collectionEpoch;
    $('health-retry').disabled = true;
    try {
      const health = await api('/api/health');
      if (epoch !== state.collectionEpoch) return;
      if (!['ok', 'ready', 'healthy'].includes(String(health.status).toLowerCase())) throw new Error('The engine is not ready.');
      if (state.health && state.health.collection.fingerprint !== health.collection.fingerprint) {
        beforeCollectionChange();
        await activateCollection(health);
      } else displayHealth(health);
      return health;
    } catch (error) {
      if (epoch !== state.collectionEpoch) return;
      $('engine-status').className = 'engine-status is-error';
      $('engine-label').textContent = 'Engine unavailable';
      $('engine-status').title = errorMessage(error);
      $('dataset-summary').textContent = 'Local collection unavailable';
      $('health-retry').hidden = false;
    } finally { if (epoch === state.collectionEpoch) $('health-retry').disabled = false; }
  }

  async function loadEquipment() {
    const epoch = state.collectionEpoch;
    const select = $('equipment-filter');
    try {
      const data = await api('/api/equipment');
      if (epoch !== state.collectionEpoch) return;
      select.replaceChildren(element('option', '', 'All equipment'));
      select.firstChild.value = '';
      for (const equipment of data.equipment) {
        const option = element('option', '', equipment.name);
        option.value = equipment.id;
        select.append(option);
      }
      select.disabled = false;
      $('equipment-error').hidden = true;
    } catch (error) {
      if (epoch !== state.collectionEpoch) return;
      if (error.status === 409) { await loadHealth(); return; }
      $('equipment-error').hidden = false;
      $('equipment-error').replaceChildren(document.createTextNode('Equipment filter unavailable. '), button('Retry', 'text-button', loadEquipment));
      select.disabled = true;
    }
  }

  function skeletons() {
    const fragment = document.createDocumentFragment();
    for (let index = 0; index < 3; index += 1) {
      const item = element('div', 'result-skeleton');
      item.setAttribute('aria-hidden', 'true');
      item.append(element('span', 'placeholder-line short'), element('span', 'placeholder-line'));
      fragment.append(item);
    }
    return fragment;
  }
  function emptyState(title, message, retry) {
    const node = element('div', retry ? 'empty-state error-state' : 'empty-state');
    node.append(element('h3', '', title), element('p', '', message));
    if (retry) node.append(button('Try again', 'text-button', retry));
    return node;
  }
  function renderResult(record, related = false) {
    const node = button('', 'result-button', () => selectCase(record, related, true));
    node.dataset.caseId = record.id;
    node.setAttribute('aria-pressed', String(state.selected?.id === record.id));
    node.setAttribute('aria-label', `${record.symptom}, ${record.equipment}, case ${record.id}${related ? ', connected case' : ''}`);
    const equipment = element('span', 'result-equipment');
    equipment.append(element('span', 'result-id', record.id), document.createTextNode(record.equipment));
    node.append(equipment, element('span', 'result-symptom', record.symptom), element('span', 'result-component', record.component));
    if (related && record.related_via?.length) node.append(element('span', 'related-via', `Shared: ${record.related_via.join(' · ')}`));
    return node;
  }

  async function search() {
    if (state.changing) return;
    const query = $('search-input').value.trim();
    if (!query) {
      $('search-input').focus();
      return;
    }
    const sequence = ++state.searchSequence;
    state.searchController?.abort();
    state.searchController = new AbortController();
    $('search-button').setAttribute('aria-busy', 'true');
    $('search-button').firstChild.textContent = 'Searching';
    $('results').setAttribute('aria-busy', 'true');
    $('results').replaceChildren(skeletons());
    $('related-section').hidden = true;
    $('search-summary').textContent = `Searching for “${query}”…`;
    $('result-count').textContent = '';
    $('search-time').textContent = '';
    document.querySelector('.detail-pane').classList.add('is-loading');
    const parameters = new URLSearchParams({ q: query });
    if ($('equipment-filter').value) parameters.set('equipment', $('equipment-filter').value);
    try {
      const data = await api(`/api/search?${parameters}`, state.searchController.signal);
      if (sequence !== state.searchSequence) return;
      const results = Array.isArray(data.results) ? data.results : [];
      const related = Array.isArray(data.related) ? data.related : [];
      // Provenance belongs to this search response, independently of later
      // health polling or a collection switch in another native browser tab.
      const context = structuredClone({collection:data.collection, engine:data.engine, version:data.version});
      for (const record of [...results, ...related]) state.recordContexts.set(record, context);
      state.records = new Map([...results, ...related].map((record) => [record.id, record]));
      state.relatedIds = new Set(related.map((record) => record.id));
      $('result-count').textContent = results.length;
      const time = Number(data.elapsed_ms);
      $('search-time').textContent = Number.isFinite(time) ? `${time < 10 ? time.toFixed(1) : Math.round(time)} ms` : '';
      $('search-summary').textContent = `${results.length} ${results.length === 1 ? 'case' : 'cases'} for “${data.query ?? query}”`;
      $('results').replaceChildren(...results.map((record) => renderResult(record)));
      $('related-results').replaceChildren(...related.map((record) => renderResult(record, true)));
      $('related-section').hidden = related.length === 0;
      if (results.length) selectCase(results[0], false);
      else {
        clearSelection();
        const empty = emptyState('No matching cases', 'Try a simpler symptom or broaden the equipment filter.');
        if ($('equipment-filter').value) empty.append(button('Search all equipment', 'text-button', () => { $('equipment-filter').value = ''; search(); }));
        $('results').append(empty);
        $('case-detail').replaceChildren(emptyState('Start with a symptom', 'Search a symptom such as weak airflow, then select a case to read its own cause, check and source.'));
        loadGraph(null);
      }
    } catch (error) {
      if (sequence !== state.searchSequence) return;
      if (error.status === 409) { await loadHealth(); return; }
      $('search-summary').textContent = 'Search could not finish.';
      $('results').replaceChildren(emptyState('Search unavailable', errorMessage(error), search));
      clearSelection();
      $('case-detail').replaceChildren(emptyState('Waiting for a search', 'Retry the search when the local engine is available.'));
      clearGraph('Connections will appear after a successful search.');
      loadHealth();
    } finally {
      if (sequence === state.searchSequence) {
        $('search-button').setAttribute('aria-busy', 'false');
        $('search-button').firstChild.textContent = 'Search';
        $('results').setAttribute('aria-busy', 'false');
        document.querySelector('.detail-pane').classList.remove('is-loading');
      }
    }
  }

  function clearSelection() {
    state.selected = null;
    state.selectionSequence += 1;
    state.sourceController?.abort();
    $('selected-case-id').textContent = '';
    $('graph-scope').disabled = true;
  }
  function selectCase(record, related = false, reveal = false) {
    if (state.changing) return;
    const context = state.recordContexts.get(record);
    if (!context) return;
    state.selected = record;
    state.selectionSequence += 1;
    state.sourceController?.abort();
    state.graphScope = 'case';
    $('selected-case-id').textContent = record.id;
    for (const item of document.querySelectorAll('.result-button')) item.setAttribute('aria-pressed', String(item.dataset.caseId === record.id));
    const fragment = document.createDocumentFragment();
    fragment.append(element('h3', 'case-title', record.symptom));
    const equipment = element('p', 'case-equipment', record.equipment);
    equipment.append(element('span', '', record.component));
    fragment.append(equipment);
    if (related) fragment.append(element('p', 'case-context', 'Connected case: its cause and check apply only to the equipment shown here.'));
    if (record.scope_note) fragment.append(element('p', 'case-context', record.scope_note));
    const facts = element('dl', 'case-facts');
    const cause = element('div');
    cause.append(element('dt', '', 'Possible cause in this manual'), element('dd', '', record.cause));
    const check = element('div');
    const checkHeading = element('dt', 'check-heading');
    checkHeading.append(icon('m5 12 4 4L19 6'), document.createTextNode('Manual-backed check'));
    check.append(checkHeading, element('dd', '', record.check));
    facts.append(cause, check);
    if (record.concepts?.length) {
      const conceptRow = element('div');
      conceptRow.append(element('dt', '', 'Connected concepts'));
      const concepts = element('dd', 'concepts');
      for (const concept of record.concepts) concepts.append(element('span', 'concept-tag', concept.name));
      conceptRow.append(concepts);
      facts.append(conceptRow);
    }
    fragment.append(facts);
    const evidence = element('section', 'evidence-block');
    evidence.setAttribute('aria-label', 'Source evidence');
    const evidenceHeader = element('div', 'evidence-header');
    evidenceHeader.append(element('h3', '', 'Source evidence'), element('span', '', context.collection.synthetic ? 'SYNTHETIC MANUAL' : 'DOCUMENTATION EXCERPT'));
    const excerpt = element('blockquote', 'evidence-excerpt');
    excerpt.append(evidenceContent(record.evidence));
    evidence.append(evidenceHeader, excerpt);
    if (record.source_url) {
      const provenance = element('div', 'source-provenance');
      provenance.append(element('p', '', [record.source_license,record.source_author].filter(Boolean).join(' · ')));
      if (record.source_revision) provenance.append(element('p', '', `Revision: ${record.source_revision}`));
      const link = element('a', 'text-button', 'Open original source');
      link.id = 'original-source'; link.href = record.source_url; link.target = '_blank'; link.rel = 'noopener noreferrer';
      provenance.append(link);
      evidence.append(provenance);
    }
    const source = button('', 'source-button', () => revealSection(record, source, content));
    source.id = 'source-button';
    source.setAttribute('aria-expanded', 'false');
    source.setAttribute('aria-controls', 'source-content');
    source.append(icon('M14 3H6a1 1 0 0 0-1 1v16a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1V8zM14 3v5h5M8 13h8M8 17h6'));
    const sourceLabel = element('span');
    sourceLabel.append(element('span', 'source-link', 'Read source section'), element('span', 'source-meta', `${record.manual} · ${record.section_title}`));
    source.append(sourceLabel);
    const content = element('div', 'source-content');
    content.id = 'source-content';
    content.hidden = true;
    evidence.append(source, content);
    const download = button('Download brief', 'secondary-button', () => {
      if (state.changing || state.selected !== record) return;
      downloadBrief(structuredClone(record), structuredClone(context.collection), structuredClone(context), related);
    });
    download.id = 'download-brief';
    evidence.append(download);
    fragment.append(evidence);
    $('case-detail').replaceChildren(fragment);
    $('graph-scope').disabled = false;
    $('graph-scope').textContent = 'View collection graph';
    loadGraph(record.id);
    if (reveal && window.matchMedia('(max-width: 760px)').matches) {
      const heading = $('case-detail').querySelector('.case-title');
      heading.tabIndex = -1;
      heading.focus({ preventScroll: true });
      document.querySelector('.detail-pane').scrollIntoView({ block: 'start', behavior: 'instant' });
    }
  }

  async function revealSection(record, source, content) {
    if (state.changing) return;
    if (source.getAttribute('aria-expanded') === 'true') {
      state.sourceSequence += 1;
      state.sourceController?.abort();
      content.hidden = true;
      content.setAttribute('aria-busy', 'false');
      source.setAttribute('aria-expanded', 'false');
      source.querySelector('.source-link').textContent = 'Read source section';
      return;
    }
    content.hidden = false;
    source.setAttribute('aria-expanded', 'true');
    source.querySelector('.source-link').textContent = 'Hide source section';
    if (content.dataset.loaded === 'true') return;
    const sequence = state.selectionSequence;
    const sourceSequence = ++state.sourceSequence;
    const isLatestRequest = () => sequence === state.selectionSequence && sourceSequence === state.sourceSequence;
    content.setAttribute('aria-busy', 'true');
    content.replaceChildren(element('p', '', 'Loading the exact source text…'));
    state.sourceController?.abort();
    state.sourceController = new AbortController();
    try {
      const section = await api(`/api/section?${new URLSearchParams({ id: record.section_id })}`, state.sourceController.signal,
        undefined, state.recordContexts.get(record)?.collection.fingerprint);
      if (!isLatestRequest()) return;
      content.replaceChildren(element('h4', '', section.title), element('p', 'source-disclosure', `${section.manual} · ${section.synthetic ? 'Synthetic demonstration source' : 'Source section'}`), element('p', 'source-text', section.text));
      content.dataset.loaded = 'true';
    } catch (error) {
      if (!isLatestRequest()) return;
      if (error.status === 409) { await loadHealth(); return; }
      content.replaceChildren(element('p', 'inline-error', errorMessage(error)), button('Retry source', 'text-button', () => {
        source.setAttribute('aria-expanded', 'false');
        revealSection(record, source, content);
      }));
    } finally { if (isLatestRequest()) content.setAttribute('aria-busy', 'false'); }
  }

  function clearGraph(message) {
    state.graphSequence += 1;
    state.graphController?.abort();
    state.graph = null;
    state.layout = null;
    state.focusedNode = null;
    state.nodeElements = new Map();
    state.edgeElements = [];
    $('graph-nodes').replaceChildren();
    $('graph-edges').replaceChildren();
    $('knowledge-graph').setAttribute('aria-busy', 'false');
    $('graph-state').hidden = false;
    $('graph-state').textContent = message;
    $('node-inspector').replaceChildren(element('p', '', 'Select a node to inspect its connections.'));
  }
  async function loadGraph(caseId) {
    if (state.changing) return;
    const sequence = ++state.graphSequence;
    state.graphController?.abort();
    state.graphController = new AbortController();
    state.graph = null;
    state.layout = null;
    state.focusedNode = null;
    state.nodeElements = new Map();
    state.edgeElements = [];
    if (document.activeElement?.closest('.graph-node')) $('knowledge-graph').focus({ preventScroll: true });
    $('graph-nodes').replaceChildren();
    $('graph-edges').replaceChildren();
    state.graphScope = caseId ? 'case' : 'all';
    $('graph-scope').textContent = caseId ? 'View collection graph' : state.selected ? 'Back to selected case' : 'Collection graph';
    $('graph-state').hidden = false;
    $('graph-state').textContent = 'Loading connections…';
    $('node-inspector').replaceChildren(element('p', '', 'Select a node to inspect its connections.'));
    $('knowledge-graph').setAttribute('aria-busy', 'true');
    try {
      const graph = await api(caseId ? `/api/graph?${new URLSearchParams({ case: caseId })}` : '/api/graph', state.graphController.signal,
        undefined, state.recordContexts.get(state.selected)?.collection.fingerprint || state.health?.collection.fingerprint);
      if (sequence !== state.graphSequence) return;
      if (!Array.isArray(graph.nodes) || !Array.isArray(graph.edges)) throw new Error('The engine returned an incomplete graph.');
      const view = graphView(graph, state.selected?.id);
      state.graph = view;
      const scope = caseId ? `Case ${caseId} and connected cases` : 'Collection graph';
      $('graph-description').textContent = view.limited
        ? `${scope} · showing ${view.nodes.length} of ${view.total_nodes} nodes · ${view.edges.length} of ${view.total_edges} connections. Display limited to keep controls responsive; select a search result to inspect its case.`
        : `${scope} · ${graph.nodes.length} nodes · ${graph.edges.length} connections`;
      renderGraph(view);
      $('graph-state').hidden = graph.nodes.length > 0;
      if (!graph.nodes.length) $('graph-state').textContent = 'No connections are available for this case.';
    } catch (error) {
      if (sequence !== state.graphSequence) return;
      if (error.status === 409) { await loadHealth(); return; }
      state.graph = null;
      $('graph-state').replaceChildren(element('p', '', errorMessage(error)), button('Retry graph', 'text-button', () => loadGraph(caseId)));
      $('graph-state').hidden = false;
    } finally { if (sequence === state.graphSequence) $('knowledge-graph').setAttribute('aria-busy', 'false'); }
  }

  function hash(text) {
    let value = 0;
    for (const letter of String(text)) value = ((value << 5) - value + letter.charCodeAt(0)) | 0;
    return Math.abs(value);
  }
  function layoutGraph(graph) {
    const nodes = graph.nodes.map((node, index) => {
      const angle = (index / Math.max(graph.nodes.length, 1)) * Math.PI * 2;
      const distance = 155 + hash(node.id) % 55;
      return { ...node, x: 340 + Math.cos(angle) * distance, y: 265 + Math.sin(angle) * distance * .88, vx: 0, vy: 0 };
    });
    const map = new Map(nodes.map((node) => [node.id, node]));
    const edges = graph.edges.filter((edge) => map.has(edge.source) && map.has(edge.target));
    const activeId = graph.selected_case ? `case:${String(graph.selected_case).replace(/^case:/, '')}` : null;
    const active = map.get(activeId);
    if (active) { active.x = 340; active.y = 265; }
    const count = Math.max(nodes.length, 1);
    const ideal = Math.max(40, Math.min(90, 460 / Math.sqrt(count)));
    for (let iteration = 0; iteration < 230; iteration += 1) {
      const cooling = 1 - iteration / 270;
      for (let first = 0; first < nodes.length; first += 1) {
        const a = nodes[first];
        for (let second = first + 1; second < nodes.length; second += 1) {
          const b = nodes[second];
          let dx = a.x - b.x;
          let dy = a.y - b.y;
          if (Math.abs(dx) + Math.abs(dy) < .1) { dx = .5; dy = .5; }
          const distance = Math.max(12, Math.hypot(dx, dy));
          const force = Math.min(11, 1800 / (distance * distance));
          a.vx += dx / distance * force;
          a.vy += dy / distance * force;
          b.vx -= dx / distance * force;
          b.vy -= dy / distance * force;
        }
      }
      for (const edge of edges) {
        const a = map.get(edge.source), b = map.get(edge.target);
        const dx = b.x - a.x, dy = b.y - a.y;
        const distance = Math.max(1, Math.hypot(dx, dy));
        const force = (distance - ideal) * .013;
        a.vx += dx / distance * force; a.vy += dy / distance * force;
        b.vx -= dx / distance * force; b.vy -= dy / distance * force;
      }
      for (const node of nodes) {
        node.vx = (node.vx + (340 - node.x) * .0015) * .62;
        node.vy = (node.vy + (265 - node.y) * .002) * .62;
        node.x = Math.max(65, Math.min(615, node.x + node.vx * cooling));
        node.y = Math.max(45, Math.min(480, node.y + node.vy * cooling));
      }
    }
    return { nodes, map, edges, activeId };
  }
  function renderGraph(graph) {
    const layout = layoutGraph(graph);
    state.layout = layout;
    $('knowledge-graph').classList.toggle('is-overview', !graph.selected_case);
    state.nodeElements = new Map();
    state.edgeElements = [];
    state.focusedNode = null;
    const edgeFragment = document.createDocumentFragment();
    for (const edge of layout.edges) {
      const source = layout.map.get(edge.source), target = layout.map.get(edge.target);
      const line = svgElement('line', { x1: source.x, y1: source.y, x2: target.x, y2: target.y, class: 'graph-edge' });
      const title = svgElement('title'); title.textContent = `${source.label} → ${edge.label} → ${target.label}`;
      line.append(title);
      edgeFragment.append(line);
      state.edgeElements.push({ element: line, edge });
    }
    const nodeFragment = document.createDocumentFragment();
    for (const node of layout.nodes) {
      const type = String(node.type).toLowerCase();
      const isCase = type === 'case';
      const radius = node.id === layout.activeId ? 17 : isCase ? 12 : type === 'concept' ? 9 : 7;
      const group = svgElement('g', { class: `graph-node type-${type.replace(/[^a-z]/g, '')}`, transform: `translate(${node.x} ${node.y})`, tabindex: '0', role: 'button', 'aria-label': `${node.type}: ${node.label}. Press Enter to inspect.`, 'aria-pressed': 'false' });
      const title = svgElement('title'); title.textContent = `${node.type}: ${node.label}`;
      group.append(title, svgElement('circle', { r: radius + 5, class: 'node-focus-ring' }), svgElement('circle', { r: radius }));
      const label = svgElement('text', { 'text-anchor': 'middle', y: radius + 17, class: 'node-label' });
      group.append(label);
      group.addEventListener('click', (event) => { event.stopPropagation(); focusNode(node.id); });
      group.addEventListener('keydown', (event) => {
        if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); event.stopPropagation(); focusNode(node.id); }
        if (event.key === 'Escape') { event.preventDefault(); focusNode(null); $('knowledge-graph').focus(); }
      });
      group.addEventListener('focus', () => focusNode(node.id));
      nodeFragment.append(group);
      state.nodeElements.set(node.id, group);
    }
    $('graph-edges').replaceChildren(edgeFragment);
    $('graph-nodes').replaceChildren(nodeFragment);
    resetView();
    placeGraphLabels(layout, state.nodeElements, $('knowledge-graph'));
    $('node-inspector').replaceChildren(element('p', '', 'Select a node to inspect its connections.'));
  }

  function focusNode(id) {
    if (!state.graph) return;
    state.focusedNode = id;
    const linked = new Set(id ? [id] : []);
    for (const edge of state.graph.edges) if (edge.source === id || edge.target === id) { linked.add(edge.source); linked.add(edge.target); }
    for (const [nodeId, node] of state.nodeElements) {
      node.classList.toggle('is-focused', nodeId === id);
      node.classList.toggle('is-neighbor', Boolean(id) && linked.has(nodeId));
      node.classList.toggle('is-muted', Boolean(id) && !linked.has(nodeId));
      node.setAttribute('aria-pressed', String(nodeId === id));
    }
    for (const { element: line, edge } of state.edgeElements) {
      const selected = edge.source === id || edge.target === id;
      line.classList.toggle('is-focused', selected);
      line.classList.toggle('is-muted', Boolean(id) && !selected);
    }
    placeGraphLabels(state.layout, state.nodeElements, $('knowledge-graph'), id);
    const node = state.graph.nodes.find((item) => item.id === id);
    if (!node) { $('node-inspector').replaceChildren(element('p', '', 'Select a node to inspect its connections.')); return; }
    const connected = state.graph.edges.filter((edge) => edge.source === id || edge.target === id);
    const fragment = document.createDocumentFragment();
    fragment.append(element('h3', '', node.label), element('p', 'node-meta', `${node.type} · ${connected.length} ${connected.length === 1 ? 'connection' : 'connections'}${state.graph.limited ? ' shown' : ''}`));
    const list = element('ul', 'node-connections');
    const map = new Map(state.graph.nodes.map((item) => [item.id, item]));
    for (const edge of connected.slice(0, 6)) {
      const other = map.get(edge.source === id ? edge.target : edge.source);
      list.append(element('li', '', `${edge.source === id ? '→' : '←'} ${edge.label}: ${other?.label || 'Connected node'}`));
    }
    if (connected.length > 6) list.append(element('li', '', `And ${connected.length - 6} more connections in this view.`));
    fragment.append(list);
    const knownCases = (node.case_ids || []).map((caseId) => state.records.get(caseId)).filter(Boolean);
    if (knownCases.length) {
      const actions = element('div', 'node-case-actions');
      for (const record of knownCases.slice(0, 5)) actions.append(button(`Open ${record.id}`, 'text-button', () => selectCase(record, state.relatedIds.has(record.id), true)));
      fragment.append(actions);
    }
    $('node-inspector').replaceChildren(fragment);
  }

  function updateView() {
    $('graph-transform').setAttribute('transform', `translate(${state.view.x} ${state.view.y}) scale(${state.view.scale})`);
    $('zoom-level').textContent = `${Math.round(state.view.scale * 100)}%`;
    $('zoom-in').disabled = state.view.scale >= 3.5;
    $('zoom-out').disabled = state.view.scale <= .4;
  }
  function resetView() { state.view = { x: 0, y: 0, scale: 1 }; updateView(); }
  function zoom(factor, x = 340, y = 280) {
    const next = Math.max(.4, Math.min(3.5, state.view.scale * factor));
    const ratio = next / state.view.scale;
    state.view.x = x - (x - state.view.x) * ratio;
    state.view.y = y - (y - state.view.y) * ratio;
    state.view.scale = next;
    updateView();
  }
  function svgPoint(event) {
    const svg = $('knowledge-graph');
    const point = svg.createSVGPoint(); point.x = event.clientX; point.y = event.clientY;
    const matrix = svg.getScreenCTM();
    return matrix ? point.matrixTransform(matrix.inverse()) : { x: 340, y: 280 };
  }

  let drag = null;
  const graphSvg = $('knowledge-graph');
  new ResizeObserver(() => {
    if (state.layout) placeGraphLabels(state.layout, state.nodeElements, graphSvg, state.focusedNode);
  }).observe(graphSvg);
  graphSvg.addEventListener('pointerdown', (event) => {
    if (event.button !== 0 || event.target.closest('.graph-node')) return;
    const point = svgPoint(event);
    drag = { pointerId: event.pointerId, x: point.x, y: point.y, startX: state.view.x, startY: state.view.y, moved: false };
    graphSvg.setPointerCapture(event.pointerId);
  });
  graphSvg.addEventListener('pointermove', (event) => {
    if (!drag || drag.pointerId !== event.pointerId) return;
    const point = svgPoint(event);
    if (Math.abs(point.x - drag.x) + Math.abs(point.y - drag.y) > 4) drag.moved = true;
    state.view.x = drag.startX + point.x - drag.x;
    state.view.y = drag.startY + point.y - drag.y;
    updateView();
  });
  graphSvg.addEventListener('pointerup', (event) => {
    if (!drag || drag.pointerId !== event.pointerId) return;
    if (!drag.moved) focusNode(null);
    drag = null;
    graphSvg.releasePointerCapture(event.pointerId);
  });
  graphSvg.addEventListener('pointercancel', () => { drag = null; });
  graphSvg.addEventListener('wheel', (event) => {
    event.preventDefault();
    const point = svgPoint(event);
    zoom(event.deltaY < 0 ? 1.1 : 1 / 1.1, point.x, point.y);
  }, { passive: false });
  graphSvg.addEventListener('keydown', (event) => {
    if (event.key === '+' || event.key === '=') zoom(1.2);
    else if (event.key === '-') zoom(1 / 1.2);
    else if (event.key === 'Home' || event.key === '0') resetView();
    else if (event.key === 'ArrowLeft') { state.view.x += 30; updateView(); }
    else if (event.key === 'ArrowRight') { state.view.x -= 30; updateView(); }
    else if (event.key === 'ArrowUp') { state.view.y += 30; updateView(); }
    else if (event.key === 'ArrowDown') { state.view.y -= 30; updateView(); }
    else return;
    event.preventDefault();
  });
  $('zoom-in').addEventListener('click', () => zoom(1.25));
  $('zoom-out').addEventListener('click', () => zoom(.8));
  $('graph-reset').addEventListener('click', () => { resetView(); focusNode(null); });
  $('graph-scope').addEventListener('click', () => loadGraph(state.graphScope === 'case' ? null : state.selected?.id));
  $('search-form').addEventListener('submit', (event) => { event.preventDefault(); search(); });
  $('equipment-filter').addEventListener('change', search);
  function setExamples(collection) {
    const examples = collection?.kind === 'official' ? ['generic esp32','board not detected']
      : collection?.kind === 'synthetic' ? ['poor pickup','not charging'] : [collection?.example_query || ''];
    $('example-queries').replaceChildren(document.createTextNode('Try '));
    examples.forEach((query,index) => {
      if (index) $('example-queries').append(document.createTextNode(' or '));
      const example = button(query, 'text-button example-query', () => { $('search-input').value = query; search(); });
      example.dataset.query = query;
      $('example-queries').append(example);
    });
  }
  function beforeCollectionChange() {
    state.changing = true; state.collectionEpoch += 1; state.searchSequence += 1; state.sourceSequence += 1;
    state.searchController?.abort();
    clearSelection(); clearGraph('Loading a new collection…');
    state.records.clear(); state.relatedIds.clear();
    $('results').replaceChildren(); $('related-section').hidden = true;
    $('case-detail').replaceChildren(emptyState('Loading collection', 'Finding the first supported case…'));
    $('search-button').disabled = true; $('equipment-filter').disabled = true;
  }
  async function activateCollection(health) {
    displayHealth(health);
    state.changing = false;
    setExamples(health.collection);
    $('search-input').value = health.collection.example_query;
    $('search-input').placeholder = `Try ${health.collection.example_query}`;
    $('search-button').disabled = false;
    await loadEquipment();
    await search();
  }
  const collections = setupCollections({api,
    beforeChange:beforeCollectionChange,
    loaded:activateCollection,
    async failed() {
      state.changing = false; $('search-button').disabled = false;
      await loadEquipment(); await search();
    }
  });
  $('health-retry').addEventListener('click', () => { loadHealth(); loadEquipment(); search(); });
  document.addEventListener('visibilitychange', () => { if (!document.hidden) loadHealth(); });
  setInterval(() => { if (!document.hidden) loadHealth(); }, 30000);
  const health = await loadHealth();
  if (new URLSearchParams(location.search).get('collection') === 'arduino') {
    await collections.loadBundled('arduino');
  } else {
    if (health?.collection) {
      $('search-input').value = health.collection.example_query;
      $('search-input').placeholder = `Try ${health.collection.example_query}`;
      setExamples(health.collection);
    }
    await loadEquipment();
    search();
  }
})();
