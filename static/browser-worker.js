// The dedicated worker is the only owner of the in-memory WASM database.
import { BrowserGraphStore } from './browser-graph.js';
import { isWasmTrap } from './vendor/relate/trap.js';

let store;
try {
  store = await BrowserGraphStore.open();
  self.postMessage({type: 'ready'});
} catch (error) {
  self.postMessage({type: 'fatal', error: `Browser engine startup failed: ${error.message || error}. Reload to retry.`});
  self.close();
}

let queue = Promise.resolve();
async function handle(message) {
  if (message.type === 'close') {
    store?.close();
    self.close();
    return;
  }
  if (message.type !== 'request' || !store) return;
  try {
    if (message.path === '/api/collection') {
      if (message.payload === undefined) throw Object.assign(new Error('collection: expected an object.'), {status:400});
      const next = await BrowserGraphStore.open(message.payload);
      let health;
      try { health = next.health(); } catch (error) { next.close(); throw error; }
      const previous = store;
      store = next;
      previous.close();
      self.postMessage({id:message.id, data:health});
      return;
    }
    self.postMessage({id: message.id, data: store.request(message.path)});
  } catch (error) {
    if (isWasmTrap(error)) {
      store?.close();
      self.postMessage({type: 'fatal', error: 'The browser engine stopped unexpectedly. Reload to start a new session.'});
      self.close();
    } else {
      self.postMessage({id: message.id, error: error.message || String(error), status: error.status || 500});
    }
  }
}
// Async hashing must not let reads or a second import overtake a pending swap.
self.onmessage = ({data:message}) => { queue = queue.then(() => handle(message)); };
