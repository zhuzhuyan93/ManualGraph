function labelLines(label) {
  const lines = [''];
  for (const word of String(label).split(/\s+/)) {
    if (lines.at(-1).length + word.length > 23 && lines.at(-1)) lines.push('');
    lines[lines.length-1] += `${lines.at(-1) ? ' ' : ''}${word}`;
  }
  return lines.slice(0,2).map((line,index) => line.length > 25 || (index === 1 && lines.length > 2) ? `${line.slice(0,23)}…` : line);
}

// Label placement changes presentation only: all returned nodes and edges remain.
export function placeGraphLabels(layout, elements, svg, focusedId = null) {
  const matrix = svg.getScreenCTM();
  const unit = matrix ? 1 / Math.hypot(matrix.a, matrix.b) : 1;
  const gap = 5 * unit, lineHeight = 15 * unit;
  const occupied = layout.nodes.map(node => {
    const radius = node.id === layout.activeId ? 17 : node.type === 'Case' ? 12 : node.type === 'Concept' ? 9 : 7;
    return {x:node.x-radius-gap, y:node.y-radius-gap, width:2*(radius+gap), height:2*(radius+gap)};
  });
  const overlaps = (a,b) => a.x < b.x+b.width && a.x+a.width > b.x && a.y < b.y+b.height && a.y+a.height > b.y;
  const priority = node => node.id === focusedId ? 0 : node.id === layout.activeId ? 1
    : node.type === 'Concept' ? 2 : node.type === 'Case' ? 3 : node.type === 'Equipment' ? 4 : 5;
  const nodes = [...layout.nodes].sort((a,b) => priority(a)-priority(b) || a.id.localeCompare(b.id));
  for (const node of nodes) {
    const label = elements.get(node.id).querySelector('.node-label');
    const lines = node.type === 'Case' && node.id !== focusedId
      ? [node.id.replace(/^case:/,'')]
      : labelLines(node.label);
    label.replaceChildren(...lines.map((line,index) => {
      const span = document.createElementNS('http://www.w3.org/2000/svg','tspan');
      span.setAttribute('x','0'); span.setAttribute('dy',index ? lineHeight : 0); span.textContent = line;
      return span;
    }));
    label.style.fontSize = `${12.5 * unit}px`;
    label.style.opacity = '0';
    label.removeAttribute('transform');
    label.setAttribute('y', '0');
    if (focusedId ? node.id !== focusedId : priority(node) > 4 || (!layout.activeId && node.type === 'Case')) continue;
    const box = label.getBBox();
    const radius = node.id === layout.activeId ? 17 : node.type === 'Case' ? 12 : node.type === 'Concept' ? 9 : 7;
    let placed;
    // Prefer nearby labels. Extra offsets let the active case clear a dense hub.
    for (const distance of [radius+gap, radius+gap+18*unit, radius+gap+36*unit]) {
      const candidates = [
        {x:node.x-box.width/2, y:node.y+distance},
        {x:node.x-box.width/2, y:node.y-distance-box.height},
        {x:node.x+distance, y:node.y-box.height/2},
        {x:node.x-distance-box.width, y:node.y-box.height/2},
      ];
      for (const candidate of candidates) {
        const rect = {...candidate,width:box.width,height:box.height};
        if (rect.x < gap || rect.x+rect.width > 680-gap || rect.y < gap || rect.y+rect.height > 510-gap) continue;
        const padded = {x:rect.x-gap/2,y:rect.y-gap/2,width:rect.width+gap,height:rect.height+gap};
        if (!occupied.some(other => overlaps(padded,other))) { placed = rect; break; }
      }
      if (placed) break;
    }
    // A focused node always has a readable full label in the inspector, even
    // when no collision-free label fits within a dense graph's canvas.
    if (!placed) continue;
    label.setAttribute('transform', `translate(${placed.x-node.x-box.x} ${placed.y-node.y-box.y})`);
    label.style.opacity = '1';
    occupied.push({x:placed.x-gap/2,y:placed.y-gap/2,width:placed.width+gap,height:placed.height+gap});
  }
}
