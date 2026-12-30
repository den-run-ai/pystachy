"""Event loop mixins."""

# Pystachy port of CPython 3.13.16's Lib/asyncio/mixins.py (lib/provenance.md): one thread, so no
# lock guards the loop's binding, and _loop is an annotated field of the class (lib/asyncio's
# classes set it in __init__). Each change is marked "Pystachy port".

from . import base_events  # Pystachy port: the loop's type
from . import events
# Pystachy port: no threading and _global_lock (one thread)


class _LoopBoundMixin:
    _loop: "base_events.BaseEventLoop | None" = None  # Pystachy port: annotated

    def _get_loop(self) -> "base_events.BaseEventLoop | None":  # Pystachy port: annotated
        loop = events._get_running_loop()

        if self._loop is None:
            self._loop = loop  # Pystachy port: no _global_lock (one thread)
        if loop is not self._loop:
            raise RuntimeError(f'{self!r} is bound to a different event loop')
        return loop
