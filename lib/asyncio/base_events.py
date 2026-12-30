"""Base implementation of event loop.

The event loop can be broken up into a multiplexer (the part
responsible for notifying us of I/O events) and the event loop proper,
which wraps a multiplexer with functionality for scheduling callbacks,
immediately or at a given time in the future.

Whenever a public API takes a callback, subsequent positional
arguments will be passed to the callback if/when it is called.  This
avoids the proliferation of trivial lambdas implementing closures.
Keyword arguments for the callback are not supported; this is a
conscious design decision, leaving the door open for keyword arguments
to modify the meaning of the API call itself.
"""

# Pystachy's subset implementation of CPython 3.13.16's Lib/asyncio/base_events.py
# (lib/provenance.md): BaseEventLoop's scheduling and running, with their docstrings and
# messages: create_future(), create_task(), run_forever(), run_until_complete(), stop(),
# close(), is_closed(), is_running(), time(), call_later(), call_at(), call_soon(),
# call_soon_threadsafe(), shutdown_asyncgens(), shutdown_default_executor(),
# default_exception_handler(), call_exception_handler()'s default handler, _run_once() and
# get_debug()/set_debug(). It is the one event loop class (events.new_event_loop()), with no
# multiplexer: _run_once() sleeps until the first timer where CPython's selector waits for I/O
# or that timer, and raises RuntimeError where no callback is ready and no timer is scheduled,
# where CPython's waits for ever. Left out: I/O (sockets, pipes, subprocesses, servers,
# transports, sendfile, getaddrinfo), executors (run_in_executor() and set_default_executor()
# raise NotImplementedError), signal handlers, task factories, custom exception handlers
# (set_exception_handler() raises NotImplementedError), asynchronous generators' hooks, which
# Pystachy has no asynchronous generators for, and debug mode's slow-callback warnings and
# coroutine origin tracking. The exception handler writes its message and the exception's
# lines as lib/traceback.py formats them, to sys.stderr, where CPython logs them to the
# "asyncio" logger: the last line, the exception's, is CPython's.

import collections
import heapq
import sys
import time
import traceback
from collections.abc import Callable

from . import events
from . import futures
from . import tasks


__all__ = 'BaseEventLoop',


# Minimum number of _scheduled timer handles before cleanup of
# cancelled handles is performed.
_MIN_SCHEDULED_TIMER_HANDLES = 100

# Minimum fraction of _scheduled timer handles that are cancelled
# before cleanup of cancelled handles is performed.
_MIN_CANCELLED_TIMER_HANDLES_FRACTION = 0.5


# Maximum timeout passed to select to avoid OS limitations
MAXIMUM_SELECT_TIMEOUT = 24 * 3600


def _run_until_complete_cb(fut: futures.Future) -> None:
    if not fut.cancelled():
        exc = fut.exception()
        if isinstance(exc, (SystemExit, KeyboardInterrupt)):
            # Issue #22429: run_forever() already finished, no need to
            # stop it.
            return
    futures._get_loop(fut).stop()


def _callback(callback, args):
    # the handle's function of no arguments, which calls callback with args (Handle's
    # _callback and _args)
    def run() -> None:
        callback(*args)
    return run


