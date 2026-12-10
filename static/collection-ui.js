import {MAX_BYTES, parsePack} from './knowledge-pack.js';

const $ = id => document.getElementById(id);
const resource = name => new URL(`./collections/${name}.json`, location.href);

export function renderCollection(health) {
  const pack = health.collection;
  if (!pack) return;
  $('collection-name').textContent = `${pack.name} · ${health.case_count} cases`;
  $('collection-disclosure').textContent = pack.disclosure;
  $('collection-description').textContent = pack.description || '';
  $('collection-attribution').textContent = pack.attribution || 'No collection attribution supplied.';
  $('collection-license').textContent = [pack.license && `License: ${pack.license}`, pack.retrieved_at && `Retrieved: ${pack.retrieved_at}`].filter(Boolean).join(' · ');
  $('active-disclosure').textContent = pack.disclosure;
  $('footer-disclosure').textContent = pack.disclosure;
}

export function setupCollections({api, beforeChange, loaded, failed}) {
  let busy = false;
  const controls = [$('load-arduino'),$('load-synthetic'),$('collection-file')];
  $('collection-lifetime').textContent = window.ManualGraphBrowser
    ? 'Session only. Files stay in this browser and never leave it. Reload restores the bundled collection selected by this URL.'
    : 'Session only. Files go only to this loopback server. Imports never overwrite the original .rl store; restarting restores it.';
  $('template-download').href = resource('template').href;
  async function load(read) {
    if (busy) return;
    busy = true;
    for (const control of controls) control.disabled = true;
    $('collection-panel').setAttribute('aria-busy','true');
    $('collection-error').hidden = true;
    $('collection-status').textContent = 'Validating and loading collection…';
    let begun = false, committed = false;
    try {
      const data = await read();
      beforeChange(); begun = true;
      const health = await api('/api/collection', undefined, data);
      committed = true;
      await loaded(health);
      $('collection-status').textContent = `Loaded ${health.collection.name}.`;
    } catch (error) {
      const uncertain = begun && (!error.status || committed);
      $('collection-error').textContent = `${error.message || 'Import failed.'} ${uncertain ? 'Could not confirm the collection view; checking the current engine state.' : 'The previous collection is unchanged.'}`;
      $('collection-error').hidden = false;
      $('collection-status').textContent = '';
      if (begun) {
        if (uncertain) {
          try { await loaded(await api('/api/health')); }
          catch { await failed(); }
        } else await failed();
      }
    } finally {
      busy = false;
      for (const control of controls) control.disabled = false;
      $('collection-panel').setAttribute('aria-busy','false');
      $('collection-file').value = '';
    }
  }
  async function readResponse(response) {
    if (!response.ok) throw new Error(`Bundled collection could not be loaded (${response.status}).`);
    const bytes = await response.arrayBuffer();
    if (bytes.byteLength > MAX_BYTES) throw new Error('Collection exceeds 1 MiB UTF-8 limit.');
    return parsePack(new TextDecoder('utf-8',{fatal:true}).decode(bytes));
  }
  const loadBundled = name => load(async () => readResponse(await fetch(resource(name), {cache:'no-store'})));
  $('load-arduino').addEventListener('click', () => loadBundled('arduino'));
  $('load-synthetic').addEventListener('click', () => loadBundled('synthetic'));
  $('collection-file').addEventListener('change', () => {
    const file = $('collection-file').files[0];
    if (!file) return;
    load(async () => {
      if (file.size > MAX_BYTES) throw new Error('Collection exceeds 1 MiB UTF-8 limit.');
      return parsePack(new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer()));
    });
  });
  return {loadBundled};
}
