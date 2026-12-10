// Request/response adapter; no application data or engine runs on the page thread.
export function createBrowserClient({workerUrl = new URL('./browser-worker.js', import.meta.url), startupTimeout = 60000, requestTimeout = 15000} = {}) {
  const pending = new Map();
  const running = new Map();
  let worker, nextId = 0, failure = null, ready = false, startupTimer;
  let resolveReady, rejectReady;
  const started = new Promise((resolve, reject) => { resolveReady = resolve; rejectReady = reject; });
  // Startup can fail before the page makes its first request.
  started.catch(() => {});

  function stop(error, graceful = false) {
    if (failure) return;
    failure = error;
    clearTimeout(startupTimer);
    rejectReady(error);
    for (const job of [...pending.values()]) job.finish(error);
    for (const timer of running.values()) clearTimeout(timer);
    running.clear();
    if (worker && graceful) {
      const closing = worker;
      closing.postMessage({type: 'close'});
      // An idle worker frees the handle; a busy/stuck worker is forcibly ended.
      setTimeout(() => closing.terminate(), 50);
    } else worker?.terminate();
    worker = null;
  }

  try {
    worker = new Worker(workerUrl, {type: 'module', name: 'manualgraph-database'});
    startupTimer = setTimeout(() => stop(new Error('Browser engine startup timed out. Reload to retry.')), startupTimeout);
    worker.onmessage = ({data: message}) => {
      if (message.type === 'ready') {
        if (ready || failure) return;
        ready = true;
        clearTimeout(startupTimer);
        resolveReady();
      } else if (message.type === 'fatal') {
        stop(new Error(message.error || 'The browser engine stopped. Reload to retry.'));
      } else {
        clearTimeout(running.get(message.id));
        running.delete(message.id);
        const job = pending.get(message.id);
        if (!job) return; // A cancelled request may still finish in the worker.
        if (message.error) job.finish(Object.assign(new Error(message.error), {status: message.status || 500}));
        else job.finish(null, message.data);
      }
    };
    worker.onerror = event => {
      event.preventDefault();
      stop(new Error('The browser engine worker failed. Reload to retry.'));
    };
    worker.onmessageerror = () => stop(new Error('The browser engine worker returned an unreadable response. Reload to retry.'));
  } catch (error) {
    stop(new Error(`The browser engine worker could not start: ${error.message}. Reload to retry.`));
  }

  function request(path, {signal, payload} = {}) {
    if (failure) return Promise.reject(failure);
    if (signal?.aborted) return Promise.reject(new DOMException('Request cancelled.', 'AbortError'));
    return new Promise((resolve, reject) => {
      const id = ++nextId;
      const abort = () => finish(new DOMException('Request cancelled.', 'AbortError'), undefined, true);
      const finish = (error, data, cancelled = false) => {
        if (!pending.delete(id)) return;
        // Cancellation releases the caller, but cannot interrupt synchronous
        // WASM. Keep its execution deadline until a reply or worker termination.
        if (!cancelled) {
          clearTimeout(running.get(id));
          running.delete(id);
        }
        signal?.removeEventListener('abort', abort);
        if (error) reject(error);
        else resolve(data);
      };
      pending.set(id, {finish});
      signal?.addEventListener('abort', abort, {once: true});
      started.then(() => {
        if (!pending.has(id)) return;
        // Terminating the worker also bounds a synchronous WASM query that hangs.
        running.set(id, setTimeout(() => stop(new Error('Browser engine request timed out. Reload to start a new session.')), requestTimeout));
        try { worker.postMessage({type: 'request', id, path, payload}); }
        catch (error) { finish(error); }
      }, error => finish(error));
    });
  }

  function close() {
    if (failure) return;
    stop(new Error('Browser database is closed. Reload to start a new session.'), true);
  }
  return {request, close};
}
