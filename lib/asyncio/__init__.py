"""The asyncio package, tracking PEP 3156."""

# Pystachy port of CPython 3.13.16's Lib/asyncio/__init__.py (lib/provenance.md): the event loop,
# futures, tasks, runners and timeouts, without I/O (protocols, streams, subprocesses,
# transports), threads and task groups, and with base_events.BaseEventLoop for
# the platform's event loop (unix_events). Each change is marked "Pystachy port".

# flake8: noqa

# Pystachy port: no sys (the platform's modules)

# Pystachy port: the submodules, which CPython's imports below bind in the package
from . import base_events, coroutines, events, exceptions, futures, locks, queues, runners, tasks, timeouts

# This relies on each of the submodules having an __all__ variable.
from .base_events import *
from .coroutines import *
from .events import *
from .exceptions import *
from .futures import *
from .locks import *
# Pystachy port: no protocols
from .runners import *
from .queues import *
# Pystachy port: no streams and subprocess
from .tasks import *
# Pystachy port: no taskgroups
from .timeouts import *
# Pystachy port: no threads and transports

__all__ = (base_events.__all__ +
           coroutines.__all__ +
           events.__all__ +
           exceptions.__all__ +
           futures.__all__ +
           locks.__all__ +
           runners.__all__ +
           queues.__all__ +
           tasks.__all__ +
           timeouts.__all__)  # Pystachy port: the modules above

# Pystachy port: no windows_events or unix_events (base_events.BaseEventLoop is the event loop)


def to_thread(func, /, *args, **kwargs):
    # Pystachy port: threads.to_thread() is not supported
    raise NotImplementedError("asyncio.to_thread() is not supported: a Pystachy program runs one thread; call func in a coroutine")
