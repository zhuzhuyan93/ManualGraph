"""Serialize requests and atomic swaps; never close the caller-owned durable store."""
import threading
from graph_store import GraphStore
from knowledge_pack import validate_pack


class CollectionChangedError(ValueError):
    """A caller's displayed collection no longer owns the active session."""


class CollectionSession:
    def __init__(self, original):
        self.original = self.current = original
        self._lock = threading.RLock()
        self._closed = False

    def import_pack(self, data):
        data = validate_pack(data)
        with self._lock:
            if self._closed:
                raise RuntimeError('Collection session is closed')
            replacement = GraphStore(':memory:', data=data)
            try:
                health = replacement.health()
            except BaseException:
                replacement.close()
                raise
            previous, self.current = self.current, replacement
            if previous is not self.original:
                previous.close()
            return health

    def _read(self, method, *args, expected_collection=''):
        with self._lock:
            if self._closed:
                raise RuntimeError('Collection session is closed')
            if expected_collection and expected_collection != self.current.collection['fingerprint']:
                raise CollectionChangedError('The active collection changed. Refresh the collection before reading this record.')
            return getattr(self.current, method)(*args)

    def health(self): return self._read('health')
    def equipment(self, **kwargs): return self._read('equipment', **kwargs)
    def search(self, *args, **kwargs): return self._read('search', *args, **kwargs)
    def section(self, *args, **kwargs): return self._read('section', *args, **kwargs)
    def graph(self, *args, **kwargs): return self._read('graph', *args, **kwargs)

    def close(self):
        with self._lock:
            if not self._closed:
                self._closed = True
                if self.current is not self.original:
                    self.current.close()
