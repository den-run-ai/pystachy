# Pystachy port of CPython 3.13.16's Lib/asyncio/runners.py (lib/provenance.md): a run installs
# no SIGINT handler (signals), whose Ctrl-C CPython turns into the main task's cancellation, and
# runs in no context (contextvars); the arguments are annotated. Each change is marked
# "Pystachy port".

__all__ = ('Runner', 'run')

import enum
from collections.abc import Callable  # Pystachy port: the loop factory's type
from . import base_events  # Pystachy port: the loop's type
from . import coroutines
from . import events
from . import exceptions
from . import futures  # Pystachy port: the future's type
from . import tasks
# Pystachy port: no contextvars, functools, threading, signal and constants

class _State(enum.Enum):
    CREATED = "created"
    INITIALIZED = "initialized"
    CLOSED = "closed"


class Runner:
    """A context manager that controls event loop life cycle.

    The context manager always creates a new event loop,
    allows to run async functions inside it,
    and properly finalizes the loop at the context manager exit.

    If debug is True, the event loop will be run in debug mode.
    If loop_factory is passed, it is used for new event loop creation.

    asyncio.run(main(), debug=True)

    is a shortcut for

    with asyncio.Runner(debug=True) as runner:
        runner.run(main())

    The run() method can be called multiple times within the runner's
    context.

    This can be useful for interactive console (e.g. IPython),
    unittest runners, console tools, -- everywhere when async code
    is called from existing sync framework and where the preferred single
    asyncio.run() call doesn't work.

    """

    # Note: the class is final, it is not intended for inheritance.

    # Pystachy port: annotated
    def __init__(self, *, debug: bool | None = None, loop_factory: "Callable[[], base_events.BaseEventLoop] | None" = None) -> None:
        self._state = _State.CREATED
        self._debug = debug
        self._loop_factory = loop_factory
        self._loop: base_events.BaseEventLoop | None = None
        # Pystachy port: no _context (contextvars)
        self._interrupt_count = 0
        self._set_event_loop = False

    def __enter__(self) -> "Runner":  # Pystachy port: annotated
        self._lazy_init()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:  # Pystachy port: annotated
        self.close()

    def close(self) -> None:  # Pystachy port: annotated
        """Shutdown and close event loop."""
        if self._state is not _State.INITIALIZED:
            return
        loop = self._loop  # Pystachy port: set where the runner is initialized
        assert loop is not None
        try:
            _cancel_all_tasks(loop)
            loop.run_until_complete(loop.shutdown_asyncgens())
            loop.run_until_complete(
                loop.shutdown_default_executor(300.0))  # Pystachy port: constants.THREAD_JOIN_TIMEOUT
        finally:
            if self._set_event_loop:
                events.set_event_loop(None)
            loop.close()
            self._loop = None
            self._state = _State.CLOSED

    def get_loop(self) -> "base_events.BaseEventLoop":  # Pystachy port: annotated
        """Return embedded event loop."""
        self._lazy_init()
        loop = self._loop  # Pystachy port: set by _lazy_init()
        assert loop is not None
        return loop

    def run(self, coro):  # Pystachy port: no context (contextvars)
        """Run a coroutine inside the embedded event loop."""
        # Pystachy port: no test of coro, which its static type decides: anything but a
        # coroutine is an error at compile time, where its task runs it (lib/_pystachy_coro.py)

        if events._get_running_loop() is not None:
            # fail fast with short traceback
            raise RuntimeError(
                "Runner.run() cannot be called from a running event loop")

        self._lazy_init()
        loop = self.get_loop()  # Pystachy port: the loop, which _lazy_init() set

        task = loop.create_task(coro)  # Pystachy port: no context (contextvars)

        # Pystachy port: no SIGINT handler (signals)

        self._interrupt_count = 0
        try:
            return loop.run_until_complete(task)
        except exceptions.CancelledError:
            if self._interrupt_count > 0:
                if task.uncancel() == 0:  # Pystachy port: a task has uncancel()
                    raise KeyboardInterrupt()
            raise  # CancelledError

    def _lazy_init(self) -> None:  # Pystachy port: annotated
        if self._state is _State.CLOSED:
            raise RuntimeError("Runner is closed")
        if self._state is _State.INITIALIZED:
            return
        # Pystachy port: the new loop in a name of its own, which is not None
        factory = self._loop_factory
        if factory is None:
            loop = events.new_event_loop()
            self._loop = loop
            if not self._set_event_loop:
                # Call set_event_loop only once to avoid calling
                # attach_loop multiple times on child watchers
                events.set_event_loop(loop)
                self._set_event_loop = True
        else:
            loop = factory()
            self._loop = loop
        if self._debug is not None:
            loop.set_debug(self._debug)
        # Pystachy port: no context (contextvars)
        self._state = _State.INITIALIZED
    # Pystachy port: no _on_sigint() (signals)


# Pystachy port: annotated
def run(main, *, debug: bool | None = None, loop_factory: "Callable[[], base_events.BaseEventLoop] | None" = None):
    """Execute the coroutine and return the result.

    This function runs the passed coroutine, taking care of
    managing the asyncio event loop, finalizing asynchronous
    generators and closing the default executor.

    This function cannot be called when another asyncio event loop is
    running in the same thread.

    If debug is True, the event loop will be run in debug mode.
    If loop_factory is passed, it is used for new event loop creation.

    This function always creates a new event loop and closes it at the end.
    It should be used as a main entry point for asyncio programs, and should
    ideally only be called once.

    The executor is given a timeout duration of 5 minutes to shutdown.
    If the executor hasn't finished within that duration, a warning is
    emitted and the executor is closed.

    Example:

        async def main():
            await asyncio.sleep(1)
            print('hello')

        asyncio.run(main())
    """
    if events._get_running_loop() is not None:
        # fail fast with short traceback
        raise RuntimeError(
            "asyncio.run() cannot be called from a running event loop")

    with Runner(debug=debug, loop_factory=loop_factory) as runner:
        return runner.run(main)


def _cancel_all_tasks(loop: "base_events.BaseEventLoop") -> None:  # Pystachy port: annotated
    to_cancel = tasks.all_tasks(loop)
    if not to_cancel:
        return

    for task in to_cancel:
        task.cancel()

    # Pystachy port: a future that is done once every task is, for gather(*to_cancel,
    # return_exceptions=True), whose list of results and exceptions has no static type
    waiter = loop.create_future()
    pending = len(to_cancel)

    def done(fut: futures.Future) -> None:
        nonlocal pending
        pending -= 1
        if pending == 0 and not waiter.done():
            waiter.set_result(None)
    for task in to_cancel:
        task.add_done_callback(done)
    loop.run_until_complete(waiter)

    for task in to_cancel:
        if task.cancelled():
            continue
        exc = task.exception()
        if exc is not None:
            # Pystachy port: the default exception handler of this context (base_events.py)
            loop._pystachy_report('unhandled exception during asyncio.run() shutdown', exc, [('task', repr(task))])
