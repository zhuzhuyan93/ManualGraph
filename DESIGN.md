# ManualGraph design

The approved identity is a forest-green application header on warm paper. Preserve the quiet, compact manual-workbench character. The application opens directly into a task, without a marketing hero or decorative statistics.

## Surface and hierarchy

The Operate surface contains a compact application header, one search region, and a results / selected case / knowledge graph workspace. Desktop shows all three together; medium screens place the graph below the case; mobile stacks the workspace. Source text expands inline beside its evidence.

The title states the task: “From symptom to source.” Data quantities are secondary collection context. Retrieved matches and cases connected by concepts are visibly separated. A connected case carries an explicit scope note.

## Tokens

- Forest: `#18271e`; primary text: `#253329`; muted text: `#626b5d`.
- Paper: `#f4f5ef`; reading surface: `#fdfef9`; divider: `#d9ded1`.
- Action: `#34563c`; selected tint: `#e6ecd9`; focus: `#6c803e`.
- Concepts: ochre; sources: muted blue; cases: forest; remaining graph details: sage.
- Segoe UI with local Arial and sans-serif fallbacks. Fixed rem type scale. No remote font dependency.
- Controls use 8 px corners, source panels use the same radius, and small tags use 4 px corners. Flat borders define structure; no decorative shadow layer.

## Interaction

All API text is placed through DOM text nodes. The search, equipment filter, source evidence and graph have loading, empty and retry states. Native engine health is fetched at load, when the page becomes visible and every 30 seconds while visible.

Graph positions derive deterministically from returned nodes and edges. Every node has an accessible name, keyboard focus and an inspector listing actual relationships. Drag pans the canvas; scroll, buttons and plus/minus zoom; arrow keys pan; Home resets. Graph geometry is a diagram, not decorative artwork.

Buttons use restrained 150 ms color changes. There is no entrance choreography. Reduced motion disables transitions. Standard native select and search inputs keep familiar behavior. Focus, selection color and caret follow the palette.

## Content rules

Always expose the active collection's provenance: official-source curated documentation, synthetic demonstration, or user-supplied unverified data. Keep each cause, check, evidence excerpt and exact source section attached to its own case. Concept links are exploration, not inferred diagnosis. Show backend health as observed, including unavailable state. Do not invent search records, statuses, performance numbers or connections in the client. Exact raw evidence remains available in the source view and downloaded brief even if the primary reading view formats safe Markdown.
