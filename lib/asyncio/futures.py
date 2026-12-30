"""A Future class similar to the one in PEP 3148."""

# Pystachy port of CPython 3.13.16's Lib/asyncio/futures.py (lib/provenance.md), with the
# messages of its C accelerator (Modules/_asynciomodule.c), which CPython imports over it. A
# Future that a program makes (Future(), loop.create_future()) holds None: a field has one type,
# and this class is the base of Task, a class template of its coroutine's type, whose result()
# gives what the coroutine returned (tasks.py). loop.create_future() makes a _PystachyFuture,
# which a coroutine can await (see that class). A callback takes the future, and runs in no
# context (contextvars). Left out: debug mode's source tracebacks, the report of an exception
# that no code retrieved (__del__), a callback's source in the repr, and wrap_future() and the
# other bridges to concurrent.futures. Each change is marked "Pystachy port".

__all__ = (
    'Future', 'isfuture',  # Pystachy port: no wrap_future (concurrent.futures)
)

from collections.abc import Callable  # Pystachy port: callbacks' type
from types import GenericAlias

from . import base_events  # Pystachy port: the loop's type
from . import events
from . import exceptions


# Pystachy port: base_futures' isfuture() and states, without its reprs, which format
# callbacks' sources (format_helpers)
def isfuture(obj) -> bool:
    """Check for a Future.

    This returns True when obj is a Future instance or is advertising
    itself as duck-type compatible by setting _asyncio_future_blocking.
    See comment in Future for more details.
    """
    return isinstance(obj, Future)


_PENDING = 'PENDING'
_CANCELLED = 'CANCELLED'
_FINISHED = 'FINISHED'


# Pystachy port: the future whose __await__() suspended the coroutine of the task that runs it,
# which takes it from here (tasks.py: Task.__step_run_and_handle_result), where CPython's
# __await__() yields it to the task: a coroutine yields None
_pystachy_blocking: list["Future"] = []


def _pystachy_take_blocking() -> "Future | None":
    if not _pystachy_blocking:
        return None
    return _pystachy_blocking.pop()


# Pystachy port: a CancelledError as a BaseException, which an object of a class of the program
# is converted to only where it is raised and caught (an exception has no __context__ that
# the raise would change)
def _pystachy_exception(exc: exceptions.CancelledError) -> BaseException:
    try:
        raise exc
    except BaseException as caught:
        return caught


