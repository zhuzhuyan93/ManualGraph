// Bound only the rendered view; API graph results and searches remain complete.
export const MAX_GRAPH_NODES = 160;
export function graphView(graph, selectedCase = graph.selected_case) {
  const totals = {total_nodes:graph.nodes.length, total_edges:graph.edges.length};
  if (graph.nodes.length <= MAX_GRAPH_NODES) return {...graph, ...totals, limited:false};
  const nodes = new Map(graph.nodes.map(node => [node.id,node]));
  const neighbors = new Map(graph.nodes.map(node => [node.id,[]]));
  for (const edge of graph.edges) {
    if (!nodes.has(edge.source) || !nodes.has(edge.target)) continue;
    neighbors.get(edge.source).push(edge.target);
    neighbors.get(edge.target).push(edge.source);
  }
  const kinds = ['Case','Equipment','Component','Symptom','Cause','Check','Section','Manual','Concept'];
  const compare = (a,b) => kinds.indexOf(nodes.get(a).type) - kinds.indexOf(nodes.get(b).type) || (a < b ? -1 : a > b ? 1 : 0);
  for (const adjacent of neighbors.values()) adjacent.sort(compare);
  const roots = [...nodes.keys()].sort(compare);
  const selected = `case:${selectedCase}`;
  if (selectedCase && nodes.has(selected)) roots.unshift(selected);
  const seen = new Set(), chosen = [];
  // Stable breadth-first neighborhoods prioritize the selected case and its
  // own evidence path before moving into disconnected components.
  for (const root of roots) {
    if (seen.has(root)) continue;
    const queue = [root]; seen.add(root);
    for (let i=0; i<queue.length && chosen.length<MAX_GRAPH_NODES; i++) {
      const id = queue[i]; chosen.push(nodes.get(id));
      for (const neighbor of neighbors.get(id)) {
        if (!seen.has(neighbor)) { seen.add(neighbor); queue.push(neighbor); }
      }
    }
    if (chosen.length === MAX_GRAPH_NODES) break;
  }
  const shown = new Set(chosen.map(node => node.id));
  return {...graph, ...totals, limited:true, nodes:chosen,
    edges:graph.edges.filter(edge => shown.has(edge.source) && shown.has(edge.target))};
}