class BaseEventLoop(events.AbstractEventLoop):

    def __init__(self) -> None:
        self._timer_cancelled_count = 0
        self._closed = False
        self._stopping = False
        self._ready: collections.deque[events.Handle] = collections.deque()
        self._scheduled: list[events.TimerHandle] = []
        # Whether the event loop is running (CPython's identifier of the thread running it)
        self._running = False
        # time.get_clock_info('monotonic').resolution of CPython on Linux
        self._clock_resolution = 1e-09
        self._debug = False
        # In debug mode, if the execution of a callback or a step of a task
        # exceed this duration in seconds, the slow callback/task is logged.
        self.slow_callback_duration = 0.1
        self._current_handle: events.Handle | None = None
        # Set to True when `loop.shutdown_asyncgens` is called.
        self._asyncgens_shutdown_called = False
        # Set to True when `loop.shutdown_default_executor` is called.
        self._executor_shutdown_called = False

    def __repr__(self) -> str:
        return (
            f'<{self.__class__.__name__} running={self.is_running()} '
            f'closed={self.is_closed()} debug={self.get_debug()}>'
        )

    def create_future(self) -> futures._PystachyFuture:
        """Create a Future object attached to the loop."""
        return futures._PystachyFuture(loop=self)

    def create_task(self, coro, *, name: str | None = None):
        """Schedule a coroutine object.

        Return a task object.
        """
        self._check_closed()
        return tasks.Task(coro, loop=self, name=name)

    def _check_closed(self) -> None:
        if self._closed:
            raise RuntimeError('Event loop is closed')

    async def shutdown_asyncgens(self) -> None:
        """Shutdown all active asynchronous generators."""
        self._asyncgens_shutdown_called = True

    async def shutdown_default_executor(self, timeout: float | None = None) -> None:
        """Schedule the shutdown of the default executor.

        The timeout parameter specifies the amount of time the executor will
        be given to finish joining. The default value is None, which means
        that the executor will be given an unlimited amount of time.
        """
        self._executor_shutdown_called = True

    def _check_running(self) -> None:
        if self.is_running():
            raise RuntimeError('This event loop is already running')
        if events._get_running_loop() is not None:
            raise RuntimeError(
                'Cannot run the event loop while another loop is running')

    def _run_forever_setup(self) -> None:
        """Prepare the run loop to process events.

        This method exists so that custom event loop subclasses (e.g., event loops
        that integrate a GUI event loop with Python's event loop) have access to all the
        loop setup logic.
        """
        self._check_closed()
        self._check_running()
        self._running = True
        events._set_running_loop(self)

    def _run_forever_cleanup(self) -> None:
        """Clean up after an event loop finishes the looping over events.

        This method exists so that custom event loop subclasses (e.g., event loops
        that integrate a GUI event loop with Python's event loop) have access to all the
        loop cleanup logic.
        """
        self._stopping = False
        self._running = False
        events._set_running_loop(None)

    def run_forever(self) -> None:
        """Run until stop() is called."""
        self._run_forever_setup()
        try:
            while True:
                self._run_once()
                if self._stopping:
                    break
        finally:
            self._run_forever_cleanup()

    def run_until_complete(self, future):
        """Run until the Future is done.

        If the argument is a coroutine, it is wrapped in a Task.

        WARNING: It would be disastrous to call run_until_complete()
        with the same coroutine twice -- it would wrap it in two
        different Tasks and that can't be good.

        Return the Future's result, or raise its exception.
        """
        self._check_closed()
        self._check_running()

        new_task = not futures.isfuture(future)
        fut = tasks.ensure_future(future, loop=self)

        fut.add_done_callback(_run_until_complete_cb)
        try:
            self.run_forever()
        except BaseException:
            if new_task and fut.done() and not fut.cancelled():
                # The coroutine raised a BaseException. Consume the exception
                # to not log a warning, the caller doesn't have access to the
                # local task.
                fut.exception()
            raise
        finally:
            fut.remove_done_callback(_run_until_complete_cb)
        if not fut.done():
            raise RuntimeError('Event loop stopped before Future completed.')

        return fut.result()

    def stop(self) -> None:
        """Stop running the event loop.

        Every callback already scheduled will still run.  This simply
        informs run_forever to stop looping after a complete iteration.
        """
        self._stopping = True

    def close(self) -> None:
        """Close the event loop.

        This clears the queues and shuts down the executor,
        but does not wait for the executor to finish.

        The event loop must not be running.
        """
        if self.is_running():
            raise RuntimeError("Cannot close a running event loop")
        if self._closed:
            return
        self._closed = True
        self._ready.clear()
        self._scheduled.clear()
        self._executor_shutdown_called = True

    def is_closed(self) -> bool:
        """Returns True if the event loop was closed."""
        return self._closed

    def is_running(self) -> bool:
        """Returns True if the event loop is running."""
        return self._running

    def time(self) -> float:
        """Return the time according to the event loop's clock.

        This is a float expressed in seconds since an epoch, but the
        epoch, precision, accuracy and drift are unspecified and may
        differ per event loop.
        """
        return time.monotonic()

    def call_later(self, delay, callback, *args) -> events.TimerHandle:
        """Arrange for a callback to be called at a given time.

        Return a Handle: an opaque object with a cancel() method that
        can be used to cancel the call.

        The delay can be an int or float, expressed in seconds.  It is
        always relative to the current time.

        Each callback will be called exactly once.  If two callbacks
        are scheduled for exactly the same time, it is undefined which
        will be called first.

        Any positional arguments after the callback will be passed to
        the callback when it is called.
        """
        if delay is None:
            raise TypeError('delay must not be None')
        return self._call_at(self.time() + delay, _callback(callback, args))

    def call_at(self, when, callback, *args) -> events.TimerHandle:
        """Like call_later(), but uses an absolute time.

        Absolute time corresponds to the event loop's time() method.
        """
        if when is None:
            raise TypeError("when cannot be None")
        return self._call_at(float(when), _callback(callback, args))

    def _call_at(self, when: float, callback: Callable[[], None]) -> events.TimerHandle:
        # call_at() of a function of no arguments
        self._check_closed()
        timer = events.TimerHandle(when, callback, self)
        heapq.heappush(self._scheduled, timer)
        timer._scheduled = True
        return timer

    def call_soon(self, callback, *args) -> events.Handle:
        """Arrange for a callback to be called as soon as possible.

        This operates as a FIFO queue: callbacks are called in the
        order in which they are registered.  Each callback will be
        called exactly once.

        Any positional arguments after the callback will be passed to
        the callback when it is called.
        """
        self._check_closed()
        return self._call_soon(_callback(callback, args))

    def _call_soon(self, callback: Callable[[], None]) -> events.Handle:
        handle = events.Handle(callback, self)
        self._ready.append(handle)
        return handle

    def call_soon_threadsafe(self, callback, *args) -> events.Handle:
        """Like call_soon(), but thread-safe."""
        self._check_closed()
        return self._call_soon(_callback(callback, args))

    def run_in_executor(self, executor, func, *args):
        raise NotImplementedError("loop.run_in_executor() is not supported: a Pystachy program runs one thread; call func in a coroutine")

    def set_default_executor(self, executor):
        raise NotImplementedError("loop.set_default_executor() is not supported: a Pystachy program runs one thread")

    def set_exception_handler(self, handler):
        raise NotImplementedError("loop.set_exception_handler() is not supported: Pystachy's event loop reports an exception with its default handler")

    def _pystachy_report(self, message: str, exception: BaseException | None, items: list[tuple[str, str]]) -> None:
        # call_exception_handler() of the context {'message': message, 'exception': exception,
        # key: value, ...} for items' (key, repr(value)) pairs, which default_exception_handler()
        # reports
        try:
            self.default_exception_handler(message, exception, items)
        except (SystemExit, KeyboardInterrupt):
            raise
        except BaseException:
            # Second protection layer for unexpected errors
            # in the default implementation, as well as for subclassed
            # event loops with overloaded "default_exception_handler".
            sys.stderr.write('Exception in default exception handler\n')

    def default_exception_handler(self, message: str, exception: BaseException | None, items: list[tuple[str, str]]) -> None:
        """Default exception handler.

        This is called when an exception occurs and no exception
        handler is set, and can be called by a custom exception
        handler that wants to defer to the default behavior.

        This default handler logs the error message and other
        context-dependent information.  In debug mode, a truncated
        stack trace is also appended showing where the given object
        (e.g. a handle or future or task) was created, if any.

        The context parameter has the same meaning as in
        `call_exception_handler()`.
        """
        if not message:
            message = 'Unhandled exception in event loop'

        log_lines = [message]
        for key, value in sorted(items):
            log_lines.append(f'{key}: {value}')

        text = '\n'.join(log_lines) + '\n'
        if exception is not None:
            text += ''.join(traceback.format_exception(exception))
        sys.stderr.write(text)

    def _add_callback(self, handle: events.Handle) -> None:
        """Add a Handle to _ready."""
        if not handle._cancelled:
            self._ready.append(handle)

    def _timer_handle_cancelled(self, handle: events.TimerHandle) -> None:
        """Notification that a TimerHandle has been cancelled."""
        if handle._scheduled:
            self._timer_cancelled_count += 1

    def _run_once(self) -> None:
        """Run one full iteration of the event loop.

        This calls all currently ready callbacks, polls for I/O,
        schedules the resulting callbacks, and finally schedules
        'call_later' callbacks.
        """

        sched_count = len(self._scheduled)
        if (sched_count > _MIN_SCHEDULED_TIMER_HANDLES and
            self._timer_cancelled_count / sched_count >
                _MIN_CANCELLED_TIMER_HANDLES_FRACTION):
            # Remove delayed calls that were cancelled if their number
            # is too high
            new_scheduled: list[events.TimerHandle] = []
            for handle in self._scheduled:
                if handle._cancelled:
                    handle._scheduled = False
                else:
                    new_scheduled.append(handle)

            heapq.heapify(new_scheduled)
            self._scheduled = new_scheduled
            self._timer_cancelled_count = 0
        else:
            # Remove delayed calls that were cancelled from head of queue.
            while self._scheduled and self._scheduled[0]._cancelled:
                self._timer_cancelled_count -= 1
                handle = heapq.heappop(self._scheduled)
                handle._scheduled = False

        timeout: float | None = None
        if self._ready or self._stopping:
            timeout = 0.0
        elif self._scheduled:
            # Compute the desired timeout.
            timeout = self._scheduled[0]._when - self.time()
            if timeout > MAXIMUM_SELECT_TIMEOUT:
                timeout = float(MAXIMUM_SELECT_TIMEOUT)
            elif timeout < 0:
                timeout = 0.0

        # (no multiplexer: the wait for the first timer, where CPython's selector waits)
        if timeout is None:
            raise RuntimeError('the event loop would wait for ever: no callback is ready and no timer is scheduled, and a Pystachy program has no I/O or other thread to schedule one')
        if timeout > 0:
            time.sleep(timeout)

        # Handle 'later' callbacks that are ready.
        end_time = self.time() + self._clock_resolution
        while self._scheduled:
            handle = self._scheduled[0]
            if handle._when >= end_time:
                break
            handle = heapq.heappop(self._scheduled)
            handle._scheduled = False
            self._ready.append(handle)

        # This is the only place where callbacks are actually *called*.
        # All other places just add them to ready.
        # Note: We run all currently scheduled callbacks, but not any
        # callbacks scheduled by callbacks run this time around --
        # they will be run the next time (after another I/O poll).
        # Use an idiom that is thread-safe without using locks.
        ntodo = len(self._ready)
        for i in range(ntodo):
            ready = self._ready.popleft()
            if ready._cancelled:
                continue
            ready._run()

    def get_debug(self) -> bool:
        return self._debug

    def set_debug(self, enabled: bool) -> None:
        self._debug = enabled