class Future:
    """This class is *almost* compatible with concurrent.futures.Future.

    Differences:

    - This class is not thread-safe.

    - result() and exception() do not take a timeout argument and
      raise an exception when the future isn't done yet.

    - Callbacks registered with add_done_callback() are always called
      via the event loop's call_soon().

    - This class is not compatible with the wait() and as_completed()
      methods in the concurrent.futures package.

    (In Python 3.4 or later we may be able to unify the implementations.)
    """

    # Pystachy port: the class variables that serve as defaults for instance variables are
    # instance variables, set by __init__(); there is no _result, which is None, and no
    # _source_traceback (debug mode)

    # This field is used for a dual purpose:
    # - Its presence is a marker to declare that a class implements
    #   the Future protocol (i.e. is intended to be duck-type compatible).
    #   The value must also be not-None, to enable a subclass to declare
    #   that it is not compatible by setting this to None.
    # - It is set by __iter__() below so that Task._step() can tell
    #   the difference between
    #   `await Future()` or`yield from Future()` (correct) vs.
    #   `yield Future()` (incorrect).

    def __init__(self, *, loop: "base_events.BaseEventLoop | None" = None) -> None:  # Pystachy port: annotated
        """Initialize the future.

        The optional event_loop argument allows explicitly setting the event
        loop object used by the future. If it's not provided, the future uses
        the default event loop.
        """
        # Pystachy port: the class variables (see above)
        self._state = _PENDING
        self._exception: BaseException | None = None
        self._cancel_message: str | None = None
        # A saved CancelledError for later chaining as an exception context.
        self._cancelled_exc: exceptions.CancelledError | None = None
        self._asyncio_future_blocking = False
        self.__log_traceback = False
        if loop is None:
            self._loop = events.get_event_loop()
        else:
            self._loop = loop
        self._callbacks: list[Callable[[Future], None]] = []  # Pystachy port: no contexts

    def __repr__(self) -> str:
        # Pystachy port: base_futures._future_repr(), without the callbacks
        info = ' '.join(self._repr_info())
        return f'<{self.__class__.__name__} {info}>'

    def _repr_info(self) -> list[str]:
        # Pystachy port: base_futures._future_repr_info(), without the callbacks, of a result
        # that is None
        info = [self._state.lower()]
        if self._state == _FINISHED:
            if self._exception is not None:
                info.append(f'exception={self._exception!r}')
            else:
                info.append('result=None')
        return info
    # Pystachy port: no __del__(), whose report of an exception that no code retrieved depends
    # on when CPython frees the future

    __class_getitem__ = classmethod(GenericAlias)

    @property
    def _log_traceback(self) -> bool:  # Pystachy port: annotated
        return self.__log_traceback

    @_log_traceback.setter
    def _log_traceback(self, val: bool) -> None:  # Pystachy port: annotated
        if val:
            raise ValueError('_log_traceback can only be set to False')
        self.__log_traceback = False

    def get_loop(self) -> "base_events.BaseEventLoop":  # Pystachy port: annotated
        """Return the event loop the Future is bound to."""
        loop = self._loop
        if loop is None:
            raise RuntimeError("Future object is not initialized.")
        return loop

    def _make_cancelled_error(self) -> exceptions.CancelledError:  # Pystachy port: annotated
        """Create the CancelledError to raise if the Future is cancelled.

        This should only be called once when handling a cancellation since
        it erases the saved context exception value.
        """
        if self._cancelled_exc is not None:
            exc = self._cancelled_exc
            self._cancelled_exc = None
            return exc

        if self._cancel_message is None:
            exc = exceptions.CancelledError()
        else:
            exc = exceptions.CancelledError(self._cancel_message)
        return exc

    def cancel(self, msg: str | None = None) -> bool:  # Pystachy port: annotated
        """Cancel the future and schedule callbacks.

        If the future is already done or cancelled, return False.  Otherwise,
        change the future's state to cancelled, schedule the callbacks and
        return True.
        """
        self.__log_traceback = False
        if self._state != _PENDING:
            return False
        self._state = _CANCELLED
        self._cancel_message = msg
        self.__schedule_callbacks()
        return True

    def __schedule_callbacks(self):
        """Internal: Ask the event loop to call all callbacks.

        The callbacks are scheduled to be called as soon as possible. Also
        clears the callback list.
        """
        callbacks = self._callbacks[:]
        if not callbacks:
            return

        self._callbacks[:] = []
        for callback in callbacks:  # Pystachy port: no contexts
            self._loop.call_soon(callback, self)

    def cancelled(self) -> bool:  # Pystachy port: annotated
        """Return True if the future was cancelled."""
        return self._state == _CANCELLED

    # Don't implement running(); see http://bugs.python.org/issue18699

    def done(self) -> bool:  # Pystachy port: annotated
        """Return True if the future is done.

        Done means either that a result / exception are available, or that the
        future was cancelled.
        """
        return self._state != _PENDING

    def result(self) -> None:  # Pystachy port: annotated (the result is None)
        """Return the result this future represents.

        If the future has been cancelled, raises CancelledError.  If the
        future's result isn't yet available, raises InvalidStateError.  If
        the future is done and has an exception set, this exception is raised.
        """
        self._pystachy_check_result()

    def _pystachy_check_result(self) -> None:
        # Pystachy port: what result() checks before it returns the result, which Task's and
        # the gathering future's result() check too; the C accelerator's message, and no
        # traceback (Pystachy keeps none)
        if self._state == _CANCELLED:
            raise self._make_cancelled_error()
        if self._state != _FINISHED:
            raise exceptions.InvalidStateError('Result is not set.')
        self.__log_traceback = False
        exc = self._exception
        if exc is not None:
            raise exc

    def exception(self) -> BaseException | None:  # Pystachy port: annotated
        """Return the exception that was set on this future.

        The exception (or None if no exception was set) is returned only if
        the future is done.  If the future has been cancelled, raises
        CancelledError.  If the future isn't done yet, raises
        InvalidStateError.
        """
        if self._state == _CANCELLED:
            raise self._make_cancelled_error()
        if self._state != _FINISHED:
            raise exceptions.InvalidStateError('Exception is not set.')
        self.__log_traceback = False
        return self._exception

    def add_done_callback(self, fn: "Callable[[Future], None]") -> None:  # Pystachy port: annotated, no context (contextvars)
        """Add a callback to be run when the future becomes done.

        The callback is called with a single argument - the future object. If
        the future is already done when this is called, the callback is
        scheduled with call_soon.
        """
        if self._state != _PENDING:
            self._loop.call_soon(fn, self)
        else:
            self._callbacks.append(fn)  # Pystachy port: no contexts

    # New method not in PEP 3148.

    def remove_done_callback(self, fn: "Callable[[Future], None]") -> int:  # Pystachy port: annotated
        """Remove all instances of a callback from the "call when done" list.

        Returns the number of callbacks removed.
        """
        filtered_callbacks = [f  # Pystachy port: no contexts
                              for f in self._callbacks
                              if f != fn]
        removed_count = len(self._callbacks) - len(filtered_callbacks)
        if removed_count:
            self._callbacks[:] = filtered_callbacks
        return removed_count

    # So-called internal methods (note: no set_running_or_notify_cancel()).

    def set_result(self, result):
        """Mark the future done and set its result.

        If the future is already done when this method is called, raises
        InvalidStateError.
        """
        # Pystachy port: the result is None (see the module's note)
        if result is not None:
            raise NotImplementedError("a result other than None is not supported for a Future that a program makes: return the value from a coroutine, and await its task")
        if self._state != _PENDING:
            raise exceptions.InvalidStateError('invalid state')  # Pystachy port: the C accelerator's message
        self._state = _FINISHED
        self.__schedule_callbacks()

    def set_exception(self, exception: BaseException) -> None:  # Pystachy port: annotated, no exception class
        """Mark the future done and set an exception.

        If the future is already done when this method is called, raises
        InvalidStateError.
        """
        if self._state != _PENDING:
            raise exceptions.InvalidStateError('invalid state')  # Pystachy port: the C accelerator's message
        if isinstance(exception, StopIteration):
            new_exc = RuntimeError("StopIteration interacts badly with "
                                   "generators and cannot be raised into a "
                                   "Future")
            # Pystachy port: no __cause__ and __context__ (an exception has no attributes)
            exception = new_exc
        self._exception = exception
        self._state = _FINISHED  # Pystachy port: no _exception_tb (no tracebacks)
        self.__schedule_callbacks()
        self.__log_traceback = True

    def __await__(self):
        if not self.done():
            self._asyncio_future_blocking = True
            # Pystachy port: the task takes the future from _pystachy_blocking (see above)
            _pystachy_blocking.append(self)
            yield  # This tells Task to wait for completion.
        if not self.done():
            raise RuntimeError("await wasn't used with future")
        return self.result()  # May raise too.
    # Pystachy port: no __iter__, for yield from in a generator, which no task runs


