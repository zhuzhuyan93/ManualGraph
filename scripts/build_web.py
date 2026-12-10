"""Build a self-contained static site. Install the locked npm dependency first.

No native database, Python runtime, CDN or bundler is needed by the built site.
The output requires HTTPS or localhost HTTP, including a GitHub Pages project path.
"""
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'web-dist'
PACKAGE = ROOT / 'node_modules' / '@relate' / 'relate-wasm'
VERSION = '1.6.0'


def build():
    manifest = PACKAGE / 'package.json'
    if not manifest.is_file():
        raise SystemExit('Missing @relate/relate-wasm. Run npm ci --ignore-scripts first.')
    package = json.loads(manifest.read_text(encoding='utf-8'))
    if package.get('version') != VERSION:
        raise SystemExit(f'Expected @relate/relate-wasm {VERSION}; run npm ci --ignore-scripts.')
    for asset in ('relate.js', 'relate_bg.wasm', 'trap.js', 'snippets'):
        if not (PACKAGE / asset).exists():
            raise SystemExit(f'Incomplete WASM package: {asset}. Run npm ci --ignore-scripts.')
    license_file = ROOT / 'licenses' / 'relate-LICENSE'
    notices_file = ROOT / 'licenses' / 'relate-THIRDPARTY-NOTICES.md'
    if not license_file.is_file() or not notices_file.is_file():
        raise SystemExit('Missing vendored Relate license or dependency notices.')
    # This build only ever replaces its own fixed output directory. Refuse a
    # symlink/junction which could redirect deletion outside the checkout.
    if OUTPUT.is_symlink() or OUTPUT.resolve() != ROOT.resolve() / 'web-dist':
        raise SystemExit('Refusing to replace a redirected web-dist directory.')
    if OUTPUT.exists():
        shutil.rmtree(OUTPUT)
    OUTPUT.mkdir()
    for source in (ROOT / 'static').iterdir():
        if source.suffix in ('.js', '.css'):
            shutil.copy2(source, OUTPUT / source.name)
    html = (ROOT / 'static' / 'index.html').read_text(encoding='utf-8')
    html = html.replace('href="/style.css"', 'href="./style.css"').replace('href="/"', 'href="./"')
    html = html.replace('<script src="/app.js" defer></script>', '<script type="module" src="./browser-entry.js"></script>')
    html = html.replace('      <form id="search-form"',
        '      <p id="runtime-note" class="pane-description">Browser session only. Runs locally after loading; reload resets the graph.</p>\n      <form id="search-form"')
    (OUTPUT / 'index.html').write_text(html, encoding='utf-8', newline='\n')
    for name in ('manuals.json', 'LICENSE', 'THIRD_PARTY.md'):
        shutil.copy2(ROOT / name, OUTPUT / name)
    collections = OUTPUT / 'collections'
    collections.mkdir()
    for source, name in [(ROOT/'manuals.json','synthetic.json'),
                         (ROOT/'examples/arduino-official/arduino-official.json','arduino.json'),
                         (ROOT/'examples/template.json','template.json')]:
        shutil.copy2(source, collections / name)
    # Ship unchanged snapshots, upstream license, attribution and source manifest.
    shutil.copytree(ROOT/'examples/arduino-official', OUTPUT/'examples/arduino-official')
    # Keep the complete package, including its relative snippet imports, byte
    # for byte. npm 1.6.0 omits LICENSE, so supply the upstream tagged license.
    vendor = OUTPUT / 'vendor' / 'relate'
    shutil.copytree(PACKAGE, vendor)
    shutil.copy2(license_file, vendor / 'LICENSE')
    shutil.copy2(notices_file, vendor / 'THIRDPARTY-NOTICES.md')
    hashes = {str(path.relative_to(OUTPUT)).replace('\\', '/'): hashlib.sha256(path.read_bytes()).hexdigest()
              for path in sorted(OUTPUT.rglob('*')) if path.is_file()}
    (OUTPUT / 'build-manifest.json').write_text(json.dumps({
        'engine': '@relate/relate-wasm', 'version': VERSION, 'files_sha256': hashes,
    }, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(f'Built {OUTPUT} ({len(hashes)} files; Relate WASM {VERSION})')


if __name__ == '__main__':
    build()
