# Pystachy's subset implementation of CPython 3.13.16's Lib/asyncio/coroutines.py
# (lib/provenance.md): iscoroutine(), which the static type of its argument decides
# (lib/_pystachy_coro.py's iscoroutine()), as it does in CPython for a coroutine of an async def
# and for a value of any other type. Left out: iscoroutinefunction(), the debug mode's
# _is_debug_mode() and _format_coroutine(), which reads a coroutine's frame.

__all__ = 'iscoroutine',

import _pystachy_coro


def iscoroutine(obj) -> bool:
    """Return True if obj is a coroutine object."""
    return _pystachy_coro.iscoroutine(obj)