class _PystachyFuture(Future):
    # Pystachy port: the class of the futures that loop.create_future() makes, whose __await__()
    # gives the result, None: Task and tasks.py's _GatheringFuture define their own, of their
    # results' types, so await of an object whose class is Future, which may be either, does not
    # compile, and await of one of this class does

    def __repr__(self) -> str:
        info = ' '.join(self._repr_info())
        return f'<Future {info}>'

    def __await__(self):
        if not self.done():
            self._asyncio_future_blocking = True
            _pystachy_blocking.append(self)
            yield  # This tells Task to wait for completion.
        if not self.done():
            raise RuntimeError("await wasn't used with future")
        return self.result()  # May raise too.


# Needed for testing purposes.
_PyFuture = Future


def _get_loop(fut: Future) -> "base_events.BaseEventLoop":  # Pystachy port: annotated
    # Tries to call Future.get_loop() if it's available.
    # Otherwise fallbacks to using the old '_loop' property.
    return fut.get_loop()  # Pystachy port: a Future has get_loop()


def _set_result_unless_cancelled(fut: Future, result) -> None:  # Pystachy port: annotated
    """Helper setting the result only if the future was not cancelled."""
    if fut.cancelled():
        return
    fut.set_result(result)


# Pystachy port: no _convert_future_exc(), _set_concurrent_future_state(), _copy_future_state(),
# _chain_future() and wrap_future() (concurrent.futures' futures, which run on threads)
# Pystachy port: no _asyncio (the C accelerator)
