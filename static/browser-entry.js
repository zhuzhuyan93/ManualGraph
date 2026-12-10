// Included only by the generated static build, never by the native server.
import { createBrowserClient } from './browser-client.js';

window.ManualGraphBrowser = createBrowserClient();
window.addEventListener('pagehide', () => window.ManualGraphBrowser.close());
window.addEventListener('pageshow', event => {
  if (event.persisted) location.reload();
});
await import('./app.js');
