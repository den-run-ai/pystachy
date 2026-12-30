"""Event loop and event loop policy."""

# Pystachy's subset implementation of CPython 3.13.16's Lib/asyncio/events.py (lib/provenance.md):
# its Handle and TimerHandle, the class AbstractEventLoop, without its methods, and
# get_running_loop(), _get_running_loop(), _set_running_loop(), get_event_loop(),
# set_event_loop() and new_event_loop(), with their docstrings and messages. A Pystachy program
# runs one thread and one process, so the running loop is a global, and there is one event loop
# class (base_events.BaseEventLoop), which new_event_loop() makes, as the default policy's
# loop factory does. Left out: the policies (get_event_loop_policy(), set_event_loop_policy()
# and the policy classes), the child watchers, AbstractServer, contexts (contextvars), debug
# mode's source tracebacks, a handle's callback source in its repr, TimerHandle's equality and
# hash, and the DeprecationWarning of get_event_loop() where no loop has been set: it makes one,
# as CPython 3.13 does after that warning. A handle holds its callback as a function of no
# arguments, which call_soon() and the others make from the callback and its arguments. It takes
# none of the code that CPython's file credits to uvloop (the event loop's TLS parameters).

__all__ = (
    'AbstractEventLoop',
    'Handle', 'TimerHandle',
    'get_event_loop', 'set_event_loop', 'new_event_loop',
    '_set_running_loop', 'get_running_loop',
    '_get_running_loop',
)

from collections.abc import Callable

from . import base_events


class Handle:
    """Object returned by callback registration methods."""

    def __init__(self, callback: Callable[[], None], loop: "base_events.BaseEventLoop") -> None:
        self._loop = loop
        self._callback: Callable[[], None] | None = callback
        self._cancelled = False

    def _repr_info(self) -> list[str]:
        info = [self.__class__.__name__]
        if self._cancelled:
            info.append('cancelled')
        return info

    def __repr__(self) -> str:
        info = self._repr_info()
        return '<{}>'.format(' '.join(info))

    def cancel(self) -> None:
        if not self._cancelled:
            self._cancelled = True
            self._callback = None

    def cancelled(self) -> bool:
        return self._cancelled

    def _run(self) -> None:
        callback = self._callback
        if callback is None:
            return
        try:
            callback()
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException as exc:
            msg = 'Exception in callback'
            self._loop._pystachy_report(msg, exc, [('handle', repr(self))])


class TimerHandle(Handle):
    """Object returned by timed callback registration methods."""

    def __init__(self, when: float, callback: Callable[[], None], loop: "base_events.BaseEventLoop") -> None:
        super().__init__(callback, loop)
        self._when = when
        self._scheduled = False

    def _repr_info(self) -> list[str]:
        info = super()._repr_info()
        pos = 2 if self._cancelled else 1
        info.insert(pos, f'when={self._when}')
        return info

    def __lt__(self, other: "TimerHandle") -> bool:
        return self._when < other._when

    def __gt__(self, other: "TimerHandle") -> bool:
        return self._when > other._when

    def cancel(self) -> None:
        if not self._cancelled:
            self._loop._timer_handle_cancelled(self)
        super().cancel()

    def when(self) -> float:
        """Return a scheduled callback time.

        The time is an absolute timestamp, using the same time
        reference as loop.time().
        """
        return self._when


class AbstractEventLoop:
    """Abstract event loop."""


# The loop that set_event_loop() set, and whether it was called (the default policy's
# _local._loop and _local._set_called), and the running loop (_running_loop.loop_pid)
_event_loop: "base_events.BaseEventLoop | None" = None
_set_called = False
_running_loop: "base_events.BaseEventLoop | None" = None


def get_running_loop() -> "base_events.BaseEventLoop":
    """Return the running event loop.  Raise a RuntimeError if there is none.

    This function is thread-specific.
    """
    # NOTE: this function is implemented in C (see _asynciomodule.c)
    loop = _get_running_loop()
    if loop is None:
        raise RuntimeError('no running event loop')
    return loop


def _get_running_loop() -> "base_events.BaseEventLoop | None":
    """Return the running event loop or None.

    This is a low-level function intended to be used by event loops.
    This function is thread-specific.
    """
    # NOTE: this function is implemented in C (see _asynciomodule.c)
    return _running_loop


def _set_running_loop(loop: "base_events.BaseEventLoop | None") -> None:
    """Set the running event loop.

    This is a low-level function intended to be used by event loops.
    This function is thread-specific.
    """
    # NOTE: this function is implemented in C (see _asynciomodule.c)
    global _running_loop
    _running_loop = loop


def get_event_loop() -> "base_events.BaseEventLoop":
    """Return an asyncio event loop.

    When called from a coroutine or a callback (e.g. scheduled with call_soon
    or similar API), this function will always return the running event loop.

    If there is no running event loop set, the function will return
    the result of `get_event_loop_policy().get_event_loop()` call.
    """
    # NOTE: this function is implemented in C (see _asynciomodule.c)
    current_loop = _get_running_loop()
    if current_loop is not None:
        return current_loop
    # BaseDefaultEventLoopPolicy.get_event_loop(), but for its warning
    if _event_loop is None and not _set_called:
        set_event_loop(new_event_loop())
    loop = _event_loop
    if loop is None:
        raise RuntimeError('There is no current event loop in thread %r.'
                           % 'MainThread')
    return loop


def set_event_loop(loop: "base_events.BaseEventLoop | None") -> None:
    """Equivalent to calling get_event_loop_policy().set_event_loop(loop)."""
    global _event_loop, _set_called
    _set_called = True
    _event_loop = loop


def new_event_loop() -> "base_events.BaseEventLoop":
    """Equivalent to calling get_event_loop_policy().new_event_loop()."""
    return base_events.BaseEventLoop()
