// A deliberately small reading view. Source text and brief exports never use it.
// Unsupported syntax stays literal; no HTML parser or image element is involved.
export function evidenceContent(raw) {
  const fragment = document.createDocumentFragment();
  const tokens = /`[^`\n]*`|!?\[([^\]\n]+)\]\(([^)\n]+)\)|\*\*([^*\n]+)\*\*|(?<!\*)\*([^\s*](?:[^*\n]*[^\s*])?)\*(?!\*)/g;
  let offset = 0;
  for (const match of String(raw).matchAll(tokens)) {
    fragment.append(document.createTextNode(raw.slice(offset, match.index)));
    const [literal, label, href, strong, emphasis] = match;
    let node;
    if (label && !literal.startsWith('!') && /^https:\/\/[^\s\\]+$/u.test(href)) {
      try {
        const url = new URL(href);
        if (url.protocol === 'https:' && url.hostname && !url.username && !url.password) {
          node = document.createElement('a');
          node.textContent = label;
          node.href = href;
          node.target = '_blank';
          node.rel = 'noopener noreferrer';
        }
      } catch { /* Invalid URLs remain exact literal text. */ }
    } else if (strong || emphasis) {
      node = document.createElement(strong ? 'strong' : 'em');
      node.textContent = strong || emphasis;
    }
    fragment.append(node || document.createTextNode(literal));
    offset = match.index + literal.length;
  }
  fragment.append(document.createTextNode(raw.slice(offset)));
  return fragment;
}
